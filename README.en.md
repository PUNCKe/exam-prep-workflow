# exam-prep-workflow

[![CI](https://github.com/PUNCKe/exam-prep-workflow/actions/workflows/ci.yml/badge.svg)](https://github.com/PUNCKe/exam-prep-workflow/actions/workflows/ci.yml)

English | [中文](README.md)

A [Claude Code](https://docs.anthropic.com/en/docs/claude-code) skill that turns lecture recordings, transcripts, slides, textbooks and instructor hints into an auditable, exam-ready study base.

Most "let the AI summarize my lectures" prompts fail at two things: separating what the instructor actually said from model inference, and letting every claim be traced back to a specific timestamp in the recording. This skill makes both properties systematic with a fixed workflow plus deterministic Python scripts.

## What it produces

- **Per-lecture exam notes** with four authority levels (must-know / key / possible / excluded), each backed by a quoted sentence and a start-end timestamp
- **Cross-lecture master table** for memorization: comparisons, must-memorize lists, excluded topics
- **Citation audit**: `check_citations.py` verifies every dated citation exists in the transcript (target: BAD 0), followed by semantic spot checks
- **Mock and predicted exams**: coverage matrix first, then papers with scoring points and evidence labels; synthetic material is always marked as such
- **Mind map** in three formats: XMind, offline HTML (search, fold, filter by priority, print), Markdown
- **Delivery package**: DOCX, a usage guide with a last-days study plan and confidence boundary, dated ZIP

## Workflow

| Stage | What happens | Script / artifact |
|---|---|---|
| 0 | Create a course workspace | `new_course.py` |
| 1 | Ingest: download, extract audio, transcribe, glossary cleanup, PPT/PDF extraction | `ingest.py`, `transcribe.py`, `clean.py`, `extract_ppt.py` |
| 2 | Extract instructor signals into an authority ledger | `references/02_exam_authority.md` |
| 3 | Per-lecture notes | `templates/考点提炼模板.md` |
| 4 | Cross-lecture master table | `templates/总表模板.md` |
| 5 | Citation audit: existence plus semantics | `check_citations.py` |
| 6 | Coverage matrix and mock exams | `references/04_mock_exams.md` |
| 7 | Mind map in three formats | `make_mindmap.py` |
| 8 | Delivery: DOCX, usage guide, ZIP, index | `package_course.py`, `make_index.py` |

The full procedure lives in [SKILL.md](SKILL.md) (Chinese).

## Install

```bash
git clone https://github.com/PUNCKe/exam-prep-workflow.git ~/.claude/skills/exam-prep-workflow
```

No manual `pip install` is required for Python packages: each script checks for the modules it needs (`requests`, `playwright`, `faster-whisper`, `numpy`, `python-pptx`, `PyMuPDF`) and installs missing ones automatically on first run, then continues. The Whisper model (large-v3 by default, ~3 GB) is downloaded and cached automatically on first transcription. To preinstall everything at once, run `python scripts/setup_deps.py`. Set `EXAM_PREP_NO_AUTO_INSTALL=1` to disable auto-install.

Install `ffmpeg` and `ffprobe` (required for audio extraction) and optionally `pandoc` (Markdown to DOCX) yourself once. Restart Claude Code; triggered by prompts such as "help me prepare for this course" or `/exam-prep-workflow`.

The core scripts (workspace, index, citation audit, mind map, packaging) use only the Python 3.10+ standard library. On machines without an NVIDIA GPU, transcription falls back to CPU automatically.

Check your environment:

```bash
python scripts/doctor.py
```

## Quick start

```bash
python scripts/new_course.py "./sociology-intro" \
  --course-name "社会学概论" \
  --exam-date 2026-12-20 \
  --question-types "填空,名词解释,简答,论述"
```

Then follow [SKILL.md](SKILL.md) stage by stage, or let Claude Code drive it.

## Run the bundled demo

`examples/demo_course/` is a fully fictional mini course with no real course material:

```bash
python scripts/check_citations.py examples/demo_course          # expect GRAND BAD 0
python scripts/make_index.py examples/demo_course
python scripts/make_mindmap.py examples/demo_course/04_考点/mindmap.json \
  --outdir examples/demo_course/04_考点 --name "示例课程_考点思维导图"
python scripts/package_course.py examples/demo_course \
  --out examples/demo_course/_输出文件/示例课程_最终版.zip
```

## XJTU LMS mode

For courses whose recordings live on `lms.xjtu.edu.cn`, five local scripts cover login, enumeration, resumable download and automatic transcription. Run them from the course directory:

```bash
python scripts/lms_login.py                                  # browser login via XJTU unified auth
python scripts/lms_probe_courses.py                          # list course IDs
python scripts/lms_prepare_course.py --course-id <ID>        # enumerate replays, resolve signed URLs
python scripts/lms_download.py                               # 4 MB chunks, 4 threads, resume, ffprobe check
python scripts/batch_watch.py                                # watch .done files, extract audio, transcribe, clean
```

Recordings are saved as `01_视频/_原始录屏/YYYY-MM-DD_HHMM_录屏.mp4`; map raw names to lecture names in `_batch/name_map.json`. Login state stays local under `_lms/edge_profile`. See [references/01_ingest_and_transcribe.md](references/01_ingest_and_transcribe.md) for details (Chinese).

Two local web dashboards show live progress (auto-refreshing every 3 s): the download dashboard (`scripts/dashboard.py --status-dir _lms --open`) and the transcription dashboard (`scripts/transcribe_status_loop.py` writing status, `scripts/transcribe_dashboard.py --open` to view). Teacher materials on LMS can be pulled with `scripts/lms_courseware.py --course-id <ID>`.

One-command automation:

```bash
python scripts/auto_pipeline.py --course-id <ID> --open      # prepare -> download + transcribe -> clean -> index
python scripts/auto_pipeline.py --course-id <ID> --loop-min 30   # keep polling for newly posted lectures
```

## Layout

```
exam-prep-workflow/
├─ SKILL.md              main skill file (workflow, principles, quality gates)
├─ README.md / README.en.md
├─ requirements.txt
├─ references/           5 stage guides (Chinese)
├─ templates/            note, master table, mock exam, guide, CLAUDE, mind map JSON
├─ scripts/              22 cross-platform scripts
└─ examples/
   ├─ anthropology_case.md   anonymized case study of an 8-lecture course
   └─ demo_course/           runnable fictional mini course
```

## Scope and compliance

- This repository contains **no** real course videos, transcripts, slides, textbooks, instructor quotes or past exams. Keep those local; `.gitignore` excludes common media and workspace folders.
- Mock papers are self-authored practice material, never real exam papers.
- Use it in line with your school's academic integrity rules.

## Contributing

Contributions are welcome: LMS adapters for other universities, macOS/Linux testing, automated tests, documentation and translations. See [CONTRIBUTING.md](CONTRIBUTING.md) (Chinese) for setup and conventions. Use [Issues](https://github.com/PUNCKe/exam-prep-workflow/issues) for bugs and feature requests and [Discussions](https://github.com/PUNCKe/exam-prep-workflow/discussions) for questions. By participating you agree to the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

[MIT](LICENSE)
