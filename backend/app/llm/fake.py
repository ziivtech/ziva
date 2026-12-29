"""A fake model for tests: scripted replies with fixed token counts, no network and no cost."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ModelResponsePart,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RequestUsage

FAKE_MODEL_NAME = "claude-opus-5-6"


@dataclass(frozen=True)
class FakeToolCall:
    """A scripted reply in which the model asks to use a tool."""

    tool_name: str
    arguments: dict[str, Any] = field(default_factory=dict)


FakeReply = str | FakeToolCall


class FakeModel(FunctionModel):
    """Answers each request with the next scripted reply and remembers what it was sent."""

    def __init__(
        self,
        replies: Iterable[FakeReply],
        *,
        input_tokens: int = 1_000,
        output_tokens: int = 200,
        model_name: str = FAKE_MODEL_NAME,
    ) -> None:
        self.replies = list(replies)
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.max_tokens_seen: list[int | None] = []
        self.tool_names_offered: list[set[str]] = []
        self.tool_returns: list[str] = []
        super().__init__(self._answer, model_name=model_name)

    @property
    def requests_made(self) -> int:
        return len(self.max_tokens_seen)

    def _answer(self, messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        settings = info.model_settings or {}
        self.max_tokens_seen.append(settings.get("max_tokens"))
        self.tool_names_offered.append({tool.name for tool in info.function_tools})
        self.tool_returns += _latest_tool_returns(messages)
        if not self.replies:
            raise AssertionError("The fake model has no scripted reply left.")
        usage = RequestUsage(input_tokens=self.input_tokens, output_tokens=self.output_tokens)
        return ModelResponse(parts=[_part(self.replies.pop(0))], usage=usage)


def _part(reply: FakeReply) -> ModelResponsePart:
    if isinstance(reply, FakeToolCall):
        return ToolCallPart(reply.tool_name, reply.arguments)
    return TextPart(reply)


def _latest_tool_returns(messages: list[ModelMessage]) -> list[str]:
    last = messages[-1] if messages else None
    if not isinstance(last, ModelRequest):
        return []
    return [str(part.content) for part in last.parts if isinstance(part, ToolReturnPart)]
