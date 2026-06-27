from datetime import datetime
from uuid import uuid4

from ..schemas import (
    FigureBlueprint,
    FigureCanvas,
    FigureConnection,
    VisualElement,
)
from .base import AgentContext


class MockFigurePipeline:
    """Deterministic MVP pipeline with the same contract as future agents."""

    async def generate(
        self, project_id: str, requirement: str
    ) -> tuple[FigureBlueprint, list[str]]:
        context = AgentContext(project_id=project_id, requirement=requirement)
        context.trace.extend(
            [
                "IntentRouter: identified figure_generation intent",
                "ResearchUnderstandingAgent: extracted mock biological entities",
                "FigurePlanningAgent: created left-to-right mechanism narrative",
                "AssetMappingAgent: prepared BioRender search queries",
                "LayoutAgent: assigned normalized canvas positions",
                "PublicationQAAgent: mock structural checks passed",
            ]
        )
        short_requirement = (
            requirement if len(requirement) <= 90 else requirement[:87] + "…"
        )
        tumor_id, signal_id, immune_id = (str(uuid4()) for _ in range(3))
        blueprint = FigureBlueprint(
            id=str(uuid4()),
            title="医学机制示意图蓝图",
            summary=f"根据需求“{short_requirement}”生成的 mock 结构化蓝图。",
            canvas=FigureCanvas(),
            elements=[
                VisualElement(
                    id=tumor_id,
                    kind="cell",
                    label="起始细胞 / 组织",
                    description="机制图的上游生物学主体，后续由理解 Agent 精确识别。",
                    x=20,
                    y=50,
                    width=16,
                    height=22,
                    style={"fill": "#DDF0E8", "stroke": "#4E9B7E"},
                    asset_query="biological source cell medical illustration",
                ),
                VisualElement(
                    id=signal_id,
                    kind="molecule",
                    label="关键信号通路",
                    description="承载激活、抑制或转运关系的核心分子机制。",
                    x=50,
                    y=50,
                    width=15,
                    height=18,
                    style={"fill": "#FFF1C9", "stroke": "#D4A23C"},
                    asset_query="cell signaling pathway molecule",
                ),
                VisualElement(
                    id=immune_id,
                    kind="cell",
                    label="效应细胞 / 结局",
                    description="展示下游细胞响应、表型变化或临床相关结局。",
                    x=80,
                    y=50,
                    width=16,
                    height=22,
                    style={"fill": "#E8E4F5", "stroke": "#796AA8"},
                    asset_query="effector cell scientific illustration",
                ),
            ],
            connections=[
                FigureConnection(
                    source_id=tumor_id,
                    target_id=signal_id,
                    label="调控",
                    style="activation",
                ),
                FigureConnection(
                    source_id=signal_id,
                    target_id=immune_id,
                    label="影响",
                    style="inhibition",
                ),
            ],
            legend=[
                "绿色：上游生物学主体",
                "黄色：分子或信号过程",
                "紫色：下游效应与结局",
            ],
            layout_notes=[
                "采用从左至右的机制叙事，减少交叉连线。",
                "颜色仅用于区分功能模块，不代表定量数据。",
                "正式绘图前需确认具体实体、通路方向和图注语言。",
            ],
            created_at=datetime.now().astimezone(),
        )
        return blueprint, context.trace
