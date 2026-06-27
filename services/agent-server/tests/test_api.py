from pathlib import Path

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


def test_project_blueprint_flow(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("PROJECTS_DIR", str(tmp_path / "projects"))
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv(
        "BIORENDER_OAUTH_STORAGE_PATH",
        str(tmp_path / "biorender_oauth.json"),
    )
    get_settings.cache_clear()

    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
        integration = client.get("/api/integrations/biorender/status")
        assert integration.json()["connected"] is False

        created = client.post("/api/projects", json={"name": "PD-1 mechanism"})
        assert created.status_code == 201
        project = created.json()
        assert project["status"] == "draft"

        generated = client.post(
            f"/api/projects/{project['id']}/blueprint",
            json={"requirement": "展示肿瘤细胞通过 PD-L1 抑制 CD8+ T 细胞"},
        )
        assert generated.status_code == 200
        payload = generated.json()
        assert payload["success"] is True
        assert len(payload["data"]["elements"]) == 3

        saved = client.get(f"/api/projects/{project['id']}").json()
        assert saved["status"] == "blueprint_ready"
        assert saved["blueprint"]["title"] == "医学机制示意图蓝图"

        versions = client.get(
            f"/api/projects/{project['id']}/versions"
        ).json()
        assert [item["versionNumber"] for item in versions] == [1]

        target = saved["blueprint"]["elements"][0]
        revised = client.post(
            f"/api/projects/{project['id']}/revisions",
            json={
                "instruction": "放大并改为蓝色",
                "targetElementIds": [target["id"]],
            },
        )
        assert revised.status_code == 200
        revised_element = revised.json()["data"]["elements"][0]
        assert revised_element["width"] > target["width"]
        assert revised_element["style"]["fill"] == "#C9DCF2"

        search = client.post(
            f"/api/projects/{project['id']}/assets/search",
            json={"elementId": target["id"]},
        )
        assert search.status_code == 200
        candidate = search.json()["candidates"][0]
        assert candidate["source"] == "fallback"

        confirmed = client.post(
            f"/api/projects/{project['id']}/assets/confirm",
            json={"elementId": target["id"], "asset": candidate},
        )
        assert confirmed.status_code == 200
        selected_asset = confirmed.json()["blueprint"]["elements"][0]["selectedAsset"]
        assert selected_asset["id"] == candidate["id"]

        versions = client.get(
            f"/api/projects/{project['id']}/versions"
        ).json()
        assert [item["versionNumber"] for item in versions] == [3, 2, 1]

        restored = client.post(
            f"/api/projects/{project['id']}/versions/{versions[-1]['id']}/restore"
        )
        assert restored.status_code == 200
        assert (
            restored.json()["blueprint"]["elements"][0]["selectedAsset"] is None
        )
        versions = client.get(
            f"/api/projects/{project['id']}/versions"
        ).json()
        assert versions[0]["versionNumber"] == 4
        assert versions[0]["reason"] == "恢复版本 v1"


def test_rejects_blank_inputs(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("PROJECTS_DIR", str(tmp_path / "projects"))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv(
        "BIORENDER_OAUTH_STORAGE_PATH",
        str(tmp_path / "biorender_oauth.json"),
    )
    get_settings.cache_clear()

    with TestClient(app) as client:
        assert client.post("/api/projects", json={"name": "   "}).status_code == 422
        created = client.post("/api/projects", json={"name": "Valid"}).json()
        response = client.post(
            f"/api/projects/{created['id']}/blueprint",
            json={"requirement": "   "},
        )
        assert response.status_code == 422
