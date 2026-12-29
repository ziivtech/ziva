"""What a tool is, and the tools ZIVA's agents can be given."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from decimal import Decimal

from pydantic import BaseModel, Field

from app.config import Settings
from app.llm.web_search import AnthropicWebSearcher, WebSearcher


@dataclass(frozen=True)
class ToolResult:
    text: str
    cost_usd: Decimal = Decimal(0)
    # Shown in the log as where the content came from.
    source: str = ""


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    arguments: type[BaseModel]
    run: Callable[[BaseModel], Awaitable[ToolResult]]
    # Content from outside ZIVA (web pages, files) is marked so agents treat it as data.
    untrusted_output: bool
    timeout_seconds: float
    max_calls_per_run: int
    # The run must have at least this much money left before the call starts.
    reserve_usd: Decimal


ToolRegistry = dict[str, ToolDefinition]


class WebSearchArguments(BaseModel):
    query: str = Field(min_length=3, max_length=300, description="What to search the web for.")


def web_search_tool(searcher: WebSearcher) -> ToolDefinition:
    async def run(arguments: BaseModel) -> ToolResult:
        query = WebSearchArguments.model_validate(arguments.model_dump()).query
        found = await searcher.search(query)
        return ToolResult(text=found.text, cost_usd=found.cost_usd, source="web search")

    return ToolDefinition(
        name="web_search",
        description=(
            "Search the web. Returns a short list of sources with their addresses and what they "
            "say. Use it for facts you need to check, such as regulations or how others solve "
            "the same problem."
        ),
        arguments=WebSearchArguments,
        run=run,
        untrusted_output=True,
        timeout_seconds=120,
        max_calls_per_run=5,
        # On Opus, searches cost $0.14 to $0.32, nearly all of it the results' tokens. Haiku
        # reads them at a fortieth of that; this leaves room for a long, high-rate prompt.
        reserve_usd=Decimal("0.10"),
    )


def default_registry(settings: Settings) -> ToolRegistry:
    tools = [web_search_tool(AnthropicWebSearcher(settings))]
    return {tool.name: tool for tool in tools}
