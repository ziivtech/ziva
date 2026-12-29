"""What model calls cost, in US dollars, from the token counts the provider reports.

Prices are per million tokens. When Anthropic changes a price, add the new figures, bump
PRICE_TABLE_VERSION, and the version is stored on every run priced with them.
"""

from dataclasses import dataclass
from decimal import ROUND_UP, Decimal

from pydantic_ai.usage import UsageBase

PRICE_TABLE_VERSION = "2026-12-29"
ONE_MILLION = Decimal(1_000_000)
# Runs are stored with six decimal places; rounding up means a cost is never under-reported.
COST_PLACES = Decimal("0.000001")


@dataclass(frozen=True)
class ModelPrice:
    input: Decimal
    output: Decimal
    cache_write_5m: Decimal
    cache_write_1h: Decimal
    cache_read: Decimal
    # Some models charge more for every token of a request whose prompt is over this size.
    long_prompt_over: int | None = None
    long_prompt: "ModelPrice | None" = None


PRICES: dict[str, ModelPrice] = {
    "claude-opus-5-6": ModelPrice(
        input=Decimal("4"),
        output=Decimal("20"),
        cache_write_5m=Decimal("5"),
        cache_write_1h=Decimal("8"),
        cache_read=Decimal("0.20"),
    ),
    "claude-sonnet-5-6": ModelPrice(
        input=Decimal("2"),
        output=Decimal("10"),
        cache_write_5m=Decimal("2.50"),
        cache_write_1h=Decimal("4"),
        cache_read=Decimal("0.10"),
    ),
    "claude-haiku-5-5": ModelPrice(
        input=Decimal("0.10"),
        output=Decimal("0.50"),
        cache_write_5m=Decimal("0.125"),
        cache_write_1h=Decimal("0.20"),
        cache_read=Decimal("0.01"),
        long_prompt_over=100_000,
        long_prompt=ModelPrice(
            input=Decimal("0.50"),
            output=Decimal("2.50"),
            cache_write_5m=Decimal("0.625"),
            cache_write_1h=Decimal("1.00"),
            cache_read=Decimal("0.05"),
        ),
    ),
}

# Anthropic's web search tool: $10 per 1,000 searches, on top of the tokens its results add.
WEB_SEARCH_PRICE_USD = Decimal("0.01")

# A model missing from the table is charged at the highest current Claude rates, cache reads
# included, so budgets stay safe until its real prices are added.
UNKNOWN_MODEL_PRICE = ModelPrice(
    input=Decimal("10"),
    output=Decimal("50"),
    cache_write_5m=Decimal("12.50"),
    cache_write_1h=Decimal("20"),
    cache_read=Decimal("10"),
)


def price_for(model_name: str) -> ModelPrice:
    return PRICES.get(model_name, UNKNOWN_MODEL_PRICE)


def is_priced(model_name: str) -> bool:
    return model_name in PRICES


def cost_of(usage: UsageBase, model_name: str) -> Decimal:
    """The exact cost of the tokens in `usage`.

    Pydantic AI's input count includes cached tokens; Anthropic bills those at their own
    rates, so they are taken out of the plain input count first. For a model with a long-prompt
    rate, `usage` summed over several requests may pass the threshold when no single request
    did; it is then priced high, which over-reports and never under-reports.
    """
    price = price_for(model_name)
    if price.long_prompt and price.long_prompt_over and usage.input_tokens > price.long_prompt_over:
        price = price.long_prompt
    one_hour_writes = usage.details.get("ephemeral_1h_input_tokens", 0)
    cache_write_1h = min(one_hour_writes, usage.cache_write_tokens)
    cache_write_5m = usage.cache_write_tokens - cache_write_1h
    uncached_input = max(usage.input_tokens - usage.cache_write_tokens - usage.cache_read_tokens, 0)
    per_million = (
        uncached_input * price.input
        + cache_write_5m * price.cache_write_5m
        + cache_write_1h * price.cache_write_1h
        + usage.cache_read_tokens * price.cache_read
        + usage.output_tokens * price.output
    )
    return per_million / ONE_MILLION


def rounded_cost(cost: Decimal) -> Decimal:
    return cost.quantize(COST_PLACES, rounding=ROUND_UP)


def tokens_affordable(amount: Decimal, price_per_million: Decimal) -> int:
    """How many tokens at this price fit in `amount` dollars."""
    if amount <= 0:
        return 0
    return int(amount * ONE_MILLION / price_per_million)
