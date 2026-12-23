---
name: exam-prep-workflow
description: "从课程视频、转写稿、PPT、教材、往年题和老师复习重点出发，搭建可背诵、可自查的备考资料库。适用于大学课程期末考试复习，产出老师口径考点、跨讲总表、引用审计、模拟卷、预测卷、思维导图和带日期的 DOCX/ZIP 交付物。Triggers: 备考, 复习资料, 考点提炼, 老师口径, 期末考试, 模拟卷, 预测卷, 思维导图, 课程视频转写, exam prep, lecture notes, mock exam, study guide."
---

# 备考工作流

## 何时使用

用户要为某门课准备期末考试，手里有课程视频、转写稿、PPT、教材、往年题、老师复习重点中的一项或几项。目标是做出能背诵、能自查、能模拟的复习资料，不是写学科综述。

典型触发语：

- “帮我备考这门课”
- “从视频和 PPT 提炼考点”
- “做跨章节老师口径总表”
- “出几套模拟卷和预测卷”
- “把复习资料做成思维导图”
- “检查考点里的时间戳和引用”

## 核心原则

1. 老师原话第一。老师课上说的“要考”“重点”“可能考”“不考”优先于 PPT、教材和任何推测。
2. 区分强度，不自行拔高。必考、重点、可能考、不重点四级标注，没有依据就写“非原话”或“待核对”。
3. PPT 和教材只用于核对术语、补定义、查漏，不能反过来替代老师口径。
4. 每个知识点带时间戳。引用的是原句所在区间，不是话题起点。
5. 中文写作，不用破折号，用自然语言连接。名词解释按“定义、特征或例子”三段式。
6. 不确定就标“待核对”或“待对照 PPT 确认”，不要编造。
7. 每一讲平等对待。不能因为某讲不重点就整讲跳过，考点要逐讲覆盖。
8. 旧版本保留。最终交付物另建带日期的目录或压缩包，不覆盖历史版本。

## 目录结构

在课程根目录下建立：

```
课程名/
├─ 01_视频/        原始视频，可删除，文件名保留在 manifest
├─ 02_音频/        可选，m4a
├─ 03_转写/        *_clean.txt 与 *_readable.md
├─ 04_考点/        考点提炼、总表、模拟卷、思维导图
├─ 05_课件/        PPTX、PDF 与提取出的 md
├─ 06_教材/        教材 PDF 与提取文本
├─ 07_试卷/        往年题、样卷
├─ _lms/           西交 LMS 登录态、活动清单、下载直链与状态
├─ _batch/         讲次映射、转写队列与状态
├─ scripts/        流水线脚本
├─ templates/      模板
├─ course_config.json
├─ course_manifest.csv
├─ course_index.md
├─ glossary.tsv
├─ CLAUDE.md
└─ _交接_新对话起点.md
```

## 快速开始

先确认环境（缺什么会给出安装提示）：

```bash
python ~/.claude/skills/exam-prep-workflow/scripts/doctor.py
```

在任意目录运行 skill 里的建库脚本：

```bash
python ~/.claude/skills/exam-prep-workflow/scripts/new_course.py "./社会学概论" \
  --course-name "社会学概论" \
  --exam-date 2026-12-20 \
  --exam-time "09:00-11:00" \
  --exam-place "主楼 B201" \
  --question-types "填空,名词解释,简答,论述"
```

Windows 的 PowerShell 或 cmd 里把 `~` 换成 `$env:USERPROFILE`（PowerShell）或 `%USERPROFILE%`（cmd），路径分隔符用 `/` 即可。

脚本会建目录、复制模板和脚本、生成 `course_config.json`、`course_manifest.csv`、`course_index.md`、`glossary.tsv`、`CLAUDE.md`。建好后进入课程目录，后续命令用课程自己的 `scripts/`。

## 阶段 0 到 8

### 阶段 0：建库与 intake

确认课程名、考试时间地点、题型、视频来源、PPT、教材、往年题、老师复习重点。把课程信息写进 `course_config.json` 和 `CLAUDE.md`。

### 阶段 1：素材入库

- 视频：用 `scripts/ingest.py` 下载、转写、纠错、更新 manifest。已有文件用 `--file`，重复处理用 `--force`。
- 下载进度面板：`scripts/dashboard.py` 生成 `dashboard.html`，读取同目录 `download_status.js`，每 3 秒自动刷新，适合批量下载时挂机查看。模板在 `templates/dashboard.html`。
- 只省磁盘时用 `--audio-only`。很多学校服务器音视频细粒度交错，只取音频并不省流量，不要向用户承诺省流量。
- 转写：`faster-whisper large-v3`，约 12 倍速，取决于 GPU。
- 纠错：按 `glossary.tsv` 跑 `scripts/clean.py`，产出 `_clean.txt` 与 `_readable.md`。
- PPT：`scripts/extract_ppt.py` 提取 PPTX/PDF 到 `05_课件/*.md`，保留页码。
- 教材：用 MinerU 或 PyMuPDF 提取，保留页码和章节。
- 每入库一段，更新 `course_manifest.csv`，跑 `scripts/make_index.py`。

#### 西交 LMS（XJTU）录屏模式

课程回放在 `lms.xjtu.edu.cn` 上时，用下面这套脚本，全程本地运行：

1. 登录：`python scripts/lms_login.py`，在弹出的浏览器里完成统一身份认证，登录态保存在 `_lms/edge_profile`
2. 找课程 ID：`python scripts/lms_probe_courses.py`，或看课程页地址 `/course/<ID>/`
3. 枚举回放并解析直链：`python scripts/lms_prepare_course.py --course-id <ID>`（加 `--download` 可在解析完自动后台启动下载）
4. 下载：`python scripts/lms_download.py`，4 MB 分块、4 线程、断点续传，输出到 `01_视频/_原始录屏/`，每段完成写 `.done`，ffprobe 校验不通过写 `.bad`
5. 自动转写：另开一个终端跑 `python scripts/batch_watch.py`，监听 `.done` 标记，依次提音频、转写、纠错；或手动写 `_batch/queue.json` 跑 `python scripts/batch_process.py _batch/queue.json`
6. 讲次映射：下载文件名是 `YYYY-MM-DD_HHMM_录屏`，在 `_batch/name_map.json` 里把原始名映射到 `第NN讲_日期_主题_上/下`，转写输出就会用正式名
7. 进度面板：下载面板 `python scripts/dashboard.py --status-dir _lms --course "<课程名>" --open`；转写面板先常驻 `python scripts/transcribe_status_loop.py`，再 `python scripts/transcribe_dashboard.py --open`
8. 课件下载：`python scripts/lms_courseware.py --course-id <ID>` 把 material 活动里的 PPT/PDF 保存到 `05_课件/教师资料/`
9. 一键全自动：`python scripts/auto_pipeline.py --course-id <ID> --open`，依次解析直链、生成并打开两个面板、边下载边转写、纠错、刷新状态、更新索引；加 `--loop-min 30` 常驻监听新课

注意事项：

- 服务器约在单个响应 6 MB 处提前掐断，分块保持 4 MB、线程保持 4 路；不要改成 8 MB 或 16 路。
- 同一活动有两路视频：`encoder` 电脑录屏（首选），`instructor` 教师摄像头（备用，文件大约 4.8 倍）。
- 预签名直链会过期，解析后尽快下载；`.bad` 标记的文件默认不重试，确认需要重试再加 `--retry-bad`。
- 详细说明见 `references/01_ingest_and_transcribe.md` 的“西交 LMS 模式”。

详细命令与踩坑见 `references/01_ingest_and_transcribe.md`。

### 阶段 2：老师口径提取

读 `_clean.txt` 或 `_readable.md`，不要把所有原始转写一次性塞进主上下文。逐讲建立“考试信号账本”：

| 原话 | 时间戳区间 | 强度 | 来源文件 | 备注 |
|---|---|---|---|---|

必须抓：

- 老师明确说“必考”“重点”“可能考”“不考”的句子
- 点名的题型，如填空、名词解释、简答、材料论述
- 往年考过的题和“我考过大家”的句子
- 老师最后几分钟的全课总览
- 老师对某讲难度、权重、复习顺序的判断

时间戳要指向原句，不指向话题起点。同一日期有多个转写文件时，标注“09-20上/下”“09-17三/四”等来源标签。

详细规则见 `references/02_exam_authority.md`。

### 阶段 3：逐讲考点文档

按 `templates/考点提炼模板.md` 写 `04_考点/<课程>_第NN讲_<主题>_考点提炼.md`。

每讲至少包含：

- 考试信息与复习优先级
- 本讲权重与老师总览原话
- 必考、重点、可能考、不重点/不考
- 核心概念速记
- 名词解释清单
- 简答清单
- 题型预判
- 易错点

每个知识点标时间戳。名词解释按“定义、特征或例子”三段式。

### 阶段 4：跨讲总表

按 `templates/总表模板.md` 写 `04_考点/<课程>_跨N讲_老师考试口径总表.md`。

建议十部分：

1. 使用说明
2. 各讲权重总览表
3. 分讲详细口径
4. 跨讲易混对比
5. 名词解释必背清单
6. 简答必背清单
7. 材料论述准备
8. 不考清单
9. 考前一周检查表
10. 总览原话附录

总表是最终背诵主线，逐讲文档是补充细节。两边的口径必须一致。

### 阶段 5：引用审计

先跑 `scripts/check_citations.py` 做存在性检查，要求 BAD 0。再做语义抽查：

- 引用原句是否真的在转写稿里
- 时间戳是否指向原句，而不是话题起点
- 同一日期多文件时，是否引对了文件
- 句子是否被 ASR 识别错，导致引文与原文不一致
- 内容是否有实质性错误，不只是时间戳错误

常见问题和修复方法见 `references/03_citation_audit.md`。

### 阶段 6：模拟卷与预测卷

先做覆盖矩阵，再出卷。覆盖矩阵把总表里的每个必考、重点、可能考条目映射到至少一套卷子。

卷型建议：

- 全真预测卷：按真实题型、分值和时长，覆盖全部章节
- 专项卷：按章节或题型拆分，集中训练
- 补漏卷：覆盖二三级考点和边角概念
- 覆盖核对表：逐条列出考点、覆盖卷次、题号

答案要附评分点和预测依据。材料题要按老师说的格式设置，例如“从两个功能论加结构主义中选一至二解释材料”。材料如果是自拟，必须在卷内注明，不能伪装成真题。

详细设计见 `references/04_mock_exams.md`。

### 阶段 7：思维导图

从总表生成树：

- 考试信息
- 核心必考速览
- 每讲：权重、必考、重点、可能考、不考、核心概念、名词解释、简答、易错
- 跨讲对比
- 题型与答题模板
- 不考清单
- 考前倒计时
- 总览关键词

优先级颜色：必考红、重点橙、可能考蓝、不考灰、对比紫。

输出三种格式：

- `.xmind`：XMind 8 XML，带 priority 标记
- `.html`：离线可搜索、可折叠、可筛选、可打印 PDF
- `.md`：缩进大纲，可导入其他导图工具

用 `scripts/make_mindmap.py` 读取 `04_考点/mindmap.json` 生成三件套。数据格式见 `templates/mindmap.example.json`。

### 阶段 8：交付与交接

- 生成 DOCX：`pandoc "<md>" -o "<docx>" --toc --toc-depth=2`，总表用 `--toc-depth=3`
- 文件名带日期戳，最终交付物复制到 `_输出文件/`
- 写 `00_先看这里_使用说明.md`，包含考试信息、包内结构、最后几天使用顺序、最硬考点、可信度边界
- 用 `scripts/package_course.py` 打包 zip，解压验证文件数和哈希
- 更新 `course_manifest.csv` 与 `course_index.md`
- 写 `_交接_新对话起点.md`，记录已完成、未完成、关键修正、下一步
- 更新项目记忆，只记非显然的流程和约束

详细交付规范见 `references/05_delivery.md`。

## 质量闸门

交付前逐条检查：

- [ ] 每一讲都有考点文档，没有整讲遗漏
- [ ] 每个知识点有时间戳，时间戳指向原句区间
- [ ] 必考、重点、可能考、不考四级标注有老师原话依据
- [ ] 没有把框架性推测写成老师原话
- [ ] 引用存在性检查 BAD 0
- [ ] 语义抽查过的低分引用都有解释
- [ ] 总表与逐讲文档口径一致
- [ ] 模拟卷覆盖矩阵没有空白，或空白项明确标“总表速记”
- [ ] 材料题注明自拟，不伪装真题
- [ ] DOCX 有目录，文件名带日期
- [ ] 最终 zip 解压验证通过
- [ ] 交接文件和记忆已更新

## 参考文件

本 skill 根目录：`~/.claude/skills/exam-prep-workflow`（Windows 为 `%USERPROFILE%\.claude\skills\exam-prep-workflow`）。下面的路径都相对这个目录。

- `references/01_ingest_and_transcribe.md`：下载、转写、纠错、PPT 与教材提取
- `references/02_exam_authority.md`：老师口径提取、强度分级、时间戳规则
- `references/03_citation_audit.md`：引用存在性与语义审计
- `references/04_mock_exams.md`：模拟卷、预测卷、覆盖矩阵
- `references/05_delivery.md`：DOCX、ZIP、索引、交接
- `templates/考点提炼模板.md`
- `templates/总表模板.md`
- `templates/模拟卷模板.md`
- `templates/使用说明模板.md`
- `templates/CLAUDE模板.md`
- `examples/anthropology_case.md`：一门八讲课程的匿名复盘与踩坑记录

## 注意

- 这个 skill 是用户级 skill，放在 `~/.claude/skills/exam-prep-workflow`，任何项目都能调用。
- 跨平台：Windows、macOS、Linux 均可运行。`transcribe.py` 默认尝试 CUDA，没有 GPU 会自动回退到 CPU。
- 依赖自动安装：脚本在导入第三方模块前调用 `scripts/_deps.py` 的 `ensure`，缺失时自动 `pip install` 并继续；`scripts/setup_deps.py` 可一次装齐；禁用设 `EXAM_PREP_NO_AUTO_INSTALL=1`。首次转写会自动下载 whisper 模型到本地缓存。
- 本仓库只包含流程、模板和脚本，不包含任何课程视频、转写稿或老师原话；这些内容留在本地，不要提交。
- 新建课程时用 `scripts/new_course.py` 复制脚本和模板，不要在 skill 目录里直接跑 ingest。
- 如果 Claude Code 没有立即识别新 skill，重启会话或重新加载窗口。
