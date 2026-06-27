from pathlib import Path

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


def test_project_blueprint_flow(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("PROJECTS_DIR", str(tmp_path / "projects"))
    get_settings.cache_clear()

    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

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
