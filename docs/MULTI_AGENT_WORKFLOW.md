# 多 Agent 协作规范（Multi-Agent Collaboration Protocol）

当本项目由多个 AI Agent（或“人类开发者 + 多专业子 Agent”）并行协作推进时，必须遵循本协议，确保分工清晰、无文件冲突、过程可追溯、结果经过交叉验证。

---

## 1. 标准角色划分与权限边界

| 角色（Role） | 核心职责 | 允许修改的路径（File Ownership） | 禁止越权范围 |
| :--- | :--- | :--- | :--- |
| **Coordinator（总控编排）** | 拆解任务、分配边界、审核交接产物、最终集成与 Git 推送 | 根目录统筹文档（`README.md`, `AGENTS.md`）及分支合并 | 不与 Worker 同时编辑同一代码文件 |
| **Theory & Literature Agent（理论审查）** | 核对论文公式、统计假设、边界条件、章节引用与概念准确性 | 只读审查；输出审校意见文档 | 不直接改写仿真主代码 |
| **Simulation Agent（仿真算法）** | 编写/优化 PyTorch 仿真、消融与基线实验，产出图表与 `metrics_summary.json` | `simulation/*.py`, `simulation/results/*`, `requirements.txt` | 不直接修改 PPT 文稿 |
| **Presentation Agent（汇报与可视化）** | 维护 PPT 构建脚本、排版修正、渲染 PNG 视觉审查 | `simulation/build_upgraded_pptx.py`, `*_升级版.pptx` | 不篡改仿真原始数据与指标 |
| **QA / Verifier Agent（独立验收）** | 独立运行复现脚本、核对数值一致性、审查 PPT 渲染图与 Git Diff | 只读运行测试与输出验收报告 | 不自行“静默修复”跳过上报 |

> **单一写者原则（Single-Writer Rule）**：同一时刻，任何文件只允许归属一个活跃 Agent 写入，从源头避免多人/多 Agent 直接推送 `main` 时产生冲突。

---

## 2. 协作生命周期（4 阶段流水线）

```mermaid
flowchart LR
    P1["Phase 1: 任务契约<br/>明确目标/边界/验收标准"] --> P2["Phase 2: 隔离执行<br/>分角色独立产出与自测"]
    P2 --> P3["Phase 3: 交叉验证<br/>QA 独立复核数值与视觉"]
    P3 --> P4["Phase 4: 集成发布<br/>规范提交/合并/推送"]
```

### Phase 1 — 任务契约（Briefing）
Coordinator 下发任务时必须明确 4 项要素：
1. **Goal**：可判定的完成目标；
2. **Scope / Ownership**：明确可写文件列表与只读参考文件；
3. **Interface Contract**：输入/输出数据结构（例如 `metrics_summary.json` 的键名与图幅比例）；
4. **Done Criteria**：明确的验证命令与通过标准。

### Phase 2 — 分工执行（Isolated Execution）
- 各角色只在各自归属的文件路径内修改（避免同时编辑同一文件），完成后执行本地自测。
- 仿真产物必须落盘为结构化文件（如 `metrics_summary.json` + 固定文件名 PNG），下游 Presentation Agent 只读取结构化产物，不从聊天记录里手抄数字。

### Phase 3 — 独立交叉验收（Cross-Verification）
- **不可自审自批**：产出核心仿真或 PPT 的 Agent 完成自检后，须由另一视角（Coordinator 或 QA Agent）核验：
  1. 代码可干净复现，无硬编码路径；
  2. PPT 中每个数字与 `metrics_summary.json` 及论文原文 100% 一致；
  3. 渲染出的全部 PPT 页面无排版瑕疵。

### Phase 4 — 集成与直推（Direct Push to `main`）
- **无需提交 PR**：验收通过后，由 Coordinator（或负责该模块的协作者）执行 `git pull --rebase origin main`，按原子提交直接 `git push origin main`。
- 发现冲突时本地解决并重新跑通验证门禁后再推送，严禁 `force push`。

---

## 3. Agent 交接契约（Handoff Template）

任意 Agent 完成阶段任务向 Coordinator 或下游交接时，必须提供精简结构化报告：

```markdown
### Handoff Summary
- **Role / Task**: Simulation Agent — AR(3) Cauchy reproduction & ablation
- **Changed Files**: `simulation/reproduce_lrao_cauchy.py`, `simulation/results/*`
- **Verification Run**: `python -u simulation/reproduce_lrao_cauchy.py` (exit 0, 434s)
- **Key Metrics**: CNN(k=5) N=1024 AUC=0.8884, tr(LFI)/tr(FI)=0.8853, score corr=0.9997
- **Open Risks / Next Step**: Ready for Presentation Agent to embed fig1/fig2 into slides.
```

---

## 4. 冲突与异常处理机制

- **指标与理论矛盾**：如实验出现 `tr(LFI)/tr(FI) > 1` 的有限样本估计波动，必须交由 Theory Agent 核实是否为 Bartlett 周期图分母有限样本偏差所致，并在文档中诚实说明，不得人为截断隐藏。
- **阻塞上报**：遇到环境缺失、网络受限、权限不足或需求歧义时，立即停止猜测并向 Coordinator / 人类开发者报告阻塞原因与可选方案。
- **成本与清理**：任务结束后及时清理临时导出截图（如 `scratch/` 目录），确保仓库干净轻量化。
