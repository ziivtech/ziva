"""A fake model for tests: scripted replies with fixed token counts, no network and no cost."""

from collections.abc import Iterable

from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RequestUsage

FAKE_MODEL_NAME = "claude-opus-5-6"


class FakeModel(FunctionModel):
    """Answers each request with the next scripted reply and remembers what it was sent."""

    def __init__(
        self,
        replies: Iterable[str],
        *,
        input_tokens: int = 1_000,
        output_tokens: int = 200,
        model_name: str = FAKE_MODEL_NAME,
    ) -> None:
        self.replies = list(replies)
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.max_tokens_seen: list[int | None] = []
        super().__init__(self._answer, model_name=model_name)

    @property
    def requests_made(self) -> int:
        return len(self.max_tokens_seen)

    def _answer(self, messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        settings = info.model_settings or {}
        self.max_tokens_seen.append(settings.get("max_tokens"))
        if not self.replies:
            raise AssertionError("The fake model has no scripted reply left.")
        usage = RequestUsage(input_tokens=self.input_tokens, output_tokens=self.output_tokens)
        return ModelResponse(parts=[TextPart(self.replies.pop(0))], usage=usage)
