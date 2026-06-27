# MedFigure Agent MVP

Windows 桌面端医学论文示意图 Agent 骨架。当前流程：

`用户需求 → FastAPI mock Agent pipeline → Figure Blueprint → Vue 展示 → SQLite 保存`

## 环境要求

- Node.js 20+
- Python 3.10+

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

## 验证

```bash
npm run typecheck
npm run build
cd services/agent-server
pytest
```

架构说明见 [docs/architecture.md](docs/architecture.md)。
