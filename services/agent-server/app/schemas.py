from datetime import datetime
from enum import Enum
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator


def to_camel(value: str) -> str:
    parts = value.split("_")
    return parts[0] + "".join(part.capitalize() for part in parts[1:])


class APIModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        serialize_by_alias=True,
    )


class ProjectStatus(str, Enum):
    DRAFT = "draft"
    BLUEPRINT_READY = "blueprint_ready"
    ARCHIVED = "archived"


class ElementKind(str, Enum):
    CELL = "cell"
    MOLECULE = "molecule"
    PROTEIN = "protein"
    ORGAN = "organ"
    ARROW = "arrow"
    LABEL = "label"
    CONTAINER = "container"
    CUSTOM = "custom"


class FigureCanvas(APIModel):
    width: int = 1600
    height: int = 1000
    background_color: str = "#FFFFFF"
    orientation: Literal["landscape", "portrait", "square"] = "landscape"
    grid_enabled: bool = True


class FigureAsset(APIModel):
    id: str
    name: str
    source: Literal["biorender", "fallback"]
    asset_type: str = "icon"
    preview_url: str | None = None
    external_url: str | None = None
    query: str = ""


class VisualElement(APIModel):
    id: str
    kind: ElementKind
    label: str
    description: str
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    width: float = Field(gt=0, le=100)
    height: float = Field(gt=0, le=100)
    style: dict[str, str | int | float | bool] = Field(default_factory=dict)
    asset_query: str | None = None
    selected_asset: FigureAsset | None = None
    children: list[str] = Field(default_factory=list)


class FigureConnection(APIModel):
    source_id: str
    target_id: str
    label: str | None = None
    style: Literal["activation", "inhibition", "transport", "association"]


class FigureBlueprint(APIModel):
    id: str
    title: str
    summary: str
    canvas: FigureCanvas
    elements: list[VisualElement]
    connections: list[FigureConnection] = Field(default_factory=list)
    legend: list[str] = Field(default_factory=list)
    layout_notes: list[str] = Field(default_factory=list)
    created_at: datetime


class FigureProject(APIModel):
    id: str
    name: str
    requirement: str = ""
    status: ProjectStatus = ProjectStatus.DRAFT
    blueprint: FigureBlueprint | None = None
    created_at: datetime
    updated_at: datetime


class EditInstruction(APIModel):
    project_id: str
    instruction: str
    target_element_ids: list[str] = Field(default_factory=list)


class RevisionRequest(APIModel):
    instruction: str = Field(min_length=2, max_length=4000)
    target_element_ids: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("instruction")
    @classmethod
    def instruction_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("修改指令至少需要 2 个字符")
        return value


class FigureVersionSummary(APIModel):
    id: str
    project_id: str
    version_number: int
    reason: str
    created_at: datetime


class FigureVersion(FigureVersionSummary):
    blueprint: FigureBlueprint


class AssetSearchRequest(APIModel):
    element_id: str
    query: str | None = Field(default=None, max_length=300)


class AssetSearchResponse(APIModel):
    element_id: str
    query: str
    candidates: list[FigureAsset]


class ConfirmAssetRequest(APIModel):
    element_id: str
    asset: FigureAsset


DataT = TypeVar("DataT")


class AgentResponse(APIModel, Generic[DataT]):
    success: bool
    message: str
    data: DataT | None = None
    agent_trace: list[str] = Field(default_factory=list)


class CreateProjectRequest(APIModel):
    name: str = Field(min_length=1, max_length=120)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("项目名称不能为空")
        return value


class GenerateBlueprintRequest(APIModel):
    requirement: str = Field(min_length=3, max_length=10_000)

    @field_validator("requirement")
    @classmethod
    def requirement_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("图示需求至少需要 3 个字符")
        return value
