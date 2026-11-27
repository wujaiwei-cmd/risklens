# RiskLens · 项目风险控制台

> 一个 Claude 辅助、本地优先的轻量项目管理工具：把风险录入、变化跟踪和中英双语报告串成一条可复用的工作流。

RiskLens 不试图替代 Jira、飞书或完整的项目管理系统。它专注一件事：**持续维护一份可信的项目风险台账，并随时生成可以直接放进周报或 PPT 的中英双语风险报告。**

![风险总览](docs/screenshots/overview.png)

## 功能一览

- **风险台账**：手工新建/编辑风险，记录中英文标题、描述、影响程度、可能性、优先级、负责人、截止日期、状态与处理建议。
- **Claude 辅助研判**：按需调用 Anthropic Messages API，自动完成语义归类、影响/可能性建议、P1–P4 排序，以及中英双语处置建议草稿。所有建议需要用户点击「采用」才会写入表单。
- **批量导入**：支持 CSV 与 Excel（`.xlsx`）。先按风险编号精确匹配，再按标题相似度识别历史风险；可选择「合并更新」或「跳过重复」，默认会保留完整历史版本。
- **连续跟踪**：每次导出都会保存一份风险快照；下一次报告自动标记新增、内容更新、状态变化与本阶段关闭的风险。
- **高影响聚焦**：影响程度 ≥ 4 且未关闭的风险会在列表、报告预览和 PDF 中用暖色突出。
- **一键三件套导出**：PDF、Markdown、JSON 同时归档并打包为 ZIP，也可单独导出或复制 Markdown。
- **完整变更日志**：每一次风险创建、字段变更、状态流转、导入和报告归档都写入本地 SQLite，并在「变更记录」页可视回看。
- **本地优先**：风险和日志默认不出本机。只有主动点击 AI 分析（或导入时勾选自动分析）时，风险文本才会发送给 Claude API。

![报告预览中心](docs/screenshots/report.png)

Claude 建议以草稿形式展示，只有点击「采用评估与建议」后才会写入表单；保存时仍需人工确认。截图使用的是无 Key 时的本地规则回退模式。

![Claude 分析草稿](docs/screenshots/ai-draft.png)

## 快速开始（macOS）

### 环境要求

- macOS 13+（Windows / Linux 也可运行）
- Python **3.11+**（推荐 3.12）
- Node.js 18+ **仅在重新构建前端时需要**；仓库已包含构建好的 `frontend/dist`，正常启动不需要 Node。

### 方式一：一条命令启动

```bash
cd Claude风险报告工具开发
bash start.sh
```

首次启动会：

1. 创建 `.venv` 并安装 Python 依赖；
2. 从 `.env.example` 复制出 `.env`；
3. 自动写入 9 条演示风险、上周对比基线和完整历史；
4. 在 <http://127.0.0.1:8000> 打开应用。

> 如果提示没有执行权限，直接运行 `bash start.sh` 即可，不需要 `chmod`。

### 方式二：手动启动

```bash
cd Claude风险报告工具开发
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

浏览器打开 <http://127.0.0.1:8000>；API 文档在 <http://127.0.0.1:8000/docs>。

首次运行且数据库为空时，会自动导入演示数据。若想从空白台账开始：

```bash
# 在启动服务前：
export RISKLENS_AUTO_SEED=0
uvicorn backend.main:app --reload
```

### 修改前端后重新构建

```bash
cd frontend
npm install
npm run build
```

`npm run dev` 可在 5173 端口启动 Vite 开发服务器，并自动把 `/api` 代理到 8000 端口。开发模式下也可同时运行：

```bash
# 终端 A
uvicorn backend.main:app --reload --port 8000
# 终端 B
cd frontend && npm run dev
```

## Claude API 配置

复制 `.env.example` 为 `.env`，填入 API Key：

```dotenv
ANTHROPIC_API_KEY=sk-ant-xxxxxxxx
CLAUDE_MODEL=claude-sonnet-4-5
```

修改后**重启后端服务**。前端右上角的标志会从 `LOCAL` 变成 `CLAUDE`，设置页也会显示当前模型。

可配置项：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `ANTHROPIC_API_KEY` | 空 | 为空时使用本地规则模式，所有功能仍可运行，但不做真实语义翻译 |
| `CLAUDE_MODEL` | `claude-sonnet-4-5` | 可替换为账号可用的任意 Claude 模型/别名 |
| `CLAUDE_BASE_URL` | `https://api.anthropic.com` | 兼容网关/代理时可覆盖 |
| `CLAUDE_TIMEOUT_SECONDS` | `45` | 单次 API 请求超时 |
| `CLAUDE_MAX_TOKENS` | `1600` | Claude 返回的结构化分析上限 |
| `RISKLENS_AUTO_SEED` | `1` | 设为 `0` 可关闭首次演示数据 |

**没有 API Key 时会发生什么？**

- 「Claude 分析」按钮仍可用，会明确标注 `LOCAL`，使用可解释的关键词规则做分类、评分和建议草稿；
- 英文标题/描述不会被自动翻译，仍会保存在本地，可在表单中手填；
- API 调用失败时自动回退到本地草稿，不会丢失表单内容；
- 演示数据本身已包含完整双语内容，因此验收和导出不受影响。

**费用提示**：一次「分析并起草」≈ 一次 Claude Messages 调用。批量导入勾选「自动生成处置建议」时，会按行逐条调用，建议先用小文件试跑。API Key 只从服务端环境变量读取，不写入数据库、不返回给浏览器。

## 演示数据与样例文件

- `demo_exports/`：一份由演示基线生成的完整导出合集，包含 PDF、Markdown、JSON 与 ZIP。
- `samples/RiskLens_Import_Template.xlsx`：带填写说明和两个示例行的导入模板。
- `samples/risks_import_demo.csv`：可直接拖入导入窗口的 UTF-8 CSV 样例。
- 应用内「批量导入」窗口也可直接下载 Excel 模板。

演示库内置了 9 条风险，覆盖技术、合规、资源、成本、质量、外部供应商等分类；其中包含 7 条活跃风险、2 条已关闭风险、4 条高影响风险和一份上周报告基线。首次打开报告中心时，可以看到「新增 1 / 更新 3 / 关闭 1」的差异展示。

> `demo_exports/` 是导出的静态样例文件；应用实际运行的数据库和导出目录是 `data/`。两者相互独立，重新运行演示不会覆盖样例文件。

## 使用流程

1. **录入风险**：点击「新建风险」；中文标题必填，建议同时填写英文，或让 Claude 在分析时补齐。
2. **Claude 分析**：在编辑抽屉中点击「分析并起草」，审阅分类、评分、摘要和双语建议；点击「采用评估与建议」后，这些内容才会成为表单草稿，最终仍需「保存变更」。
3. **导入历史台账**：拖入 CSV/XLSX，选择重复处理策略。导入结果会显示每行的新建/更新/跳过/失败状态和匹配到的风险编号。
4. **持续跟踪**：在风险详情中直接切换「开放 / 处理中 / 已关闭」。每次修改都会记录操作者、时间、字段前后值和风险版本号。
5. **生成报告**：在报告中心实时预览中英双语报告，选择是否包含已关闭风险，点击「一键导出三件套」。
6. **归档与回看**：每次导出都会形成独立报告快照；导出档案区域可重新下载 PDF、Markdown、JSON 或 ZIP。下一份报告会以本次快照为基线自动计算变化。

## 导入字段说明

支持 `.csv`、`.xlsx`；不支持旧版 `.xls`（请先在 Excel 中另存为 `.xlsx`）。单次最多 **500 行、8 MB**。

| 字段 | 必填 | 示例 / 可识别表头 |
| --- | --- | --- |
| 风险标题 | ✅ | 风险标题、风险名称、风险、title、title_zh |
| 英文标题 |  | 英文标题、English title |
| 风险描述 |  | 描述、风险描述、description |
| 英文描述 |  | English description |
| 分类 |  | 技术/进度/成本/质量/资源/外部/合规/范围/其他，或 category |
| 负责人 |  | 负责人、责任人、owner |
| 状态 |  | 开放 Open、处理中 In Progress、已关闭 Closed |
| 可能性 / 影响程度 |  | 1–5，也可填写 高/中/低、High/Medium/Low |
| 处理建议 |  | 处理建议、应对措施、mitigation、response |
| 截止日期 |  | `YYYY-MM-DD`；Excel 日期也可识别 |
| 标签 |  | 逗号分隔 |
| 风险编号 |  | 可选；填了会优先按编号匹配已有风险 |

### 重复风险识别

1. 如果行里有「风险编号」，优先按编号精确匹配；
2. 否则对标题做归一化（去除空格、标点、大小写差异）并计算相似度；
3. 相似度 ≥ 74% 时匹配为同一风险，`merge` 模式更新原记录并写入历史版本，`skip` 模式跳过。

所有导入都会在 SQLite 写入审计日志，包含文件名、模式、逐行处理结果和失败原因。

## 数据存储

```text
data/
├── risklens.db                 # 风险、变更日志、报告快照、设置
└── exports/
    └── RPT-2026.../            # 每次导出的 PDF / MD / JSON / ZIP
        ├── RiskLens_RiskReport_2026-11-27.pdf
        ├── RiskLens_RiskReport_2026-11-27.md
        ├── RiskLens_RiskReport_2026-11-27.json
        └── RiskLens_RiskReport_2026-11-27.zip
```

- 数据库使用 SQLite + WAL，适合单人/小团队本地使用。
- 审计日志表保存 `before` / `after` 完整快照，建议连同 `data/` 一起备份。
- `backend/repository.py` 将 SQL 与 API 隔离；要替换为 PostgreSQL 或其他数据源，只需替换这一层并保持函数契约。
- 导出文件通过报告记录中的相对路径定位，下载接口做了路径逃逸校验。
- 应用默认绑定 `127.0.0.1` 且没有登录/权限系统，适合个人或受信任小团队本机使用；请不要直接暴露到公网。

### 重置演示数据

> 会删除当前数据库中的所有风险、日志与报告记录。导出的静态文件会保留，可手动删除 `data/exports/`。

```bash
# 建议先停止服务
source .venv/bin/activate
python -m backend.seed --force
```

## 项目结构

```text
.
├── backend/
│   ├── main.py              # FastAPI 路由、静态资源、错误处理
│   ├── database.py          # SQLite schema 与连接
│   ├── repository.py        # 数据访问、审计日志、报告快照
│   ├── ai.py                # Claude Messages API + 本地规则回退
│   ├── importer.py          # CSV/XLSX 解析、校验、相似匹配
│   ├── reporting.py         # 报告数据模型、Markdown/JSON
│   ├── pdf_export.py        # 中英双语横向 A4 PDF
│   ├── export_service.py    # 文件归档、ZIP、下载路径
│   ├── seed.py              # 演示数据与历史基线
│   └── schemas.py           # Pydantic 请求模型
├── frontend/
│   ├── src/                 # React + TypeScript 源码
│   └── dist/                # 已构建静态资源（可直接运行）
├── tests/                   # 11 个后端/API/AI 测试
├── samples/                 # CSV / Excel 导入样例
├── demo_exports/            # 可验收的完整导出合集
├── docs/screenshots/        # README 截图
├── start.sh
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

## 报告逻辑

- **风险评分** = 影响程度 × 可能性（1–5 × 1–5）。
- **优先级**：P1 ≥ 16；P2 10–15；P3 5–9；P4 ≤ 4。
- **高影响**：影响程度 ≥ 4 且状态不是「已关闭」。
- **变化检测**：每次导出保存 `report_items` 风险快照（版本号、状态、评分、优先级）；下一份报告与最近一次快照比较：
  - 没有历史快照记录 → 新增；
  - 版本号或状态/评分变化 → 更新；
  - 上期未关闭、本期已关闭 → 已关闭。
- **报告范围**：默认包含已关闭风险以保留上下文；可关闭「包含已关闭风险」，此时汇总统计仅基于开放/处理中风险，但关闭变化仍会出现在「本期关闭」中。
- **高影响突出**：风险列表行、报告预览表格、PDF 表格均有红色/暖色标记和独立的高影响说明。

## API 摘要

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查 |
| GET | `/api/system/status` | AI、存储、统计和上次报告状态 |
| GET/PUT | `/api/settings` | 项目/报告抬头设置 |
| GET/POST | `/api/risks` | 风险列表、新建 |
| GET/PATCH | `/api/risks/{id}` | 风险详情、更新 |
| PATCH | `/api/risks/{id}/status` | 状态流转 |
| GET | `/api/risks/{id}/history` | 单条风险的完整变更历史 |
| GET | `/api/risks/similar` | 标题相似度匹配 |
| POST | `/api/risks/import` | CSV/XLSX 上传导入 |
| GET | `/api/import/template` | 下载 Excel 导入模板 |
| POST | `/api/ai/analyze` | Claude/本地规则分析草稿 |
| GET | `/api/reports/preview` | 实时报告数据 + Markdown |
| POST | `/api/reports/export?format=all \| pdf \| md \| json` | 生成并下载报告 |
| GET | `/api/reports/history` | 归档报告列表 |
| GET | `/api/reports/{id}/download?format=pdf \| md \| json \| zip` | 重新下载历史文件 |
| GET | `/api/activity` | 全局变更日志（支持分页） |

完整 OpenAPI 文档：<http://127.0.0.1:8000/docs>。

## 测试与验收

```bash
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

当前测试覆盖：风险 CRUD、评分/优先级、历史审计、相似匹配、CSV/Excel 导入、模板自校验、ZIP/PDF/Markdown/JSON 导出、报告变化检测、已关闭过滤、Claude tool-call 解析和网络失败回退。

**验收对照**

| 验收标准 | 实现 |
| --- | --- |
| 浏览器访问、加载 < 3 秒 | React SPA 由 FastAPI 同源托管；本机实测 DOMContentLoaded ≈ 0.12 秒，gzip JS ≈ 95 KB、CSS ≈ 18 KB，无外部字体/脚本请求 |
| Python 后端、代码清晰 | FastAPI + SQLite，分层为 API / repository / services；依赖见 `requirements.txt` |
| README 启动、Key、FAQ | 本文档 |
| 演示数据与完整导出 | 内置 9 条演示风险 + `demo_exports/` 中的 PDF、Markdown、JSON、ZIP |
| 报告汇总与中英对照 | 执行摘要、变化清单、高影响关注、双语风险表 |
| 批量导入 | CSV / XLSX，模板下载，逐行校验与重复识别 |
| 跟踪机制 | 稳定风险编号、版本号、审计日志、报告快照对比、状态流转 |
| Claude 集成 | Messages API forced tool call；建议需用户确认；失败回退本地规则 |
| 一键导出三种格式 | ZIP + 单格式下载 + Markdown 复制 |
| 变更日志持久化 | SQLite `audit_logs`（含 before/after 快照） |

页面加载性能可在 Chrome DevTools 的 Performance 面板复核；本地无外网字体、CDN 或第三方分析脚本。

## 常见问题（FAQ）

**Q：启动后 AI 仍然显示 LOCAL，怎么排查？**
A：确认 `.env` 与启动目录一致，`ANTHROPIC_API_KEY` 没有多余引号，并**重启** uvicorn。设置页会显示当前读到的模型；也可以在 `/api/system/status` 查看 `ai.configured`。

**Q：Claude 返回 404 / model not found？**
A：模型别名可能变化。把 `CLAUDE_MODEL` 改成账号当前可用的模型（如具体的日期版本号）。API Key 和模型需属于同一平台/网关。

**Q：没有网络或没有 API Key 能用吗？**
A：可以。风险录入、导入、状态跟踪、报告与导出都完全本地可用；AI 分析会回退到本地规则，英文内容需手动补齐。演示数据本身带双语。

**Q：端口 8000 被占用？**
A：`PORT=8010 bash start.sh`，或手动 `uvicorn ... --port 8010`。

**Q：从 Windows 拷过来的 `.venv` 能用吗？**
A：不能。虚拟环境与操作系统/CPU 绑定；`start.sh` 会检测到不兼容的 `.venv` 并自动重建。建议传输项目时不要包含 `.venv`、`frontend/node_modules` 与 `data/`。

**Q：导入 Excel 报错？**
A：请将旧版 `.xls` 另存为 `.xlsx`；检查必须包含「风险标题」列，评分在 1–5，状态使用允许值。下载模板自带的双语表头会被自动识别。

**Q：为什么导出的 PDF 是横向的？**
A：风险表包含中英双语和处理建议，横向 A4 更适合周报附录与投屏阅读；浏览器打印样式也已适配。

**Q：数据会发到云端吗？**
A：除 Claude API 分析外，所有数据保存在本机。点击 AI 分析会发送当前表单中的风险文本；未配置 Key 时不发生外部请求。导出为完全本地生成。

**Q：怎样备份/迁移？**
A：停止服务后复制整个 `data/` 目录即可；`risklens.db` 包含全部风险和日志。演示静态导出位于 `demo_exports/`，不会被应用修改。

**Q：`start.sh` 每次都会安装依赖吗？**
A：会执行 `pip install -r requirements.txt`，依赖已满足时通常几秒内完成；这保证换机器时不会缺包。正常启动无需 Node。

## 可以继续扩展的方向

- 将 repository 层替换为 PostgreSQL，增加多人账号与项目级权限；
- 引入审批流，让「已关闭」必须经过负责人确认；
- 增加风险矩阵视图、趋势图和按负责人筛选的周报；
- 通过企业微信/Slack 推送高影响风险变化；
- 生成 PPT 模板版报告（当前 PDF/Markdown 可直接粘贴或作为附件）。

当前刻意不包含甘特图、第三方项目管理系统对接或复杂任务编排，保持安装和运行成本尽可能低。

---

**RiskLens v1.0** · Local-first · Claude-assisted · 中英双语项目风险报告