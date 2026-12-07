# AGENTS.md — AI 协作与开发总规范

本文件是面向所有 AI 编码助手与自动化 Agent（包括但不限于 Antigravity、Claude Code、Codex、Cursor、GitHub Copilot）的**唯一最高优先级工程入口指令**。在开始任何代码修改、实验仿真、文档编写或 Git 操作前，Agent 必须先完整阅读并遵守本规范。

---

## 1. 项目概览与核心目录

- **课题**：统计信号处理课程期末汇报与复现研究 — *Detection of weak signals under arbitrary noise distributions*（Zschetzsche et al., `arXiv:2603.01737v1`, 2026）
- **核心代码**：
  - `simulation/reproduce_lrao_cauchy.py`：AR(3) 滤波 Cauchy 噪声下的 1D-CNN + LRao 复现、6 检测器基线对比、`k=1` 时序消融与 IID Cauchy score 函数可视化。
  - `simulation/build_upgraded_pptx.py`：基于 `python-pptx` 的升级版汇报文稿自动化构建脚本。
- **产出物**：
  - `simulation/results/`：高清实验图与结构化指标 `metrics_summary.json`。
  - `LRao弱信号检测论文汇报_升级版.pptx`：16 页最终汇报稿（原版 `LRao弱信号检测论文汇报.pptx` 保留作为只读备份）。
- **专项规范文档**：
  - AI 开发详则：[docs/AI_DEVELOPMENT_GUIDE.md](docs/AI_DEVELOPMENT_GUIDE.md)
  - 多 Agent 协作协议：[docs/MULTI_AGENT_WORKFLOW.md](docs/MULTI_AGENT_WORKFLOW.md)
  - Git 提交与分支规范：[docs/GIT_COMMIT_CONVENTIONS.md](docs/GIT_COMMIT_CONVENTIONS.md)

---

## 2. 不可违背的红线规则（Hard Rules）

1. **统计学与信号处理严谨性**：
   - 严禁混淆**经典频率派估计**（如本文的 LBLUE / BLUE / MLE / CRLB）与**贝叶斯估计**（LMMSE / MMSE / MAP）。
   - 严禁违背 Fisher 信息数据处理不等式（确定性变换不会增大真实 FI $\mathbf{F}$，本方法最大化的是下界 LFI $\mathbf{J} \preceq \mathbf{F}$）。
   - 所有指标（AUC、SNR、$\mathrm{tr}(\hat{\mathbf{J}}_0)/\mathrm{tr}(\mathbf{F}_0)$、相关系数）必须由实际运行结果产生，**严禁伪造、估算或篡改仿真数据**。
2. **可复现性与零硬编码**：
   - 所有随机实验必须固定随机种子（默认 `SEED = 42`），并同步导出量化指标到 `simulation/results/metrics_summary.json`。
   - 严禁在代码中硬编码本机绝对路径（如 `C:\Users\...` 或 `D:\...`），统一使用相对于 `__file__` 或仓库根目录的路径。
3. **非破坏性操作**：
   - 保留原始参考资料（`2603.01737v1.pdf`、`LRao弱信号检测论文汇报.pptx`）只读，不得原地覆盖破坏。
   - 严禁未经用户明确授权执行 `git push --force`、`git reset --hard` 或修改已推送的公共提交历史。
4. **视觉与结果双重验收**：
   - 修改仿真代码后，必须实际执行脚本并检查输出日志、指标与生成图片。
   - 修改 PPT 后，必须导出渲染图片并逐页视觉检查，确保无文字重叠、截断、公式错位或图像裁切。
5. **安全与隐私**：
   - 严禁将 API Key、个人 Token、隐私日志或超过 50 MB 的未追踪临时文件提交至公开仓库。

---

## 3. 快速验证命令（Verification Gate）

任何代码或文档变更提交前，应至少通过以下检查：

```bash
# 1. Python 语法与静态路径检查
python -m py_compile simulation/reproduce_lrao_cauchy.py simulation/build_upgraded_pptx.py

# 2. 重新运行仿真（当修改算法/参数时）
python -u simulation/reproduce_lrao_cauchy.py

# 3. 重新生成升级版 PPT（当修改图表或文案时）
python simulation/build_upgraded_pptx.py
```

---

## 4. 变更后的标准收尾流程

1. 核对 `git status` 与 `git diff`，确认无临时文件、缓存或误改文件混入。
2. 先 `git pull --rebase origin main`，再严格按照 [docs/GIT_COMMIT_CONVENTIONS.md](docs/GIT_COMMIT_CONVENTIONS.md) 的 Conventional Commits 格式拆分为原子提交并**直接 `git push origin main`（无需提 PR）**。
3. 若由多 Agent 协同完成，需按 [docs/MULTI_AGENT_WORKFLOW.md](docs/MULTI_AGENT_WORKFLOW.md) 完成跨角色交叉验证与交接摘要后再推送。
