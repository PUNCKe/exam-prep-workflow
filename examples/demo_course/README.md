# demo_course

一个完全虚构的迷你课程，演示 exam-prep-workflow 的目录结构与可运行脚本。所有内容均不对应真实课程。

从仓库根目录运行：

```bash
python scripts/doctor.py
python scripts/check_citations.py examples/demo_course
python scripts/make_index.py examples/demo_course
python scripts/make_mindmap.py examples/demo_course/04_考点/mindmap.json --outdir examples/demo_course/04_考点 --name 示例课程_考点思维导图
python scripts/package_course.py examples/demo_course --out examples/demo_course/_输出文件/示例课程_最终版.zip
```
