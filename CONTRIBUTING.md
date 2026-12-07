# 参与贡献与协作指南（Contributing Guide）

欢迎同组成员与 AI Agent 共同完善本仓库的统计信号处理复现实验与汇报资料！参与开发前请依次阅读：

1. **AI 开发入口规范**：[AGENTS.md](AGENTS.md) & [docs/AI_DEVELOPMENT_GUIDE.md](docs/AI_DEVELOPMENT_GUIDE.md)
2. **多 Agent 协作协议**：[docs/MULTI_AGENT_WORKFLOW.md](docs/MULTI_AGENT_WORKFLOW.md)
3. **Git 提交与分支规范**：[docs/GIT_COMMIT_CONVENTIONS.md](docs/GIT_COMMIT_CONVENTIONS.md)

## 标准提交流程

1. 从最新 `main` 拉取特性分支：`git checkout -b feat/<your-topic>`（Agent 建议使用 `agent/<role>/<task>`）。
2. 完成修改后，运行本地验证门禁：
   ```bash
   python -m py_compile simulation/reproduce_lrao_cauchy.py simulation/build_upgraded_pptx.py
   ```
3. 按 Conventional Commits 规范提交代码，并填写 [PR 模板](.github/PULL_REQUEST_TEMPLATE.md) 中的验收清单。
4. 确认 GitHub Actions 静态检查与实验/视觉验收通过后再合并至 `main`。
