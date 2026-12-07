# 协作者快速上手（无需 PR，直接 Push）

本仓库为课程小组协作项目，**无需提交 Pull Request**，协作者获得写权限后**直接向 `main` 分支推送即可**。

## 极简 3 步提交流程

```bash
# 1. 先同步远端最新代码（推荐 --rebase 保持记录整洁）
git pull --rebase origin main

# 2. 暂存并按简明规范提交
git add <你修改的文件>
git commit -m "feat(sim): add student-t noise experiment"

# 3. 直接推送到 main
git push origin main
```

> 若修改了 Python 脚本，推送前顺手跑一句语法检查即可：
> ```bash
> python -m py_compile simulation/reproduce_lrao_cauchy.py simulation/build_upgraded_pptx.py
> ```

## 相关规范速查

- **AI 开发入口规范**：[AGENTS.md](AGENTS.md) & [docs/AI_DEVELOPMENT_GUIDE.md](docs/AI_DEVELOPMENT_GUIDE.md)
- **多 Agent 协作规范**：[docs/MULTI_AGENT_WORKFLOW.md](docs/MULTI_AGENT_WORKFLOW.md)
- **Git 提交规范**：[docs/GIT_COMMIT_CONVENTIONS.md](docs/GIT_COMMIT_CONVENTIONS.md)

