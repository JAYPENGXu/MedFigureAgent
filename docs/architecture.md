# MVP 架构

## 请求流

```mermaid
flowchart LR
  UI["Electron + Vue"] -->|"HTTP /api/projects"| API["FastAPI"]
  API --> Pipeline["LangGraph FigurePipeline"]
  Pipeline --> Understand["Research Understanding"]
  Understand --> Plan["Figure Planning"]
  Plan --> QA["Publication QA"]
  Understand -.-> LLM["OpenAI-compatible API"]
  Pipeline --> Blueprint["FigureBlueprint"]
  API --> SQLite[("SQLite")]
  API --> Files["本地 project.json"]
  Blueprint --> UI
```

## 后续多 Agent 扩展

主编排采用 LangGraph 的有界工作流。当前实现：

1. `ResearchUnderstandingAgent`：调用模型提取元素、关系和视觉叙事；无密钥时回退。
2. `FigurePlanningAgent`：分配稳定 ID，并转换为领域 `FigureBlueprint`。
3. `PublicationQAAgent`：检查 Schema、元素唯一性和连线完整性。

修订请求进入 `RevisionAgent`，输入当前蓝图、自然语言指令和可选目标元素 ID。
模型只修改必要部分；无模型时，本地规则支持放大、缩小、位移和常用颜色调整。

后续节点按产品验证结果逐步加入：

1. `AssetMappingAgent`
2. `LayoutAgent`
3. `ExportAgent`

不采用多个 Agent 自由对话。固定的医学制图阶段由图控制；节点内部需要动态
搜索、工具调用时，采用 Claude Code 风格的受限 harness 循环。外部依赖通过
adapter 隔离，避免把 OpenAI-compatible 或 BioRender MCP 协议泄漏到领域层。

模型输出先进入独立 Draft Schema，再转换为领域 Schema。任何未知元素类型、
非法坐标、非法关系类型或悬空连线都会使生成失败，不写入项目存储。

## 存储

- SQLite 保存可查询的项目元数据与 Blueprint JSON。
- `figure_versions` 保存每次生成、修订、资产确认与恢复的不可变快照。
- `data/projects/<project-id>/project.json` 保留可迁移的本地项目快照。
- 后续导出的 SVG、PNG、PDF 可与项目快照放在同一目录。

## BioRender 资产确认

`BioRenderMCPClientAdapter` 使用官方 MCP Python SDK 的 Streamable HTTP client
与 OAuthClientProvider。桌面端发起 OAuth Authorization Code + PKCE，后端执行
动态客户端注册、回调校验和 refresh token 自动刷新。凭据只保存在本地忽略目录，
文件权限为 `0600`。

连接后 adapter 会发现 `search_icons` 工具并规范化候选字段。搜索结果不会自动
进入蓝图；只有用户确认后，`selectedAsset` 才写入元素并创建新版本。认证缺失
或远端失败时只返回 `source=fallback` 的离线候选。

## Schema 对齐

前端共享类型位于 `packages/shared/src/index.ts`，后端 Pydantic 模型位于
`services/agent-server/app/schemas.py`。HTTP 使用 camelCase；Python 内部使用
snake_case。
