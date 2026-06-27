from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class AgentContext:
    project_id: str
    requirement: str
    artifacts: dict[str, Any] = field(default_factory=dict)
    trace: list[str] = field(default_factory=list)


class Agent(Protocol):
    name: str

    async def run(self, context: AgentContext) -> AgentContext: ...


class PlaceholderAgent:
    name = "PlaceholderAgent"

    async def run(self, context: AgentContext) -> AgentContext:
        context.trace.append(f"{self.name}: reserved for a later phase")
        return context
