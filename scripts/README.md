# 脚本说明

建库后，`new_course.py` 会把本目录的脚本复制到课程根目录的 `scripts/`。之后在课程根目录运行。

| 脚本 | 用途 | 用法 |
|---|---|---|
| `doctor.py` | 检查运行环境与依赖 | `python scripts/doctor.py` |
| `setup_deps.py` | 一次性安装全部 Python 依赖（不跑也行，脚本会按需自动装） | `python scripts/setup_deps.py` |
| `check_repo_hygiene.py` | 检查仓库是否混入本地盘符路径（贡献者自查 / CI） | `python scripts/check_repo_hygiene.py` |
| `new_course.py` | 新建课程库，复制模板和脚本 | `python ~/.claude/skills/exam-prep-workflow/scripts/new_course.py "./社会学概论" --course-name ... --exam-date ...` |
| `ingest.py` | 下载、转写、纠错、更新 manifest | `python scripts/ingest.py --lecture 1 --date 2026-09-15 --topic "导论" --url "..."` |
| `fetch.py` | 多线程分段下载器 | 由 `ingest.py` 调用，也可单独用 |
| `lms_login.py` | 西交 LMS 登录，保存浏览器登录态 | `python scripts/lms_login.py` |
| `lms_probe_courses.py` | 列出 LMS 课程与课程 ID | `python scripts/lms_probe_courses.py` |
| `lms_prepare_course.py` | 枚举 LMS 回放、解析预签名直链 | `python scripts/lms_prepare_course.py --course-id <ID>` |
| `lms_download.py` | 下载 LMS 录屏，4 MB 分块断点续传 | `python scripts/lms_download.py` |
| `lms_courseware.py` | 下载 LMS material 活动里的教师课件到 `05_课件/教师资料/` | `python scripts/lms_courseware.py --course-id <ID>` |
| `batch_watch.py` | 监听 `.done`，自动提音频、转写、纠错 | `python scripts/batch_watch.py` |
| `batch_process.py` | 按队列批量处理视频 | `python scripts/batch_process.py _batch/queue.json` |
| `dashboard.py` | 生成下载进度面板 | `python scripts/dashboard.py --status-dir _lms --open` |
| `transcribe_status_loop.py` | 把转写进度写成 `_batch/transcribe_status.js` | `python scripts/transcribe_status_loop.py` |
| `transcribe_dashboard.py` | 生成转写进度面板 | `python scripts/transcribe_dashboard.py --open` |
| `auto_pipeline.py` | 一键全自动：解析、下载、边下边转写、刷新面板与索引 | `python scripts/auto_pipeline.py --course-id <ID> --open` |
| `transcribe.py` | faster-whisper 转写 | `python scripts/transcribe.py "视频.mp4"` |
| `clean.py` | 按 glossary 纠错，生成 `_clean.txt` 和 `_readable.md` | `python scripts/clean.py "转写.txt"` |
| `extract_ppt.py` | 提取 PPTX/PDF 文本到 `05_课件/*.md` | `python scripts/extract_ppt.py "05_课件"` |
| `make_index.py` | 由 config 和 manifest 生成课程总表 | `python scripts/make_index.py .` |
| `check_citations.py` | 检查考点文档的日期引用是否存在 | `python scripts/check_citations.py .` |
| `make_mindmap.py` | 读 `mindmap.json`，生成 XMind、HTML、MD | `python scripts/make_mindmap.py "04_考点/mindmap.json" --outdir "04_考点" --name "课程_考点思维导图"` |
| `package_course.py` | 打包考点文档、导图、配置 | `python scripts/package_course.py . --out "课程_最终版_日期.zip"` |
| `dashboard.py` | 生成下载进度面板 | `python scripts/dashboard.py --status-dir _lms --course "课程名"` |

## 依赖

- Python 3.10+
- ffmpeg、ffprobe
- faster-whisper
- python-pptx
- PyMuPDF
- requests
- playwright，用于西交 LMS 登录与枚举（`pip install playwright`，无 Edge 时 `playwright install chromium`）
- pandoc，用于 DOCX

完整列表见仓库根目录 `requirements.txt`。第三方 Python 模块在脚本首次运行时会自动 `pip install`（`scripts/_deps.py`），也可用 `python scripts/setup_deps.py` 一次装齐；禁用自动安装设 `EXAM_PREP_NO_AUTO_INSTALL=1`。系统级依赖 ffmpeg 与 pandoc 需要单独安装：

- Windows：`winget install Gyan.FFmpeg`，`winget install JohnMacFarlane.Pandoc`
- macOS：`brew install ffmpeg pandoc`
- Debian/Ubuntu：`sudo apt install ffmpeg pandoc`

## 最小检查

建库后先跑：

```bash
python scripts/doctor.py
python scripts/make_index.py .
python scripts/check_citations.py .
```

前者确认环境齐全，`make_index.py` 确认索引能生成，`check_citations.py` 确认没有引用检查错误。
