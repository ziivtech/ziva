"""A fake model for tests: scripted replies with fixed token counts, no network and no cost."""

import json
import re
from collections.abc import AsyncIterator, Iterable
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
    UserPromptPart,
)
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, DeltaToolCalls, FunctionModel
from pydantic_ai.profiles import ModelProfile
from pydantic_ai.usage import RequestUsage

FAKE_MODEL_NAME = "claude-opus-5-6"


@dataclass(frozen=True)
class FakeToolCall:
    """A scripted reply in which the model asks to use a tool."""

    tool_name: str
    arguments: dict[str, Any] = field(default_factory=dict)


# A tuple asks for several tools in one reply, as the real model can; they run side by side.
FakeReply = str | FakeToolCall | tuple[FakeToolCall, ...]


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
        self.prompts: list[str] = []
        # Like the real model, it can answer in a required JSON shape (structured output).
        profile = ModelProfile(supports_json_schema_output=True)
        super().__init__(
            self._answer, stream_function=self._stream, model_name=model_name, profile=profile
        )

    @property
    def requests_made(self) -> int:
        return len(self.max_tokens_seen)

    def _answer(self, messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        reply = self._next_reply(messages, info)
        usage = RequestUsage(input_tokens=self.input_tokens, output_tokens=self.output_tokens)
        return ModelResponse(parts=_parts(reply), usage=usage)

    async def _stream(
        self, messages: list[ModelMessage], info: AgentInfo
    ) -> AsyncIterator[str | DeltaToolCalls]:
        """The same reply, word by word. Token counts are estimated by the library here."""
        reply = self._next_reply(messages, info)
        if not isinstance(reply, str):
            calls = (reply,) if isinstance(reply, FakeToolCall) else reply
            yield {
                index: DeltaToolCall(name=call.tool_name, json_args=json.dumps(call.arguments))
                for index, call in enumerate(calls)
            }
            return
        for piece in re.findall(r"\S+\s*", reply):
            yield piece

    def _next_reply(self, messages: list[ModelMessage], info: AgentInfo) -> FakeReply:
        settings = info.model_settings or {}
        self.max_tokens_seen.append(settings.get("max_tokens"))
        self.tool_names_offered.append({tool.name for tool in info.function_tools})
        self.tool_returns += _latest_tool_returns(messages)
        self.prompts += _latest_prompts(messages)
        if not self.replies:
            raise AssertionError("The fake model has no scripted reply left.")
        return self.replies.pop(0)


def _parts(reply: FakeReply) -> list[ModelResponsePart]:
    if isinstance(reply, str):
        return [TextPart(reply)]
    calls = (reply,) if isinstance(reply, FakeToolCall) else reply
    return [ToolCallPart(call.tool_name, call.arguments) for call in calls]


def _latest_tool_returns(messages: list[ModelMessage]) -> list[str]:
    last = messages[-1] if messages else None
    if not isinstance(last, ModelRequest):
        return []
    return [str(part.content) for part in last.parts if isinstance(part, ToolReturnPart)]


def _latest_prompts(messages: list[ModelMessage]) -> list[str]:
    last = messages[-1] if messages else None
    if not isinstance(last, ModelRequest):
        return []
    return [str(part.content) for part in last.parts if isinstance(part, UserPromptPart)]
