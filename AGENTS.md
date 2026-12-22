# AGENTS.md · 给接手开发者的交接说明

本文件供 Codex 等编码助手在接手本项目时读取。项目是《大数据应用综合实习 II》课程项目「职镜 CareerLens」，当前版本 1.3，本地 git 与 GitHub 已同步。

## 先读这些

1. `README.md`：功能、运行方式、数据来源、模型配置、当前范围与已知限制。
2. `docs/数据库与验收.md`：表关系、数据管道、推荐/聚类方法、接口表、验收与 AI 开发记录。
3. `docs/数据更新与回滚.md`：`updates.duckdb` 版本机制、快照、导入、自动收件箱与回滚。
4. `docs/完整产品路线.md`：1.0–1.3 已交付内容与后续方向。
5. `实践报告-雏形.md`（本地文件，**未纳入 git**）：课程实践报告草稿，含 `【待补】` 占位，需要学生本人补完 AI 使用说明并导出 PDF。

## 环境与命令

- 工作区：`C:\Users\Liu\OneDrive\桌面\大数据应用综合实习 II`（路径含空格与中文，命令行请加引号）。
- Python：优先使用项目虚拟环境 `.venv\Scripts\python.exe`（Python 3.13，依赖已安装）。
- Node：`npm.cmd --prefix web ...`（Node 22/24，`web/node_modules` 与 `web/dist` 已存在，但均被 `.gitignore` 忽略）。
- 全量测试：`.\.venv\Scripts\python.exe -m unittest discover -v`（**33 项**，约 20 秒；其中 `test_feed_switch` 依赖本机可选的 2026-12-22 快照，缺失时按设计跳过）。
- 前端类型检查 + 构建：`npm.cmd --prefix web run build`。
- 浏览器端到端（Edge + Playwright，使用临时数据目录，不碰真实个人库）：`.\.venv\Scripts\python.exe scripts/check_ui.py`，成功输出 `Browser flow passed`。
- 自动退出测试（可选）：`.\.venv\Scripts\python.exe scripts/check_exit.py`。

## 数据与安全红线（最重要）

- **不要直接运行会写默认个人库的命令/服务**。真实个人数据在 `%LOCALAPPDATA%\CareerLens\`（`personal.sqlite3`、`updates.duckdb`、`inbox/`），属于用户隐私。
- 做实验、跑服务或调试请先设置临时 `CAREERLENS_HOME`，例如 `set CAREERLENS_HOME=%TEMP%\careerlens-test`（或 Python 中 `os.environ['CAREERLENS_HOME']=tempfile.mkdtemp()`），测试文件已这样做。
- 不要提交任何密钥、token、`.env`、`.workbuddy/`、`.codebuddy/`、`archive/`、`*.zip`、`data/raw/`、`data/processed/`、`web/node_modules/`、`web/dist/`、`.venv/`、`__pycache__/`（`.gitignore` 已覆盖，另 `.git/info/exclude` 排除了 `实践报告-雏形.md`）。
- 不要开放公网监听；应用默认只服务本机 `127.0.0.1:8765`，`TrustedHostMiddleware` 与 WebSocket Origin 校验是安全边界，不要随意放宽。
- 个人库密码用 Argon2id，但简历/备注为明文；不要引入把简历或个人信息发到云端的行为（`api.ask` 固定本地模型；`/api/read` 只有用户手动选云端才发送岗位正文）。

## 代码地图

| 文件/目录 | 作用 |
| --- | --- |
| `api.py` | FastAPI 入口：检索、概览、对比、聚类、薪资、详情、AI 解读与追问、track/ask；`updates`/`business` 路由挂载；`rows()` 用读锁；`detail_row()` 供 ask 跳过已移出岗位 |
| `updates.py` | `Catalog` 更新库、版本发布/切换、预览 token、自动收件箱配置；`RWLock` 读写锁（查询共享、版本写入独占） |
| `inbox.py` | 启用自动导入后每分钟扫描收件箱（每次最多 5 个、文件需静置 10 秒） |
| `business.py` | SQLite 个人库：账号/会话、简历、推荐报告、报告追问、投递进度与事件；`application()` 查历史记录 |
| `job_files.py` | 导入文件解析（CSV GB18030/UTF-8、XLSX 首表、JSON/JSONL）、字段归一化与校验 |
| `insights.py` | `degree_bucket()` 学历统一分桶；岗位分布聚合；首页精选 |
| `matching.py` | 两阶段检索：筛选 + TF-IDF 字符 n-gram 相似度 + 技能重合度打分；技能分布 |
| `clustering.py` | 技能共现 K-Means 聚类（K=2..8，轮廓系数，种子 42），返回 `runs` 与 `skipped` |
| `radar_versions.py` / `scripts/radar_feed.py` | 只读 Job Radar 快照校验、比对、下载与构建 |
| `lifetime.py` / `launcher.py` | 页面 WebSocket 心跳、最后页面关闭后自动退出、桌面启动器 |
| `sql/` | `schema.sql`（基础库 V0）、`updates.sql`（版本库）、`active.sql`（当前版本视图）、`business.sql`（个人库） |
| `web/` | Vue 3 + TS + ECharts 前端；`App.vue` 外壳/检索，`JobDetail.vue` 岗位详情，`Clusters.vue` 聚类，`DataCenter.vue` 数据更新，`Workspace.vue` 个人中心 |

## 数据与模型要点

- 内置只读基础库：`data/processed/career.duckdb`（V0，2026-12-21）；快照文件在 `data/processed/feeds/`。
- 运行时更新库：`%LOCALAPPDATA%\CareerLens\updates.duckdb`，通过 `sql/active.sql` 视图叠加当前快照与沿革中的手动导入。
- 关键基线数字（V0）：可检索 301,546；招聘企业 2,261；有正文 293,659；技能记录 334,504；独立 BOSS 薪资样本 109,986；聚类样本（技能≥3）41,134。
- 学历分桶与筛选必须共用 `insights.degree_bucket()`；不要退回各写一套前缀判断（历史 bug 曾导致“其他”下钻为 0）。
- 并发：`updates.RWLock` 只能进程内协调；修改读写路径时保持“查询持读锁、版本写入持独占锁”；`api.rows` 不要绕开读锁。
- 数据版本变化时，缓存以 `catalog.revision` 为键；聚类在版本变化后返回 409，前端已有提示。

## 已知待办与约束

1. 课程报告：`实践报告-雏形.md` 的第七章 AI 使用说明有 `【待补】`，需要学生本人填写真实工具、环节、占比与个人贡献，并导出 PDF 套用 `大数据应用综合实习II 报告封面.docx`（封面已填姓名/学号）。**不要编造 AI 使用占比或虚假文献。**
2. 文档口径：`README.md` 与 `docs/数据库与验收.md` 开发记录目前仅写“Codex 参与……”。若实际还使用了其他 AI 工具，应按事实统一更新，保证报告与仓库一致。
3. 旧版源码包已归档到 `archive/`（未进 git）；当前交付包 `CareerLens-1.3-source.zip`（本地，未进 git）。若改动源码/文档后需要重新打包，保持只打源码与文档，不带 `data/`、`web/node_modules/`、`web/dist/`、`.venv/`、`__pycache__/`、`*.zip`。
4. 修改后最低验证：`unittest discover` 全部通过、`npm --prefix web run build` 通过、如涉及 UI 再跑 `scripts/check_ui.py`；随后更新文档、提交并推送到 `origin main`。
5. 推荐/聚类尚未进行人工标注评估，保持“仅供探索/需人工核对”的文案；不要把它们表述为录用概率或确定职业分类。
6. 不要把真实 `career.duckdb`、个人 sqlite、gh token/配置提交到仓库。

## 当前仓库状态

- 远端：`https://github.com/SUNNY041207/CareerLens`（public，`main`）。
- 基线提交：`4ad2872`（1.3：技能聚类、P0 修复、并发加固）。
- 本机 gh CLI 凭据位于 `.workbuddy/ghconfig`（已被 git 忽略；不随仓库分发）。GitHub 登录凭据在系统 keyring。
