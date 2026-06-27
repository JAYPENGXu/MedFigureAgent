import json
from pathlib import Path
import stat
from uuid import uuid4

import httpx
import pytest

from app.adapters.openai_compatible import (
    OpenAICompatibleClient,
    OpenAICompatibleConfig,
)
from app.adapters.biorender_mcp import BioRenderMCPClientAdapter, FileOAuthStorage
from mcp.shared.auth import OAuthToken
from app.agents.pipeline import FigurePipeline


def model_payload() -> dict:
    return {
        "title": "PD-1/PD-L1 免疫抑制",
        "summary": "肿瘤细胞通过 PD-L1 抑制 CD8+ T 细胞。",
        "elements": [
            {
                "key": "tumor",
                "kind": "cell",
                "label": "肿瘤细胞",
                "description": "表达 PD-L1",
                "x": 25,
                "y": 50,
                "width": 18,
                "height": 24,
                "style": {"fill": "#eee"},
                "assetQuery": "tumor cell",
            },
            {
                "key": "tcell",
                "kind": "cell",
                "label": "CD8+ T 细胞",
                "description": "表达 PD-1",
                "x": 75,
                "y": 50,
                "width": 18,
                "height": 24,
                "style": {"fill": "#ddd"},
            },
        ],
        "connections": [
            {
                "sourceKey": "tumor",
                "targetKey": "tcell",
                "label": "PD-L1/PD-1",
                "style": "inhibition",
            }
        ],
        "legend": [],
        "layoutNotes": ["从左至右"],
    }


@pytest.mark.asyncio
async def test_pipeline_uses_model_and_validates_blueprint() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer test-key"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": json.dumps(model_payload())}}
                ]
            },
        )

    client = OpenAICompatibleClient(
        OpenAICompatibleConfig(
            base_url="https://model.example/v1",
            api_key="test-key",
            model="test-model",
        ),
        transport=httpx.MockTransport(handler),
    )
    blueprint, trace = await FigurePipeline(client).generate(
        "project-1", "展示 PD-L1 对 CD8+ T 细胞的抑制"
    )

    assert blueprint.title == "PD-1/PD-L1 免疫抑制"
    assert blueprint.elements[0].label == "肿瘤细胞"
    assert blueprint.connections[0].style == "inhibition"
    assert len(trace) == 3


@pytest.mark.asyncio
async def test_pipeline_rejects_dangling_connection() -> None:
    payload = model_payload()
    payload["connections"][0]["targetKey"] = "missing"

    class StubClient:
        async def complete_json(self, system_prompt: str, user_prompt: str) -> dict:
            return payload

    with pytest.raises(ValueError, match="未知元素"):
        await FigurePipeline(StubClient()).generate("project-1", "测试悬空连线")


@pytest.mark.asyncio
async def test_fallback_revision_only_changes_selected_element() -> None:
    pipeline = FigurePipeline()
    original, _ = await pipeline.generate("project-1", "测试局部修改")
    selected = original.elements[0]
    untouched = original.elements[1]

    revised, trace = await pipeline.revise(
        "project-1",
        "测试局部修改",
        original,
        "放大并改为红色",
        [selected.id],
    )

    assert revised.id != original.id
    assert revised.elements[0].width > selected.width
    assert revised.elements[0].style["fill"] == "#F4C7C3"
    assert revised.elements[1].width == untouched.width
    assert trace[0].startswith("RevisionAgent")


def test_biorender_result_normalization() -> None:
    asset = BioRenderMCPClientAdapter._to_asset(
        {
            "_id": "icon-1",
            "displayName": "Tumor Cell",
            "assetType": "icon",
            "thumbnailUrl": "https://example.test/preview.png",
        },
        "tumor cell",
        0,
    )

    assert asset is not None
    assert asset.id == "icon-1"
    assert asset.source == "biorender"
    assert asset.preview_url == "https://example.test/preview.png"


@pytest.mark.asyncio
async def test_oauth_tokens_are_persisted_owner_only() -> None:
    path = Path("/tmp") / f"medfigure-oauth-{uuid4()}.json"
    storage = FileOAuthStorage(path)
    token = OAuthToken(
        access_token="secret-access",
        token_type="Bearer",
        refresh_token="secret-refresh",
        expires_in=3600,
    )

    await storage.set_tokens(token)
    loaded = await storage.get_tokens()

    assert loaded is not None
    assert loaded.access_token == "secret-access"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    await storage.clear()
    assert not path.exists()
