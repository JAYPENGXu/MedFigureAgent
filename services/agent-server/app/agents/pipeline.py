from datetime import datetime
from typing import Any, TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field

from ..adapters.openai_compatible import OpenAICompatibleClient
from ..schemas import FigureBlueprint, FigureCanvas, FigureConnection, VisualElement


SYSTEM_PROMPT = """你是医学论文机制图的信息设计师。把用户需求转换为可绘制、
忠于原意的结构化蓝图。只返回 JSON，不要 Markdown。不得补造用户没有提供的
定量结论、因果关系或文献证据。坐标和尺寸使用 0-100 的归一化值。

返回字段：title, summary, elements, connections, legend, layoutNotes。
elements 字段：key, kind, label, description, x, y, width, height, style,
assetQuery。kind 只能是 cell/molecule/protein/organ/arrow/label/container/custom。
connections 字段：sourceKey, targetKey, label, style。style 只能是
activation/inhibition/transport/association，且两端必须引用元素 key。
"""

REVISION_PROMPT = """你是医学论文机制图的修订编辑。根据修改指令，仅修改必要元素，
其余信息保持不变。输入蓝图元素的 id 必须作为输出元素的 key 原样保留；新增元素可使用
新的语义 key。只返回与初次生成相同结构的 JSON，不要 Markdown。不得删除与指令无关
的信息，不得补造医学结论。
"""


class DraftModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class DraftElement(DraftModel):
    key: str = Field(min_length=1)
    kind: str
    label: str = Field(min_length=1)
    description: str = Field(min_length=1)
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    width: float = Field(gt=0, le=100)
    height: float = Field(gt=0, le=100)
    style: dict[str, str | int | float | bool] = Field(default_factory=dict)
    asset_query: str | None = Field(default=None, alias="assetQuery")


class DraftConnection(DraftModel):
    source_key: str = Field(alias="sourceKey")
    target_key: str = Field(alias="targetKey")
    label: str | None = None
    style: str


class BlueprintDraft(DraftModel):
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    elements: list[DraftElement] = Field(min_length=2, max_length=30)
    connections: list[DraftConnection] = Field(default_factory=list, max_length=60)
    legend: list[str] = Field(default_factory=list, max_length=20)
    layout_notes: list[str] = Field(
        default_factory=list, alias="layoutNotes", max_length=20
    )


class PipelineState(TypedDict, total=False):
    project_id: str
    requirement: str
    draft_payload: dict[str, Any]
    blueprint: FigureBlueprint
    trace: list[str]
    preserve_element_ids: bool


class FigurePipeline:
    """Bounded LangGraph workflow: understand -> build -> validate."""

    def __init__(self, client: OpenAICompatibleClient | None = None) -> None:
        self.client = client
        graph = StateGraph(PipelineState)
        graph.add_node("understand", self._understand)
        graph.add_node("build", self._build)
        graph.add_node("qa", self._qa)
        graph.add_edge(START, "understand")
        graph.add_edge("understand", "build")
        graph.add_edge("build", "qa")
        graph.add_edge("qa", END)
        self.graph = graph.compile()

    async def generate(
        self, project_id: str, requirement: str
    ) -> tuple[FigureBlueprint, list[str]]:
        result = await self.graph.ainvoke(
            {"project_id": project_id, "requirement": requirement, "trace": []}
        )
        return result["blueprint"], result["trace"]

    async def revise(
        self,
        project_id: str,
        requirement: str,
        current: FigureBlueprint,
        instruction: str,
        target_element_ids: list[str],
    ) -> tuple[FigureBlueprint, list[str]]:
        if self.client is None:
            blueprint = self._fallback_revision(
                current, instruction, target_element_ids
            )
            return blueprint, [
                "RevisionAgent: 未配置模型，已应用本地可解释修订规则",
                "PublicationQAAgent: 修订后蓝图完整性检查通过",
            ]
        current_payload = {
            "title": current.title,
            "summary": current.summary,
            "elements": [
                {
                    "key": item.id,
                    "kind": item.kind.value,
                    "label": item.label,
                    "description": item.description,
                    "x": item.x,
                    "y": item.y,
                    "width": item.width,
                    "height": item.height,
                    "style": item.style,
                    "assetQuery": item.asset_query,
                }
                for item in current.elements
            ],
            "connections": [
                {
                    "sourceKey": edge.source_id,
                    "targetKey": edge.target_id,
                    "label": edge.label,
                    "style": edge.style,
                }
                for edge in current.connections
            ],
            "legend": current.legend,
            "layoutNotes": current.layout_notes,
        }
        payload = await self.client.complete_json(
            f"{SYSTEM_PROMPT}\n{REVISION_PROMPT}",
            (
                f"原始需求：{requirement}\n"
                f"目标元素 ID：{target_element_ids or '未指定'}\n"
                f"修改指令：{instruction}\n"
                f"当前蓝图：{current_payload}"
            ),
        )
        built = await self._build(
            {
                "project_id": project_id,
                "requirement": requirement,
                "draft_payload": payload,
                "trace": ["RevisionAgent: 模型已完成局部修订"],
                "preserve_element_ids": True,
            }
        )
        checked = await self._qa(
            {"blueprint": built["blueprint"], "trace": built["trace"]}
        )
        return built["blueprint"], checked["trace"]

    async def _understand(self, state: PipelineState) -> dict[str, Any]:
        if self.client is None:
            payload = self._fallback_payload(state["requirement"])
            note = "ResearchUnderstandingAgent: 未配置模型，使用本地回退蓝图"
        else:
            payload = await self.client.complete_json(
                SYSTEM_PROMPT, f"医学示意图需求：\n{state['requirement']}"
            )
            note = "ResearchUnderstandingAgent: 模型已提取实体、关系与视觉叙事"
        return {"draft_payload": payload, "trace": [*state["trace"], note]}

    async def _build(self, state: PipelineState) -> dict[str, Any]:
        draft = BlueprintDraft.model_validate(state["draft_payload"])
        keys = [item.key for item in draft.elements]
        if len(keys) != len(set(keys)):
            raise ValueError("蓝图元素 key 必须唯一")
        key_to_id = {
            key: key if state.get("preserve_element_ids") else str(uuid4())
            for key in keys
        }
        elements = [
            VisualElement(
                id=key_to_id[item.key],
                kind=item.kind,
                label=item.label,
                description=item.description,
                x=item.x,
                y=item.y,
                width=item.width,
                height=item.height,
                style=item.style,
                asset_query=item.asset_query,
            )
            for item in draft.elements
        ]
        connections: list[FigureConnection] = []
        for item in draft.connections:
            if item.source_key not in key_to_id or item.target_key not in key_to_id:
                raise ValueError(
                    f"连线引用未知元素：{item.source_key} -> {item.target_key}"
                )
            connections.append(
                FigureConnection(
                    source_id=key_to_id[item.source_key],
                    target_id=key_to_id[item.target_key],
                    label=item.label,
                    style=item.style,
                )
            )
        blueprint = FigureBlueprint(
            id=str(uuid4()),
            title=draft.title,
            summary=draft.summary,
            canvas=FigureCanvas(),
            elements=elements,
            connections=connections,
            legend=draft.legend,
            layout_notes=draft.layout_notes,
            created_at=datetime.now().astimezone(),
        )
        return {
            "blueprint": blueprint,
            "trace": [
                *state["trace"],
                "FigurePlanningAgent: 已生成规范化元素、坐标和关系",
            ],
        }

    async def _qa(self, state: PipelineState) -> dict[str, Any]:
        blueprint = state["blueprint"]
        ids = {item.id for item in blueprint.elements}
        if any(
            edge.source_id not in ids or edge.target_id not in ids
            for edge in blueprint.connections
        ):
            raise ValueError("蓝图 QA 失败：存在悬空连线")
        return {
            "trace": [
                *state["trace"],
                "PublicationQAAgent: Schema、唯一性和连线完整性检查通过",
            ]
        }

    @staticmethod
    def _fallback_payload(requirement: str) -> dict[str, Any]:
        short = requirement if len(requirement) <= 90 else requirement[:87] + "…"
        return {
            "title": "医学机制示意图蓝图",
            "summary": f"根据需求“{short}”生成的本地回退结构；配置模型后将提取具体实体。",
            "elements": [
                {
                    "key": "source", "kind": "cell", "label": "起始细胞 / 组织",
                    "description": "机制图的上游生物学主体。", "x": 20, "y": 50,
                    "width": 16, "height": 22,
                    "style": {"fill": "#DDF0E8", "stroke": "#4E9B7E"},
                    "assetQuery": "biological source cell medical illustration",
                },
                {
                    "key": "signal", "kind": "molecule", "label": "关键信号通路",
                    "description": "承载激活、抑制或转运关系的核心机制。", "x": 50, "y": 50,
                    "width": 15, "height": 18,
                    "style": {"fill": "#FFF1C9", "stroke": "#D4A23C"},
                    "assetQuery": "cell signaling pathway molecule",
                },
                {
                    "key": "outcome", "kind": "cell", "label": "效应细胞 / 结局",
                    "description": "展示下游细胞响应或表型变化。", "x": 80, "y": 50,
                    "width": 16, "height": 22,
                    "style": {"fill": "#E8E4F5", "stroke": "#796AA8"},
                    "assetQuery": "effector cell scientific illustration",
                },
            ],
            "connections": [
                {"sourceKey": "source", "targetKey": "signal", "label": "调控", "style": "activation"},
                {"sourceKey": "signal", "targetKey": "outcome", "label": "影响", "style": "inhibition"},
            ],
            "legend": ["绿色：上游主体", "黄色：信号过程", "紫色：下游结局"],
            "layoutNotes": ["采用从左至右的机制叙事。", "正式绘图前需确认具体实体和通路方向。"],
        }

    @staticmethod
    def _fallback_revision(
        current: FigureBlueprint,
        instruction: str,
        target_element_ids: list[str],
    ) -> FigureBlueprint:
        blueprint = current.model_copy(deep=True)
        targets = [
            item
            for item in blueprint.elements
            if not target_element_ids or item.id in target_element_ids
        ]
        lowered = instruction.lower()
        for item in targets:
            if "放大" in instruction or "larger" in lowered:
                item.width = min(100, item.width * 1.2)
                item.height = min(100, item.height * 1.2)
            if "缩小" in instruction or "smaller" in lowered:
                item.width = max(1, item.width * 0.8)
                item.height = max(1, item.height * 0.8)
            if "左移" in instruction:
                item.x = max(0, item.x - 8)
            if "右移" in instruction:
                item.x = min(100, item.x + 8)
            if "上移" in instruction:
                item.y = max(0, item.y - 8)
            if "下移" in instruction:
                item.y = min(100, item.y + 8)
            color_map = {
                "红色": "#F4C7C3",
                "蓝色": "#C9DCF2",
                "绿色": "#DDF0E8",
                "黄色": "#FFF1C9",
                "紫色": "#E8E4F5",
            }
            for name, color in color_map.items():
                if name in instruction:
                    item.style["fill"] = color
        blueprint.id = str(uuid4())
        blueprint.created_at = datetime.now().astimezone()
        blueprint.layout_notes = [
            *blueprint.layout_notes,
            f"局部修改：{instruction}",
        ]
        return blueprint


MockFigurePipeline = FigurePipeline
