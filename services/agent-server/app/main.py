from contextlib import asynccontextmanager
from datetime import datetime
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from .adapters.openai_compatible import OpenAICompatibleClient, OpenAICompatibleConfig
from .adapters.biorender_mcp import BioRenderMCPClientAdapter, BioRenderMCPConfig
from .agents import FigurePipeline
from .config import get_settings
from .database import ProjectRepository
from .schemas import (
    AgentResponse,
    AssetSearchRequest,
    AssetSearchResponse,
    ConfirmAssetRequest,
    CreateProjectRequest,
    FigureBlueprint,
    FigureProject,
    FigureVersion,
    FigureVersionSummary,
    GenerateBlueprintRequest,
    RevisionRequest,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    repository = ProjectRepository(settings.database_path, settings.projects_dir)
    repository.initialize()
    app.state.repository = repository
    client = (
        OpenAICompatibleClient(
            OpenAICompatibleConfig(
                base_url=settings.openai_base_url,
                api_key=settings.openai_api_key,
                model=settings.openai_model,
            )
        )
        if settings.openai_api_key
        else None
    )
    app.state.pipeline = FigurePipeline(client)
    app.state.asset_search = BioRenderMCPClientAdapter(
        BioRenderMCPConfig(
            url=settings.biorender_mcp_url,
            oauth_storage_path=settings.biorender_oauth_storage_path,
            redirect_uri=settings.biorender_oauth_redirect_uri,
        )
    )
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


@app.get("/api/integrations/biorender/status")
async def biorender_status(request: Request) -> dict:
    return await request.app.state.asset_search.auth_status()


@app.post("/api/integrations/biorender/connect")
async def connect_biorender(request: Request) -> dict[str, str]:
    try:
        authorization_url = await request.app.state.asset_search.begin_auth()
    except Exception as error:
        status = await request.app.state.asset_search.auth_status()
        raise HTTPException(
            status_code=502,
            detail=status.get("error") or "无法启动 BioRender OAuth 授权",
        ) from error
    return {"authorizationUrl": authorization_url}


@app.get(
    "/api/integrations/biorender/callback",
    response_class=HTMLResponse,
)
async def biorender_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> HTMLResponse:
    if error or not code:
        return HTMLResponse(
            "<h2>BioRender 授权失败</h2><p>可以关闭此窗口后重试。</p>",
            status_code=400,
        )
    try:
        await request.app.state.asset_search.complete_auth(code, state)
    except Exception:
        return HTMLResponse(
            "<h2>BioRender 授权未完成</h2><p>可以关闭此窗口后重试。</p>",
            status_code=502,
        )
    return HTMLResponse(
        "<h2>BioRender 已连接</h2><p>现在可以关闭此窗口并返回 MedFigure。</p>"
    )


@app.delete("/api/integrations/biorender")
async def disconnect_biorender(request: Request) -> dict[str, bool]:
    await request.app.state.asset_search.disconnect()
    return {"connected": False}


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
        name=payload.name,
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
    try:
        blueprint, trace = await request.app.state.pipeline.generate(
            project_id, payload.requirement
        )
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail="蓝图生成失败：模型响应或结构校验未通过",
        ) from error
    repo.save_blueprint(project_id, payload.requirement, blueprint)
    return AgentResponse(
        success=True,
        message="Figure Blueprint 已生成并保存",
        data=blueprint,
        agent_trace=trace,
    )


@app.get(
    "/api/projects/{project_id}/versions",
    response_model=list[FigureVersionSummary],
)
async def list_versions(
    project_id: str, request: Request
) -> list[FigureVersionSummary]:
    if not repository(request).get(project_id):
        raise HTTPException(status_code=404, detail="Figure Project 不存在")
    return repository(request).list_versions(project_id)


@app.get(
    "/api/projects/{project_id}/versions/{version_id}",
    response_model=FigureVersion,
)
async def get_version(
    project_id: str, version_id: str, request: Request
) -> FigureVersion:
    version = repository(request).get_version(project_id, version_id)
    if not version:
        raise HTTPException(status_code=404, detail="蓝图版本不存在")
    return version


@app.post(
    "/api/projects/{project_id}/versions/{version_id}/restore",
    response_model=FigureProject,
)
async def restore_version(
    project_id: str, version_id: str, request: Request
) -> FigureProject:
    repo = repository(request)
    project = repo.get(project_id)
    version = repo.get_version(project_id, version_id)
    if not project or not version:
        raise HTTPException(status_code=404, detail="蓝图版本不存在")
    saved = repo.save_blueprint(
        project_id,
        project.requirement,
        version.blueprint,
        reason=f"恢复版本 v{version.version_number}",
    )
    if not saved:
        raise HTTPException(status_code=404, detail="Figure Project 不存在")
    return saved


@app.post(
    "/api/projects/{project_id}/revisions",
    response_model=AgentResponse[FigureBlueprint],
)
async def revise_blueprint(
    project_id: str,
    payload: RevisionRequest,
    request: Request,
) -> AgentResponse[FigureBlueprint]:
    repo = repository(request)
    project = repo.get(project_id)
    if not project or not project.blueprint:
        raise HTTPException(status_code=404, detail="尚无可修改的 Figure Blueprint")
    try:
        blueprint, trace = await request.app.state.pipeline.revise(
            project_id,
            project.requirement,
            project.blueprint,
            payload.instruction,
            payload.target_element_ids,
        )
    except Exception as error:
        raise HTTPException(status_code=502, detail="蓝图修改失败") from error
    repo.save_blueprint(
        project_id,
        project.requirement,
        blueprint,
        reason=f"自然语言修改：{payload.instruction}",
    )
    return AgentResponse(
        success=True,
        message="修改已应用并保存为新版本",
        data=blueprint,
        agent_trace=trace,
    )


@app.post(
    "/api/projects/{project_id}/assets/search",
    response_model=AssetSearchResponse,
)
async def search_assets(
    project_id: str,
    payload: AssetSearchRequest,
    request: Request,
) -> AssetSearchResponse:
    project = repository(request).get(project_id)
    if not project or not project.blueprint:
        raise HTTPException(status_code=404, detail="尚无可映射资产的蓝图")
    element = next(
        (item for item in project.blueprint.elements if item.id == payload.element_id),
        None,
    )
    if not element:
        raise HTTPException(status_code=404, detail="目标元素不存在")
    query = (payload.query or element.asset_query or element.label).strip()
    candidates = await request.app.state.asset_search.search_assets(query)
    return AssetSearchResponse(
        element_id=element.id,
        query=query,
        candidates=candidates,
    )


@app.post(
    "/api/projects/{project_id}/assets/confirm",
    response_model=FigureProject,
)
async def confirm_asset(
    project_id: str,
    payload: ConfirmAssetRequest,
    request: Request,
) -> FigureProject:
    repo = repository(request)
    project = repo.get(project_id)
    if not project or not project.blueprint:
        raise HTTPException(status_code=404, detail="尚无可映射资产的蓝图")
    blueprint = project.blueprint.model_copy(deep=True)
    element = next(
        (item for item in blueprint.elements if item.id == payload.element_id),
        None,
    )
    if not element:
        raise HTTPException(status_code=404, detail="目标元素不存在")
    element.selected_asset = payload.asset
    saved = repo.save_blueprint(
        project_id,
        project.requirement,
        blueprint,
        reason=f"确认资产：{element.label} → {payload.asset.name}",
    )
    if not saved:
        raise HTTPException(status_code=404, detail="Figure Project 不存在")
    return saved
