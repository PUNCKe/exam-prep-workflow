# 素材入库与转写

## 依赖

- Python 3.10+
- ffmpeg 与 ffprobe
- faster-whisper
- python-pptx
- PyMuPDF
- requests

可选：

- NVIDIA GPU 与 CUDA，用于 faster-whisper 加速
- MinerU，用于复杂 PDF 教材解析
- pandoc，用于 Markdown 转 DOCX

装完后跑 `python scripts/doctor.py` 检查环境。`pip install -r requirements.txt` 可安装 Python 依赖。

## 1. 新建课程库

```bash
python ~/.claude/skills/exam-prep-workflow/scripts/new_course.py "./社会学概论" \
  --course-name "社会学概论" \
  --exam-date 2026-12-20 \
  --exam-time "09:00-11:00" \
  --exam-place "主楼 B201" \
  --question-types "填空,名词解释,简答,论述"
```

会生成课程目录、`course_config.json`、`course_manifest.csv`、`course_index.md`、`glossary.tsv`、`CLAUDE.md`，并把脚本和模板复制到课程目录。

## 2. 视频入库

如果视频已经是本地文件：

```bash
python scripts/ingest.py --lecture 1 --date 2026-09-15 --topic "课程导论" --file "./第01讲.mp4"
```

如果只有 LMS 预签名直链：

```bash
python scripts/ingest.py --lecture 1 --date 2026-09-15 --topic "课程导论" --url "https://..."
```

常用参数：

- `--force`：强制重新下载、提取和转写
- `--audio-only`：只保留 m4a，转写后删除临时视频
- `--keep-video`：配合 `--audio-only`，保留视频

### 下载注意

- 预签名链接通常几天内过期，拿到后尽快下载。
- 学校服务器往往不耐并发。实测单文件 16 线程比多文件并发更稳。
- 如果服务器把音视频细粒度交错，只取音频仍需大量 Range 请求，`--audio-only` 只省磁盘，不省流量。不要向用户承诺省流量。
- 下载中断先重试，不要立刻换链接；链接过期再让用户重新抓。

## 3. 转写

`ingest.py` 会自动调用 `transcribe.py`。也可以单独跑：

```bash
python scripts/transcribe.py "01_视频/第01讲_2026-09-15_课程导论.mp4"
```

输出格式：

```
[00:00:00.000 --> 00:00:03.120] 文本
```

环境变量：

- `FW_MODEL`：默认 `large-v3`
- `FW_DEVICE`：默认 `cuda`，失败自动回退 `cpu`
- `FW_COMPUTE`：默认 `float16`

### 中文课堂转写注意

- 人名、理论名、专业术语容易错，先建立 `glossary.tsv`。
- 模型可能在段首产生幻觉句，例如“请不吝点赞订阅转发”，读的时候跳过。
- 同一节课分成多个文件时，每个文件都从 00:00:00 开始，合并排序会打乱内容。后续引用要标清是哪个文件。
- 转写质量不够时，先用 `_clean.txt` 和 `_readable.md` 通读，再决定是否重跑。

## 4. 纠错

`glossary.tsv` 格式：

```
错误写法	正确写法
撒皮尔沃夫	萨丕尔-沃尔夫
九神行	酒神型
日神行	日神型
```

跑纠错：

```bash
python scripts/clean.py "03_转写/第01讲_2026-09-15_课程导论.txt"
```

输出：

- `*_clean.txt`：保留时间戳的纠错稿
- `*_readable.md`：按段落合并的可读稿

每次发现新错名，先补 `glossary.tsv`，再重跑该文件。

## 5. PPT 与 PDF 提取

```bash
python scripts/extract_ppt.py "05_课件"
```

输出 `05_课件/*.md`，每页一个 `## 第N页`，表格用 `|` 分隔，备注加 `> 备注`。

教材 PDF 也可以先用这个脚本提取；复杂版式用 MinerU。

## 6. 索引与清单

`course_manifest.csv` 字段：

```
lecture,date,topic,video,audio,transcript,notes,status,updated
```

状态建议：

- 已下载
- 已转写
- 已提炼

每次入库后：

```bash
python scripts/make_index.py
```

生成 `course_index.md`，列出各讲视频、音频、转写、考点文档和状态。

## 7. 西交 LMS 模式（XJTU）

课程回放在 `https://lms.xjtu.edu.cn` 时，用下面这套脚本，全程本地运行，登录态只保存在本机。

### 安装

```bash
pip install playwright
playwright install chromium   # 没有 Edge 的机器才需要
```

Windows 自带 Edge，脚本默认用 `channel="msedge"`，找不到 Edge 时自动改用 Playwright 的 Chromium。

### 步骤

```bash
# 1. 登录：弹出浏览器，手动完成统一身份认证，登录态存 _lms/edge_profile
python scripts/lms_login.py

# 2. 找课程 ID：列出“我的课程”和对应 ID（也可以直接看课程页地址 /course/<ID>/）
python scripts/lms_probe_courses.py

# 3. 枚举回放、解析预签名直链，写 _lms/download_urls.json
python scripts/lms_prepare_course.py --course-id <ID>

# 4. 批量下载到 01_视频/_原始录屏/
python scripts/lms_download.py
#   常用参数：--limit 5 只下最新 5 段，--retry-bad 清除失败标记重试

# 5. 另开终端，常驻监听 .done 标记，自动提音频、转写、纠错
python scripts/batch_watch.py

# 6. 下载进度面板（可选）
python scripts/dashboard.py --status-dir _lms --course "课程名" --open

# 7. 转写进度面板（可选）：一个终端常驻写状态，另一个打开面板
python scripts/transcribe_status_loop.py
python scripts/transcribe_dashboard.py --open

# 8. 教师课件（material 活动里的 PPT/PDF）
python scripts/lms_courseware.py --course-id <ID>

# 9. 一键全自动：解析直链、两个面板、边下边转写、纠错、刷新索引
python scripts/auto_pipeline.py --course-id <ID> --open
python scripts/auto_pipeline.py --course-id <ID> --loop-min 30   # 常驻监听新课
```

`auto_pipeline.py` 的流程：`lms_prepare_course.py` → 生成并打开下载面板与转写面板 → 后台 `transcribe_status_loop.py` 刷新状态 → 后台 `batch_watch.py` 边下边转写，前台 `lms_download.py` → 下载结束后等 `batch_watch` 处理完剩余 `.done`，清理后台进程 → 刷新状态并 `make_index.py`。`--skip-prepare` 用已有 `download_urls.json` 复跑，`--no-transcribe` 只下载，`--retry-bad` 重试失败文件。课程 ID 也可以写进 `course_config.json` 的 `lms_course_id`，之后不用每次传 `--course-id`。

### 行为说明

- 下载参数固定为 4 MB 分块、4 线程。实测服务器会在单个响应约 6 MB 处掐断，8 MB 分块反而更慢，8 路以上并行没有提升。
- 输出文件名是 `YYYY-MM-DD_HHMM_录屏.mp4`（按北京时间）。下载完成写同名 `.done`，ffprobe 时长不足 120 秒写 `.bad` 并不再自动重试。
- `batch_watch.py` 用 `_batch/name_map.json` 把原始名映射为正式输出名，例如 `{"2026-09-15_1640_录屏": "第01讲_2026-09-15_课程导论_上"}`；没映射的先用 `待识别_日期_时间`。
- 同一活动有两路视频：`encoder` 是电脑录屏（首选，约 212 MB/小时），`instructor` 是教师摄像头（备用，约 1.0 GB/小时）。需要备用路线时在 `lms_prepare_course.py` 加 `--camera instructor`。
- 预签名直链有有效期，解析后尽快下载；中断后重跑 `lms_download.py` 会按分块状态续传。
- 只想手动跑某一段转写：写 `_batch/queue.json`，每项包含 `stem`、`video`、`lecture`、`date`、`topic`，然后 `python scripts/batch_process.py _batch/queue.json`。

## 8. 常见问题

**视频下载很慢或卡死**

单文件顺序下载，16 线程；不要同时开多个文件。

**转写出现大量重复句**

模型在静音段幻觉。开 VAD，`condition_on_previous_text=False`，必要时剪掉片头片尾。

**同一日期有两个转写文件**

文件名加“上/下”或“三/四”标签，引用时写清楚。做语义审计时按单个文件检查，不要合并排序。

**PPT 是旧版 .ppt**

先用 PowerPoint 另存为 `.pptx`，脚本不直接解析 `.ppt`。

**教材页码对不上**

提取时保留 PDF 页码；写考点时注明“PDF 第 N 页”或“教材第 N 页”，不要混用。
