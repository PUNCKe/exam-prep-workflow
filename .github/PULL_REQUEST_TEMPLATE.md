## 做了什么

<!-- 一句话说明改动内容和关联 issue，例如 Closes #12 -->

## 为什么

<!-- 解决什么问题，对哪类用户有帮助 -->

## 怎么测的

- 系统 / Python：
- 跑过的命令与结果：
  - [ ] `python -m compileall -q scripts`
  - [ ] demo 全流程（check_citations / make_index / make_mindmap / package）
  - [ ] `python scripts/new_course.py ./_tmp_course ...` 建库验证

## 检查清单

- [ ] 没有提交真实课程视频、转写稿、老师原话、个人信息、登录态或预签名直链
- [ ] 没有写死个人路径或课程 ID，路径使用 `pathlib`
- [ ] 新增第三方依赖已通过 `_deps.ensure` 声明，并同步 `requirements.txt`
- [ ] 新增或改动脚本已在 `scripts/README.md` 登记
- [ ] 改动了流程规则时同步更新 `SKILL.md` 与 `references/`
