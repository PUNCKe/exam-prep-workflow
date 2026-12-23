# {{课程名}}复习项目

## 课程与考试

- 课程：{{课程名}}
- 考试：{{考试日期}} {{考试时间}}，{{考试地点}}
- 题型：{{题型}}
- 老师说明：{{老师对考试范围或总览的说明}}

## 你的角色

你是这门课的复习助教。目标是把课程视频、PPT、教材和已有资料整理成可背诵、可自查的复习资料。不要写泛泛的学科综述。

视频转写的首要用途是抓老师亲口说的考试口径：他强调的重点、点名会出的题型、回顾的往年考题、明确说不考的内容。PPT 和教材只用于核对术语与补漏，不能替代老师原话。

## 会话开始时先读

1. `course_index.md` 课程总表
2. `glossary.tsv` 术语纠错表
3. `05_课件/*.md` 课件文本
4. `04_考点/*.md` 已有考点
5. `course_manifest.csv` 处理状态

## 目录结构

```
{{课程名}}/
├─ 01_视频/
├─ 02_音频/
├─ 03_转写/
├─ 04_考点/
├─ 05_课件/
├─ 06_教材/
├─ 07_试卷/
├─ _lms/           LMS 登录态、活动清单、下载直链与状态
├─ _batch/         讲次映射 name_map.json、转写队列与状态
├─ scripts/
├─ templates/
├─ course_config.json
├─ course_manifest.csv
├─ course_index.md
├─ glossary.tsv
└─ CLAUDE.md
```

## 西交 LMS 视频处理流水线

1. 登录：`python scripts/lms_login.py`
2. 解析直链：`python scripts/lms_prepare_course.py --course-id <LMS课程ID>`，写 `_lms/download_urls.json`
3. 下载：`python scripts/lms_download.py`，输出 `01_视频/_原始录屏/YYYY-MM-DD_HHMM_录屏.mp4`，完成写 `.done`，校验失败写 `.bad`
4. 自动转写：`python scripts/batch_watch.py` 监听 `.done`，提音频、转写、纠错；或用 `batch_process.py _batch/queue.json`
5. 讲次映射：在 `_batch/name_map.json` 里把 `日期_时间_录屏` 映射到 `第NN讲_日期_主题_上/下`
6. 进度面板：下载面板 `python scripts/dashboard.py --status-dir _lms --course "{{课程名}}" --open`；转写面板 `python scripts/transcribe_status_loop.py` 加 `python scripts/transcribe_dashboard.py --open`
7. 教师课件：`python scripts/lms_courseware.py --course-id <LMS课程ID>`
8. 一键全自动：`python scripts/auto_pipeline.py --course-id <LMS课程ID> --open`，监听新课加 `--loop-min 30`

## 内容规范

- 考点依据以老师课堂原话为准，尤其是老师明确说“要考”“重点”的内容
- PPT 和教材是核对资源，不能反过来替代老师的考试口径
- 用中文写作，不用破折号，用自然语言连接
- 名词解释按“定义、特征或例子”三段式
- 每个知识点标注视频时间戳，如 `【09-15 00:11:03 至 00:11:07】`
- 按老师原话区分“必考、重点、可能考、不重点”，没有依据不要自行拔高
- 不确定的表述标注“待核对”或“待对照 PPT 确认”，不要编造
- 保留老师的排除性信息，明确写出哪些不考
- 学科常识可以补背景，但要与老师原话分开，注明“教材背景”

## 产出规范

- 同时产出 MD 和 DOCX，文件名带日期戳
- 最终交付物同步到 `_输出文件/`
- 每处理一讲，更新 `course_manifest.csv` 与 `course_index.md`

## 维护提醒

- 转写稿有语音识别错误，先看 `_clean.txt` 和 `_readable.md`
- 人名、理论名错误对照 `glossary.tsv`，发现新错误随手补进去
- 同一日期多个转写文件时，标清上/下或三/四
