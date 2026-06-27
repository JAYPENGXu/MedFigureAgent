from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BioRenderMCPConfig:
    url: str = "https://mcp.services.biorender.com/mcp"


class BioRenderMCPClientAdapter:
    """Stable boundary around the future BioRender MCP client."""

    def __init__(self, config: BioRenderMCPConfig) -> None:
        self.config = config

    async def search_assets(self, query: str) -> list[dict[str, Any]]:
        raise NotImplementedError("BioRender MCP is configured but not called in MVP.")

    async def export_figure(self, blueprint: dict[str, Any]) -> bytes:
        raise NotImplementedError("Real figure export belongs to a later phase.")
