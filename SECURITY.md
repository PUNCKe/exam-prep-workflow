# 安全说明

## 报告问题

请不要通过公开 issue 报告安全问题。请使用 GitHub 的 [私密漏洞报告](https://github.com/PUNCKe/exam-prep-workflow/security/advisories/new)，说明影响范围、复现步骤和受影响的脚本版本。

## 本项目可能涉及的安全边界

- **LMS 登录态**：`scripts/lms_login.py` 把西交统一身份认证的登录结果保存在本机 `_lms/edge_profile/`。该目录已被 `.gitignore` 忽略，不要提交、打包或发给他人。
- **预签名直链**：`_lms/download_urls.json` 里的链接有时效性和访问权限，不要贴到 issue 或讨论区。
- **课程资料**：真实课程视频、转写稿、老师原话、课件只应留在本地，仓库示例均为虚构内容。

## 支持范围

只对 `main` 分支的最新提交提供安全修复。
