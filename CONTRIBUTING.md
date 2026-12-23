# 参与贡献

欢迎一起维护 exam-prep-workflow。这个项目面向中文大学期末复习场景，最需要的是真实使用反馈和跨平台、跨学校的适配。

## 欢迎的贡献类型

- **新学校 / 新平台适配**：目前只有西交 LMS 专用脚本（`lms_*.py`），其他学校的 LMS、超星、雨课堂、录屏平台都可以加。建议新写 `scripts/lms_<school>.py`，复用 `_deps.ensure` 和 `_lms_common` 的浏览器启动方式，不要改坏现有西交流程。
- **跨平台实测**：在 macOS、Linux 上跑 demo 和 LMS 脚本，反馈或修复路径、编码、浏览器启动问题。
- **测试**：给 `scripts/` 补不依赖真实课程资料的自动化测试。
- **文档与翻译**：`references/` 五份中文流程翻译成英文，修正 README、模板里的错漏。
- **模板与流程改进**：考点模板、总表模板、模拟卷模板的字段和结构建议。
- **Bug 修复**：引用审计、思维导图、打包、面板等脚本的问题。

## 不要提交的内容

- 真实课程视频、音频、录屏、转写稿、PPT、教材、老师原话、真题、考试地点等个人信息
- 浏览器登录态（`_lms/edge_profile/`）、cookie、token、带签名的下载直链
- 任何课程专属的硬编码路径、课程 ID、老师姓名

需要举例时用 `examples/demo_course/` 里的虚构课程，或自行构造脱敏样例。

## 本地开发与自查

不需要把仓库装进 `~/.claude/skills/` 才能开发，clone 到任意目录即可。提交 PR 前请在仓库根目录跑一遍：

```bash
python -m compileall -q scripts
python scripts/check_citations.py examples/demo_course     # 期望 GRAND BAD 0
python scripts/make_index.py examples/demo_course
python scripts/make_mindmap.py examples/demo_course/04_考点/mindmap.json \
  --outdir examples/demo_course/04_考点 --name "示例课程_考点思维导图"
python scripts/package_course.py examples/demo_course \
  --out examples/demo_course/_输出文件/示例课程_最终版.zip
python scripts/new_course.py ./_tmp_course --course-name "测试课程" --exam-date 2027-01-10
python ./_tmp_course/scripts/make_index.py ./_tmp_course
python scripts/check_repo_hygiene.py
```

跑完记得删掉临时目录 `./_tmp_course` 和 `examples/demo_course/_输出文件/`。

## 代码约定

- Python 3.10+，只用标准库；需要第三方模块时在导入前调用 `from _deps import ensure; ensure([...], "用途")`，让使用者首次运行自动安装，不要在 README 之外要求手动 `pip install`。
- 路径一律用 `pathlib`，不要写死 Windows 盘符路径或用户目录的绝对路径；命令示例用 `./课程名` 或 `~/.claude/skills/exam-prep-workflow`。
- 脚本面向用户输出中文，代码注释中英不限；提交信息用简洁英文或中文均可，例如 `fix: citation checker handles multi-day files`。
- 新增脚本要在 `scripts/README.md`、`SKILL.md` 和 README 对应章节登记。
- 改动流程规则时，`SKILL.md` 与 `references/` 要同步更新。
- 不改动 `examples/anthropology_case.md` 的匿名化事实；不要重新引入真实课程信息。

## 提交 Pull Request

1. Fork 仓库并新建分支，名称如 `feat/lms-adapter-xxx`、`fix/windows-paths`、`docs/en-references`。
2. 按上面的自查命令跑通，在 PR 描述里贴出环境（系统、Python 版本）和结果。
3. 使用仓库的 PR 模板填写“做了什么、为什么、怎么测的”。
4. 涉及界面或面板的改动，附一张截图更好。

## 报告问题与讨论

- Bug 与功能请求用 [Issues](https://github.com/PUNCKe/exam-prep-workflow/issues)，模板会提示需要的信息。
- 用法疑问、适配讨论、经验分享到 [Discussions](https://github.com/PUNCKe/exam-prep-workflow/discussions)。
- 安全问题不要公开开 issue，见 [SECURITY.md](SECURITY.md)。

参与本项目即表示同意遵守 [行为准则](CODE_OF_CONDUCT.md)。
