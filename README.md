# exam-prep-workflow

[![CI](https://github.com/PUNCKe/exam-prep-workflow/actions/workflows/ci.yml/badge.svg)](https://github.com/PUNCKe/exam-prep-workflow/actions/workflows/ci.yml)

[English](README.en.md) | 中文

一个面向大学课程期末考试的 [Claude Code](https://docs.anthropic.com/en/docs/claude-code) 技能（Skill）：把课程录屏、转写稿、PPT、教材和老师复习重点，整理成可背诵、可审计、可交付的备考资料库。

普通的“让 AI 总结一下”做不到两件事：一是分清老师原话和模型推测，二是每条考点都能回到录屏的具体时间戳。这个技能用固定流程和一组确定性脚本把这两件事做扎实。

## 它产出什么

- **逐讲考点提炼**：每讲一份，按必考、重点、可能考、不考四级标注，附老师原话和起止时间戳
- **跨讲老师考试口径总表**：背诵主线，含跨讲易混对比、必背清单、不考清单
- **引用审计报告**：`check_citations.py` 检查每条日期引用是否真实存在，目标是 BAD 0；再做语义抽查
- **模拟卷与预测卷**：先列考点覆盖矩阵再出卷，附评分点和预测依据，自拟材料明确标注
- **思维导图**：XMind、离线 HTML、Markdown 三种格式，支持搜索、折叠、按优先级筛选、打印
- **交付包**：DOCX、使用说明（含最后几天复习顺序与可信度边界）、带日期戳的 ZIP

## 工作流

| 阶段 | 做什么 | 关键脚本或产物 |
|---|---|---|
| 0 | 建库，固定考试信息 | `new_course.py` 生成 `course_config.json`、`CLAUDE.md` 等 |
| 1 | 素材入库：下载、提取音轨、转写、术语纠错、PPT/教材提取 | `ingest.py`、`transcribe.py`、`clean.py`、`extract_ppt.py` |
| 2 | 老师口径提取：四级强度账本，原话加时间戳 | `references/02_exam_authority.md` |
| 3 | 逐讲考点文档 | `templates/考点提炼模板.md` |
| 4 | 跨讲总表 | `templates/总表模板.md` |
| 5 | 引用审计：存在性检查加语义抽查 | `check_citations.py`、`references/03_citation_audit.md` |
| 6 | 覆盖矩阵与模拟卷 | `templates/模拟卷模板.md`、`references/04_mock_exams.md` |
| 7 | 思维导图三件套 | `make_mindmap.py` 读 `mindmap.json` |
| 8 | 交付与交接：DOCX、使用说明、ZIP、索引 | `package_course.py`、`make_index.py` |

完整流程写在 [SKILL.md](SKILL.md) 里，Claude Code 会自动读取。

## 安装

### 1. 作为 Claude Code 技能安装（推荐）

```bash
git clone https://github.com/PUNCKe/exam-prep-workflow.git ~/.claude/skills/exam-prep-workflow
```

Windows PowerShell：

```powershell
git clone https://github.com/PUNCKe/exam-prep-workflow.git "$env:USERPROFILE\.claude\skills\exam-prep-workflow"
```

重启 Claude Code 后，在任意目录说“帮我备考这门课”或直接输入 `/exam-prep-workflow` 即可触发。

### 2. 安装依赖

核心流程（建库、索引、引用审计、思维导图、打包）只用 Python 标准库，Python 3.10 以上即可运行。

素材入库需要的第三方模块（`requests`、`playwright`、`faster-whisper`、`numpy`、`python-pptx`、`PyMuPDF`）**不用手动装**：第一次运行相关脚本时会检测缺失并自动 `pip install`，装完继续执行；转写模型（默认 large-v3，约 3 GB）也会在首次转写时自动下载缓存。想提前一次装齐可以运行：

```bash
python scripts/setup_deps.py        # 等价于 pip install -r requirements.txt
```

不想自动安装时设环境变量 `EXAM_PREP_NO_AUTO_INSTALL=1`。

系统级工具仍需自己装一次：

- ffmpeg、ffprobe：`winget install Gyan.FFmpeg`（Windows） / `brew install ffmpeg`（macOS） / `sudo apt install ffmpeg`（Linux）
- pandoc（可选，转 DOCX）：`winget install JohnMacFarlane.Pandoc` / `brew install pandoc` / `sudo apt install pandoc`
- 浏览器（西交 LMS 脚本用）：Playwright 模块会自动装；Windows 直接用系统 Edge，没有 Edge 的机器会自动下载 Playwright Chromium

装完自检：

```bash
python ~/.claude/skills/exam-prep-workflow/scripts/doctor.py
```

没有 NVIDIA GPU 也能跑：`transcribe.py` 默认尝试 CUDA，失败会自动回退到 CPU（`FW_DEVICE=cpu` 可强制）。

## 快速开始

新建一门课的备考库：

```bash
python ~/.claude/skills/exam-prep-workflow/scripts/new_course.py "./社会学概论" \
  --course-name "社会学概论" \
  --exam-date 2026-12-20 \
  --exam-time "09:00-11:00" \
  --exam-place "主楼 B201" \
  --question-types "填空,名词解释,简答,论述"
```

脚本会建好目录、复制脚本和模板，生成 `course_config.json`、`course_manifest.csv`、`course_index.md`、`glossary.tsv`、`CLAUDE.md`。之后进入课程目录，把视频、PPT、教材、往年题放进对应文件夹，然后让 Claude Code 按 SKILL.md 的阶段推进。

不用 Claude Code 也可以手动跑脚本，用法见 [scripts/README.md](scripts/README.md)。

## 跑通示例

仓库带一个完全虚构的迷你课程 `examples/demo_course/`，不依赖任何真实课程资料，用来验证环境：

```bash
# 1. 引用存在性检查，应输出 GRAND BAD 0
python scripts/check_citations.py examples/demo_course

# 2. 生成课程索引
python scripts/make_index.py examples/demo_course

# 3. 生成 XMind / HTML / MD 三种思维导图
python scripts/make_mindmap.py examples/demo_course/04_考点/mindmap.json \
  --outdir examples/demo_course/04_考点 --name "示例课程_考点思维导图"

# 4. 打包交付物
python scripts/package_course.py examples/demo_course \
  --out examples/demo_course/_输出文件/示例课程_最终版.zip
```

也可以新建并跑通一门空课程：

```bash
python scripts/new_course.py ./tmp_course --course-name "测试课程" --exam-date 2027-01-10
python ./tmp_course/scripts/make_index.py ./tmp_course
```

## 西交 LMS（XJTU）下载与转写

适用于课程回放在 `lms.xjtu.edu.cn` 的情况，全程本地运行，登录态只存在本机 `_lms/edge_profile`。以下命令都在课程根目录执行：

```bash
# 1. 登录：弹出浏览器，手动完成统一身份认证
python scripts/lms_login.py

# 2. 找到 LMS 课程 ID（也可以直接看课程页地址 /course/<ID>/）
python scripts/lms_probe_courses.py

# 3. 枚举回放、解析预签名直链，写 _lms/download_urls.json
python scripts/lms_prepare_course.py --course-id <课程ID>

# 4. 下载到 01_视频/_原始录屏/，4 MB 分块、4 线程、断点续传
python scripts/lms_download.py

# 5. 另开一个终端，监听 .done 标记，自动提音频、转写、纠错
python scripts/batch_watch.py

# 6. 可选：下载进度面板
python scripts/dashboard.py --status-dir _lms --course "课程名" --open

# 7. 可选：转写进度面板（一个终端常驻写状态，另一个打开面板）
python scripts/transcribe_status_loop.py
python scripts/transcribe_dashboard.py --open

# 8. 可选：下载 LMS 上的教师课件（material 活动的 PPT/PDF）
python scripts/lms_courseware.py --course-id <课程ID>

# 9. 全自动：解析直链、两个面板、边下边转写、纠错、刷新索引
python scripts/auto_pipeline.py --course-id <课程ID> --open
python scripts/auto_pipeline.py --course-id <课程ID> --loop-min 30   # 常驻监听新课
```

`auto_pipeline.py` 一条命令跑完：解析直链 → 打开下载与转写面板 → 后台边下载边转写 → 纠错 → 刷新状态和课程索引。`--skip-prepare` 用已有直链复跑，`--no-transcribe` 只下载，`--retry-bad` 重试失败文件。课程 ID 可以写进 `course_config.json` 的 `lms_course_id`（`new_course.py --lms-course-id <ID>`），之后不用每次传。

要点：

- 下载文件名是 `YYYY-MM-DD_HHMM_录屏.mp4`（北京时间），完成写 `.done`，ffprobe 时长不足 120 秒写 `.bad` 且默认不重试（`--retry-bad` 可重试）
- `encoder` 是电脑录屏（首选），`instructor` 是教师摄像头（约 4.8 倍大，备用，`lms_prepare_course.py --camera instructor`）
- 在 `_batch/name_map.json` 里把原始名映射到 `第NN讲_日期_主题_上/下`，转写输出就会用正式文件名
- 服务器约在单个响应 6 MB 处掐断，所以分块保持 4 MB、线程保持 4 路，不要改成 8 MB 或更多线程
- 预签名直链会过期，解析后尽快下载；中断后重跑 `lms_download.py` 会续传

## 目录结构

```
exam-prep-workflow/
├─ SKILL.md              技能主文件：流程、原则、质量闸门
├─ README.md / README.en.md
├─ requirements.txt
├─ references/           五份分阶段详细流程
├─ templates/            考点、总表、模拟卷、使用说明、CLAUDE、导图 JSON 模板
├─ scripts/              22 个脚本，全部跨平台
└─ examples/
   ├─ anthropology_case.md   一门八讲课程的真实量级复盘（已匿名）
   └─ demo_course/           可运行的虚构迷你课程
```

建好一门课后，课程目录长这样：

```
课程名/
├─ 01_视频/  02_音频/  03_转写/  04_考点/  05_课件/  06_教材/  07_试卷/
├─ scripts/  templates/         从技能目录复制
├─ course_config.json  course_manifest.csv  course_index.md  glossary.tsv
├─ CLAUDE.md
└─ _交接_新对话起点.md
```

## 设计原则

1. **老师原话第一**。老师说的“必考”“重点”“可能考”“不考”优先于 PPT、教材和任何推测，且必须附原话和时间戳。
2. **区分强度，不自行拔高**。没有原话依据的写“非原话”或“待核对”。
3. **每个知识点带时间戳**，且指向原句所在区间，不是话题起点。
4. **引用可审计**。脚本保证引用时间戳存在，语义抽查保证引文和原文对得上。
5. **先覆盖矩阵，再出卷**。每个必考、重点至少进一套卷子，空白项显式标注。
6. **交付写清边界**。哪些经过审计、哪些待核对、哪些是自拟材料，都要在使用说明里写明。

## 跨平台说明

- Windows、macOS、Linux 均可运行，脚本只用 `pathlib` 处理路径
- 中文文件名、带空格的路径均已测试
- 转写默认 `large-v3`，可用环境变量 `FW_MODEL`、`FW_DEVICE`、`FW_COMPUTE` 调整；默认下载源使用 `hf-mirror.com`，海外网络可自行设置 `HF_ENDPOINT`
- 所有命令在 Git Bash、PowerShell、zsh、bash 下等价，Windows 上把 `~` 换成 `$env:USERPROFILE`

## 仓库边界与合规

- 本仓库**不包含**任何真实课程视频、转写稿、PPT、教材、老师原话或真题。这些内容涉及版权和个人隐私，只保留在本地，`.gitignore` 已默认忽略。
- 模拟卷与预测卷是自拟练习材料，不是真题；生成物会明确标注“自拟”。
- 请遵守所在学校的学术规范，本工具用于整理复习资料，不用于考试作弊。
- 病例式复盘见 [examples/anthropology_case.md](examples/anthropology_case.md)，已做匿名化处理。

## 参与贡献

欢迎一起维护：新学校 LMS 适配、macOS/Linux 实测、自动化测试、文档翻译和模板改进都需要人手。

- 贡献方式、开发自查和代码约定见 [CONTRIBUTING.md](CONTRIBUTING.md)
- 用 [Issues](https://github.com/PUNCKe/exam-prep-workflow/issues) 报 Bug 或提功能，用 [Discussions](https://github.com/PUNCKe/exam-prep-workflow/discussions) 提问和交流
- 参与即表示同意 [行为准则](CODE_OF_CONDUCT.md)

## 许可

[MIT](LICENSE)
