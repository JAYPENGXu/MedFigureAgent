import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from .schemas import FigureBlueprint, FigureProject, ProjectStatus


class ProjectRepository:
    def __init__(self, database_path: Path, projects_dir: Path) -> None:
        self.database_path = database_path
        self.projects_dir = projects_dir

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def initialize(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS figure_projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    requirement TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL,
                    blueprint_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def list(self) -> list[FigureProject]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM figure_projects ORDER BY updated_at DESC"
            ).fetchall()
        return [self._to_project(row) for row in rows]

    def get(self, project_id: str) -> FigureProject | None:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM figure_projects WHERE id = ?", (project_id,)
            ).fetchone()
        return self._to_project(row) if row else None

    def create(self, project: FigureProject) -> FigureProject:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO figure_projects
                (id, name, requirement, status, blueprint_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    project.id,
                    project.name,
                    project.requirement,
                    project.status.value,
                    None,
                    project.created_at.isoformat(),
                    project.updated_at.isoformat(),
                ),
            )
        self._write_project_file(project)
        return project

    def save_blueprint(
        self, project_id: str, requirement: str, blueprint: FigureBlueprint
    ) -> FigureProject | None:
        updated_at = datetime.now().astimezone()
        blueprint_json = blueprint.model_dump_json(by_alias=True)
        with self.connect() as connection:
            connection.execute(
                """
                UPDATE figure_projects
                SET requirement = ?, status = ?, blueprint_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    requirement,
                    ProjectStatus.BLUEPRINT_READY.value,
                    blueprint_json,
                    updated_at.isoformat(),
                    project_id,
                ),
            )
        project = self.get(project_id)
        if project:
            self._write_project_file(project)
        return project

    def _write_project_file(self, project: FigureProject) -> None:
        project_dir = self.projects_dir / project.id
        project_dir.mkdir(parents=True, exist_ok=True)
        (project_dir / "project.json").write_text(
            project.model_dump_json(by_alias=True, indent=2),
            encoding="utf-8",
        )

    @staticmethod
    def _to_project(row: sqlite3.Row) -> FigureProject:
        blueprint = (
            FigureBlueprint.model_validate(json.loads(row["blueprint_json"]))
            if row["blueprint_json"]
            else None
        )
        return FigureProject(
            id=row["id"],
            name=row["name"],
            requirement=row["requirement"],
            status=row["status"],
            blueprint=blueprint,
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )
