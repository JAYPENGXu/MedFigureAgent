from contextlib import asynccontextmanager
from datetime import datetime
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from .agents import MockFigurePipeline
from .config import get_settings
from .database import ProjectRepository
from .schemas import (
    AgentResponse,
    CreateProjectRequest,
    FigureBlueprint,
    FigureProject,
    GenerateBlueprintRequest,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    repository = ProjectRepository(settings.database_path, settings.projects_dir)
    repository.initialize()
    app.state.repository = repository
    app.state.pipeline = MockFigurePipeline()
    yield


app = FastAPI(
    title="MedFigure Agent Server",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def repository(request: Request) -> ProjectRepository:
    return request.app.state.repository


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "medfigure-agent-server"}


@app.get("/api/projects", response_model=list[FigureProject])
async def list_projects(request: Request) -> list[FigureProject]:
    return repository(request).list()


@app.get("/api/projects/{project_id}", response_model=FigureProject)
async def get_project(project_id: str, request: Request) -> FigureProject:
    project = repository(request).get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Figure Project 不存在")
    return project


@app.post("/api/projects", response_model=FigureProject, status_code=201)
async def create_project(
    payload: CreateProjectRequest, request: Request
) -> FigureProject:
    now = datetime.now().astimezone()
    project = FigureProject(
        id=str(uuid4()),
        name=payload.name.strip(),
        created_at=now,
        updated_at=now,
    )
    return repository(request).create(project)


@app.post(
    "/api/projects/{project_id}/blueprint",
    response_model=AgentResponse[FigureBlueprint],
)
async def generate_blueprint(
    project_id: str,
    payload: GenerateBlueprintRequest,
    request: Request,
) -> AgentResponse[FigureBlueprint]:
    repo = repository(request)
    if not repo.get(project_id):
        raise HTTPException(status_code=404, detail="Figure Project 不存在")
    blueprint, trace = await request.app.state.pipeline.generate(
        project_id, payload.requirement.strip()
    )
    repo.save_blueprint(project_id, payload.requirement.strip(), blueprint)
    return AgentResponse(
        success=True,
        message="Mock Figure Blueprint 已生成并保存",
        data=blueprint,
        agent_trace=trace,
    )
