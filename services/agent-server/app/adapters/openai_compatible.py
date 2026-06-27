from dataclasses import dataclass


@dataclass(frozen=True)
class OpenAICompatibleConfig:
    base_url: str
    api_key: str
    model: str


class OpenAICompatibleClient:
    """Boundary for a future OpenAI-compatible provider implementation."""

    def __init__(self, config: OpenAICompatibleConfig) -> None:
        self.config = config

    async def complete_json(self, system_prompt: str, user_prompt: str) -> dict:
        raise NotImplementedError("MVP uses MockFigurePipeline; LLM call is not enabled.")
