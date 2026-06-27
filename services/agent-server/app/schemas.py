from datetime import datetime
from enum import Enum
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field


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


DataT = TypeVar("DataT")


class AgentResponse(APIModel, Generic[DataT]):
    success: bool
    message: str
    data: DataT | None = None
    agent_trace: list[str] = Field(default_factory=list)


class CreateProjectRequest(APIModel):
    name: str = Field(min_length=1, max_length=120)


class GenerateBlueprintRequest(APIModel):
    requirement: str = Field(min_length=3, max_length=10_000)
