# MVP 架构

## 请求流

```mermaid
flowchart LR
  UI["Electron + Vue"] -->|"HTTP /api/projects"| API["FastAPI"]
  API --> Pipeline["MockFigurePipeline"]
  Pipeline --> Blueprint["FigureBlueprint"]
  API --> SQLite[("SQLite")]
  API --> Files["本地 project.json"]
  Blueprint --> UI
```

## 后续多 Agent 扩展

`AgentContext` 是 Agent 之间的共享信封，`MockFigurePipeline` 将逐步替换为可编排流水线：

1. `IntentRouter`
2. `ResearchUnderstandingAgent`
3. `FigurePlanningAgent`
4. `AssetMappingAgent`
5. `BioRenderMCPAgent`
6. `LayoutAgent`
7. `RevisionAgent`
8. `PublicationQAAgent`
9. `ExportAgent`

每个 Agent 实现统一的异步 `run(context)` 接口。外部依赖通过 adapter
隔离，避免把 OpenAI-compatible 或 BioRender MCP 的协议细节泄漏到领域层。

## 存储

- SQLite 保存可查询的项目元数据与 Blueprint JSON。
- `data/projects/<project-id>/project.json` 保留可迁移的本地项目快照。
- 后续导出的 SVG、PNG、PDF 可与项目快照放在同一目录。

## Schema 对齐

前端共享类型位于 `packages/shared/src/index.ts`，后端 Pydantic 模型位于
`services/agent-server/app/schemas.py`。HTTP 使用 camelCase；Python 内部使用
snake_case。
