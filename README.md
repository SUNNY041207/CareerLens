# 职镜 CareerLens

职镜是运行在 Windows 本机的招聘数据分析与求职平台。可以按城市、岗位和技能检索招聘信息，比较城市与薪资分布，根据简历生成岗位推荐，并记录投递进度。

**首次部署运行 `setup.cmd`，安装成功后运行 `start.cmd`。** 前端由后端统一提供，无需单独启动前端服务器，也无需安装 DuckDB 或 SQLite 服务。检索、统计、技能聚类和简历推荐均不依赖大模型。

## 1. 准备环境

准备一台可联网的 Windows 电脑，使用有写入权限的目录存放项目。首次安装需要下载依赖和约 220 MiB 的压缩数据，解压与构建数据库还需额外空间，建议预留数 GB。

| 工具 | 建议版本 | 用途 |
| --- | --- | --- |
| [Python](https://www.python.org/downloads/windows/) | 3.13，64 位，包含 tkinter 和 pip | 后端、数据处理和桌面启动器 |
| [Node.js](https://nodejs.org/en/download) | 24，包含 npm | 安装前端依赖、构建网页 |

如果拿到的是源码压缩包，请先完整解压。打开包含 `setup.cmd`、`start.cmd` 和 `web` 的目录，在资源管理器地址栏输入 `powershell` 并回车。以下命令均在该目录执行。

```powershell
python --version
python -c "import tkinter, venv; print('Python OK')"
node --version
npm.cmd --version
```

如果找不到命令，请检查 Python 和 Node.js 是否已加入 PATH，安装完成后重新打开 PowerShell。

## 2. 首次部署

```powershell
.\setup.cmd
```

安装脚本依次创建 `.venv`、安装 Python 依赖、下载并校验数据、生成分析数据库、安装前端依赖、构建网页并运行自动化测试。处理招聘正文时可能较久，请保留窗口，等待脚本结束。

看到 `Ready. Run start.cmd to open CareerLens.` 即表示安装完成。首次安装若缺少可选的增量快照，相关测试会显示 `skipped`，不影响基础版本运行。

如果安装在数据下载或校验阶段中断，请按下方[手动准备数据](#manual-data)处理。其他错误见[常见问题](#troubleshooting)。

## 3. 启动、验证与停止

双击 `start.cmd` 或执行以下命令。以后每次使用只需这一步。

```powershell
.\start.cmd
```

启动器会打开控制窗口和默认浏览器。如果网页没有自动打开，请在服务启动后访问 [http://127.0.0.1:8765/](http://127.0.0.1:8765/)。默认仅允许本机访问。

首次运行可以按以下步骤检查部署结果。

1. **检查数据。** 打开首页。基础快照 V0（2026-12-21）应显示 301,546 个可检索岗位。也可以在浏览器打开 [健康检查接口](http://127.0.0.1:8765/api/health)，核对 `searchable` 为 `301546`、`salary_samples` 为 `109986`。
2. **检查查询。** 进入“市场洞察 → 岗位分布”，选择深圳、实习、Python。V0 应有 555 个岗位，其中 295 个同时提及 C++。更新数据后数字可能变化。
3. **检查个人功能。** 在“求职中心”注册本机账号，输入一段模拟简历并生成推荐报告。首个注册账号具有数据管理权限。浏览岗位和市场分析无需注册。

关闭最后一个职镜网页后，服务约 30 秒后自动停止。也可在控制窗口点击“停止服务并退出”。关闭服务会保留已保存的个人数据。

<a id="manual-data"></a>

## 4. 手动准备数据

源码不含招聘原始文件和预建数据库。默认由 [下载脚本](scripts/fetch_data.py) 获取固定版本并校验 SHA-256。若网络受限或数据源要求登录，可在有访问权限的环境下载以下三个文件，复制到项目的 `data\raw\research\` 目录。目录不存在时请先创建。

| 文件来源 | 保存时使用的文件名 |
| --- | --- |
| [Job Radar 岗位快照](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/download/data-latest/3e917a77090ac484b9d0-jobs.db.gz) | `3e917a77090ac484b9d0-jobs.db.gz` |
| [Job Radar 招聘正文](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/download/data-latest/bc590ba52a37c10ebd49-jd_text.rows.jsonl.xz) | `bc590ba52a37c10ebd49-jd_text.rows.jsonl.xz` |
| [Kaggle 历史薪资样本](https://www.kaggle.com/datasets/jeanshendev/boss-zhipin-sample-data) | 将下载的完整 ZIP 包命名为 `boss.zip` |

保留压缩格式，**不要解压这三个数据文件**。放好后重新运行 `.\setup.cmd`。若上游已撤下固定快照，需要取得校验值一致的原始文件。把其他版本改成同名文件无法通过校验。

## 5. 可选功能与数据保存

### 本地大模型

只有岗位智能解读和推荐报告追问需要模型。如需使用，请安装并启动 [Ollama](https://ollama.com/download/windows)，在 PowerShell 中下载默认模型。

```powershell
ollama pull qwen3.5:4b-q4_K_M
ollama list
```

确认列表中出现该模型后刷新职镜网页。应用通过 `http://127.0.0.1:11434` 连接 Ollama。关闭职镜不会停止独立运行的 Ollama 服务。

### 数据目录

| 路径 | 内容 |
| --- | --- |
| `data\processed\career.duckdb` | 由安装脚本生成的基础分析库 |
| `data\processed\feeds\` | 后续下载并构建的招聘快照 |
| `%LOCALAPPDATA%\CareerLens\personal.sqlite3` | 本机账号、简历、推荐历史和投递记录 |
| `%LOCALAPPDATA%\CareerLens\updates.duckdb` | 手动导入记录及数据版本信息 |

管理员可在“求职中心 → 数据更新”中预览、发布或切换数据版本。备份前先退出服务。若要保留个人记录和已发布版本，请同时备份 `%LOCALAPPDATA%\CareerLens\` 与项目中的 `data\processed\`。简历和备注以明文存储，请勿将个人数据库打包分享。

<a id="troubleshooting"></a>

## 6. 常见问题

| 现象 | 处理方法 |
| --- | --- |
| 启动时缺少 `.venv\Scripts\python.exe` | 确认 `python --version` 正常，在项目根目录运行 `.\setup.cmd`。 |
| 出现 `Unexpected snapshot` 或 `Unexpected download` | 检查报错指向的数据文件。将校验失败的文件移出输入目录，再按第 4 节准备同版文件。 |
| 找不到 `data/processed/career.duckdb` | 停止正在运行的实例，检查数据校验是否成功，重新运行安装脚本。 |
| 前端安装失败或缺少 `web/dist/index.html` | 检查 npm 网络连接，依次执行 `npm.cmd --prefix web ci` 和 `npm.cmd --prefix web run build`。若首次安装曾中断，请再运行 `.\setup.cmd` 完成测试。 |
| 无法访问网页 | 确认控制窗口仍在运行。若提示端口冲突，执行 `Get-NetTCPConnection -LocalPort 8765 -State Listen` 查看占用情况。 |
| 无法选择本地模型 | 确认 Ollama 已启动，且 `ollama list` 列出了默认模型。 |

## 7. 维护与测试

修改代码后，可在项目根目录分别运行后端测试和前端构建。仅修改网页时，完成前端构建后重新打开页面即可。

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
npm.cmd --prefix web run build
```

后端入口为 [api.py](api.py)，桌面启动逻辑见 [launcher.py](launcher.py)，数据构建逻辑见 [scripts/build_data.py](scripts/build_data.py)。前端源码位于 [web](web/)，数据库表和视图定义位于 [sql](sql/)。
