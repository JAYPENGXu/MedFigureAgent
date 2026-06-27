# MedFigure Agent MVP

Windows 桌面端医学论文示意图 Agent MVP。当前流程：

`用户需求 → LangGraph 工作流 → 结构校验 → Figure Blueprint → SVG 预览 → SQLite 保存`

未配置 `OPENAI_API_KEY` 时，系统使用确定性的本地回退蓝图，便于离线开发；
配置后会调用 OpenAI-compatible `/chat/completions` 接口生成需求相关蓝图。

当前还支持：

- 选中元素后用自然语言进行局部修改。
- 每次生成、修改、资产确认和版本恢复都会创建不可变历史版本。
- 按元素搜索 BioRender 图标候选，用户确认后才写入蓝图。

## 环境要求

- Node.js 20+
- Python 3.10+

WSL 推荐使用 nvm：

```bash
nvm install 20
nvm use 20
node --version  # 应为 v20.x
npm ci
```

仓库包含 `.nvmrc`；之后进入目录执行 `nvm use` 即可。不要使用 Node 18
安装依赖，否则 npm 可能漏装 Rollup/esbuild 的 Linux 可选二进制。

WSL 中如果以 root 用户启动，开发脚本仅对 Electron 开发进程使用
`--no-sandbox`；生产打包不会关闭 Chromium sandbox。日常开发仍建议使用普通用户。

## 启动后端

```bash
cd services/agent-server
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

服务默认运行于 `http://127.0.0.1:8000`，API 文档位于 `/docs`。

## 启动桌面端

另开终端：

```bash
npm install
npm run dev
```

Vite renderer 就绪后 Electron 会自动启动。开发时也可执行
`npm run dev:renderer -w @medfigure/desktop` 只查看浏览器界面。

模型配置复制自 `.env.example`。兼容服务可通过 `OPENAI_BASE_URL`、
`OPENAI_API_KEY` 和 `OPENAI_MODEL` 切换。

BioRender 通过桌面端左下角的“连接”按钮执行 OAuth PKCE 授权。Access token、
refresh token 和动态客户端信息保存在本地 `data/biorender_oauth.json`，文件权限
限制为当前用户可读写；搜索时会自动刷新。未授权或远端不可用时，只返回明确
标记为“离线候选”的占位结果。

## 验证

```bash
npm run typecheck
npm run build
cd services/agent-server
pytest
```

后端测试强制禁用真实模型调用，不依赖外网或 API key。

架构说明见 [docs/architecture.md](docs/architecture.md)。
