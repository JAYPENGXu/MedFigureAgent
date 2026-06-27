import asyncio
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

import httpx
from mcp import ClientSession
from mcp.client.auth import OAuthClientProvider, TokenStorage
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.auth import (
    OAuthClientInformationFull,
    OAuthClientMetadata,
    OAuthToken,
)
from pydantic import AnyUrl

from ..schemas import FigureAsset


@dataclass(frozen=True)
class BioRenderMCPConfig:
    url: str = "https://mcp.services.biorender.com/mcp"
    oauth_storage_path: Path = Path("data/biorender_oauth.json")
    redirect_uri: str = (
        "http://127.0.0.1:8000/api/integrations/biorender/callback"
    )


class FileOAuthStorage(TokenStorage):
    """Minimal local OAuth store.

    The file contains secrets and is created with owner-only permissions. It is
    intentionally kept below the ignored data directory.
    """

    def __init__(self, path: Path) -> None:
        self.path = path

    def _read(self) -> dict[str, Any]:
        if not self.path.exists():
            return {}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def _write(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.chmod(temporary, 0o600)
        temporary.replace(self.path)

    async def get_tokens(self) -> OAuthToken | None:
        value = self._read().get("tokens")
        return OAuthToken.model_validate(value) if value else None

    async def set_tokens(self, tokens: OAuthToken) -> None:
        data = self._read()
        data["tokens"] = tokens.model_dump(mode="json")
        self._write(data)

    async def get_client_info(self) -> OAuthClientInformationFull | None:
        value = self._read().get("clientInfo")
        return OAuthClientInformationFull.model_validate(value) if value else None

    async def set_client_info(
        self, client_info: OAuthClientInformationFull
    ) -> None:
        data = self._read()
        data["clientInfo"] = client_info.model_dump(mode="json")
        self._write(data)

    async def clear(self) -> None:
        if self.path.exists():
            self.path.unlink()


class BioRenderMCPClientAdapter:
    """OAuth-enabled BioRender MCP boundary with explicit offline fallback."""

    def __init__(self, config: BioRenderMCPConfig) -> None:
        self.config = config
        self.storage = FileOAuthStorage(config.oauth_storage_path)
        self._authorization_url: asyncio.Future[str] | None = None
        self._callback: asyncio.Future[tuple[str, str | None]] | None = None
        self._auth_task: asyncio.Task[None] | None = None
        self._last_auth_error: str | None = None
        self._headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 Chrome/126.0 Safari/537.36 "
                "MedFigureAgent/0.1"
            )
        }

    async def auth_status(self) -> dict[str, str | bool | None]:
        return {
            "connected": await self.storage.get_tokens() is not None,
            "authenticating": bool(
                self._auth_task and not self._auth_task.done()
            ),
            "error": self._last_auth_error,
        }

    async def begin_auth(self) -> str:
        if self._auth_task and not self._auth_task.done():
            if self._authorization_url and self._authorization_url.done():
                return self._authorization_url.result()
            raise RuntimeError("BioRender 授权正在进行")
        loop = asyncio.get_running_loop()
        self._authorization_url = loop.create_future()
        self._callback = loop.create_future()
        self._last_auth_error = None
        self._auth_task = loop.create_task(self._run_authentication())
        try:
            return await asyncio.wait_for(
                asyncio.shield(self._authorization_url), timeout=30
            )
        except Exception:
            if self._auth_task:
                self._auth_task.cancel()
            raise

    async def complete_auth(
        self, code: str, state: str | None
    ) -> None:
        if not self._callback or self._callback.done():
            raise RuntimeError("没有等待中的 BioRender 授权")
        self._callback.set_result((code, state))
        if self._auth_task:
            await asyncio.wait_for(asyncio.shield(self._auth_task), timeout=60)

    async def disconnect(self) -> None:
        if self._auth_task and not self._auth_task.done():
            self._auth_task.cancel()
        await self.storage.clear()
        self._last_auth_error = None

    def _oauth_provider(
        self,
        *,
        interactive: bool,
    ) -> OAuthClientProvider:
        async def redirect_handler(url: str) -> None:
            if not self._authorization_url or self._authorization_url.done():
                raise RuntimeError("授权 URL 接收器不可用")
            self._authorization_url.set_result(url)

        async def callback_handler() -> tuple[str, str | None]:
            if not self._callback:
                raise RuntimeError("OAuth 回调接收器不可用")
            return await self._callback

        metadata = OAuthClientMetadata(
            client_name="MedFigure Agent",
            redirect_uris=[AnyUrl(self.config.redirect_uri)],
            grant_types=["authorization_code", "refresh_token"],
            response_types=["code"],
            token_endpoint_auth_method="none",
        )
        return OAuthClientProvider(
            self.config.url,
            metadata,
            self.storage,
            redirect_handler=redirect_handler if interactive else None,
            callback_handler=callback_handler if interactive else None,
        )

    async def _run_authentication(self) -> None:
        try:
            await self._list_tools(self._oauth_provider(interactive=True))
        except asyncio.CancelledError:
            raise
        except Exception as error:
            self._last_auth_error = self._describe_error(error)
            if self._authorization_url and not self._authorization_url.done():
                self._authorization_url.set_exception(error)
            raise

    @classmethod
    def _describe_error(cls, error: BaseException) -> str:
        nested = getattr(error, "exceptions", None)
        messages = (
            [cls._describe_error(item) for item in nested]
            if nested
            else [str(error)]
        )
        message = "；".join(item for item in messages if item)
        if "Registration failed: 403" in message and "Cloudflare" in message:
            return (
                "BioRender 拒绝当前网络出口的 OAuth 动态注册请求。"
                "请切换网络或关闭代理后重试。"
            )
        return message or "BioRender OAuth 认证失败"

    async def _list_tools(self, auth: httpx.Auth):
        async with httpx.AsyncClient(
            auth=auth,
            headers=self._headers,
            follow_redirects=True,
            timeout=90,
        ) as client:
            async with streamable_http_client(
                self.config.url, http_client=client
            ) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    return await session.list_tools()

    async def search_assets(self, query: str) -> list[FigureAsset]:
        if await self.storage.get_tokens():
            try:
                results = await self._search_remote(query)
                if results:
                    return results
            except Exception as error:
                self._last_auth_error = self._describe_error(error)
        return self._fallback_assets(query)

    async def _search_remote(self, query: str) -> list[FigureAsset]:
        auth = self._oauth_provider(interactive=False)
        async with httpx.AsyncClient(
            auth=auth,
            headers=self._headers,
            follow_redirects=True,
            timeout=90,
        ) as client:
            async with streamable_http_client(
                self.config.url, http_client=client
            ) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    tool = next(
                        (
                            item
                            for item in tools.tools
                            if item.name.replace("-", "_").endswith("search_icons")
                        ),
                        None,
                    )
                    if tool is None:
                        raise RuntimeError("BioRender MCP 未提供 search_icons 工具")
                    result = await session.call_tool(
                        tool.name,
                        {"query": query, "page": 1, "perPage": 12},
                    )
        payload: Any = result.structuredContent
        if payload is None and result.content:
            text = getattr(result.content[0], "text", None)
            payload = json.loads(text) if text else []
        if isinstance(payload, dict):
            payload = (
                payload.get("items")
                or payload.get("results")
                or payload.get("icons")
                or payload.get("hits")
                or []
            )
        if not isinstance(payload, list):
            return []
        return [
            asset
            for index, item in enumerate(payload)
            if (asset := self._to_asset(item, query, index)) is not None
        ]

    @staticmethod
    def _to_asset(
        item: Any, query: str, index: int
    ) -> FigureAsset | None:
        if not isinstance(item, dict):
            return None
        asset_id = (
            item.get("id")
            or item.get("_id")
            or item.get("iconId")
            or item.get("internalName")
        )
        name = item.get("displayName") or item.get("name") or item.get("title")
        if not name:
            return None
        return FigureAsset(
            id=str(asset_id or f"biorender-{index}"),
            name=str(name).strip(),
            source="biorender",
            asset_type=str(item.get("assetType") or item.get("type") or "icon"),
            preview_url=item.get("previewUrl") or item.get("thumbnailUrl"),
            external_url=item.get("url"),
            query=query,
        )

    @staticmethod
    def _fallback_assets(query: str) -> list[FigureAsset]:
        encoded = quote_plus(query)
        return [
            FigureAsset(
                id=f"fallback-{index}-{encoded}",
                name=f"{query} · 候选 {index}",
                source="fallback",
                asset_type="icon",
                query=query,
            )
            for index in range(1, 4)
        ]

    async def export_figure(self, blueprint: dict) -> bytes:
        raise NotImplementedError("Real figure export belongs to a later phase.")
