from decimal import Decimal

from pydantic_ai.usage import RequestUsage

from app.llm.prices import UNKNOWN_MODEL_PRICE, cost_of, rounded_cost, tokens_affordable


def test_cost_charges_each_kind_of_token_at_its_own_rate() -> None:
    # Pydantic AI's input count includes the cached tokens: 100 plain + 1,000 written + 5,000 read.
    usage = RequestUsage(
        input_tokens=6_100, cache_write_tokens=1_000, cache_read_tokens=5_000, output_tokens=50
    )

    # 100 x $4 + 1,000 x $5 + 5,000 x $0.20 + 50 x $20, per million tokens
    assert cost_of(usage, "claude-opus-5-6") == Decimal("0.0074")


def test_one_hour_cache_writes_cost_more_than_five_minute_ones() -> None:
    usage = RequestUsage(
        input_tokens=1_000,
        cache_write_tokens=1_000,
        details={"ephemeral_1h_input_tokens": 1_000},
    )

    assert cost_of(usage, "claude-opus-5-6") == Decimal("0.008")


def test_an_unknown_model_is_charged_at_the_highest_rates() -> None:
    usage = RequestUsage(input_tokens=1_000_000, output_tokens=1_000_000)

    expected = UNKNOWN_MODEL_PRICE.input + UNKNOWN_MODEL_PRICE.output
    assert cost_of(usage, "some-future-model") == expected


def test_costs_are_rounded_up_so_they_are_never_under_reported() -> None:
    assert rounded_cost(Decimal("0.0000001")) == Decimal("0.000001")


def test_tokens_affordable() -> None:
    assert tokens_affordable(Decimal("0.50"), Decimal("20")) == 25_000
    assert tokens_affordable(Decimal("-1"), Decimal("20")) == 0


def test_the_search_model_charges_its_short_prompt_rate() -> None:
    usage = RequestUsage(input_tokens=100_000, output_tokens=1_000)

    # 100,000 x $0.10 + 1,000 x $0.50 per million tokens
    assert cost_of(usage, "claude-haiku-5-5") == Decimal("0.0105")


def test_a_prompt_over_the_threshold_is_charged_the_long_rate_for_every_token() -> None:
    usage = RequestUsage(input_tokens=100_001, output_tokens=1_000)

    # 100,001 x $0.50 + 1,000 x $2.50 per million tokens
    assert cost_of(usage, "claude-haiku-5-5") == Decimal("0.0525005")
