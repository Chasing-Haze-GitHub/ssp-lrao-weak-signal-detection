# Git 提交与分支协作规范（Git Commit Conventions）

本仓库严格遵循 **Conventional Commits v1.0.0** 与清晰的分支管理策略，以确保人类成员与多 AI Agent 的提交历史可读、可追溯、可自动化校验。

---

## 1. Commit Message 格式

```text
<type>(<scope>): <subject>

[可选正文 body：解释为什么这样改、关键实验指标或设计取舍]

[可选脚注 footer：关联 Issue、破坏性变更或 AI 协作声明]
```

### 1.1 允许的 `type` 类型

| Type | 用途 |
| :--- | :--- |
| `feat` | 新增实验、算法模块、可视化图表、PPT 新页面或新功能 |
| `fix` | 修复代码 Bug、数学/统计概念错误、PPT 排版裁切或链接失效 |
| `docs` | 仅修改文档（`README.md`, `AGENTS.md`, `docs/*`, `CONTRIBUTING.md`） |
| `refactor` | 重构代码结构（不改变实验数学逻辑与输出结果） |
| `perf` | 性能优化（如向量化加速、FFT 内存优化） |
| `test` | 新增或补充数值正确性检查、单元测试或 CI 校验 |
| `chore` | 工程配置、`.gitignore`、`requirements.txt`、CI 工作流等杂项 |
| `style` | 代码格式化、图例样式微调（不影响逻辑） |

### 1.2 推荐的 `scope` 枚举

- `sim`：仿真算法脚本与核心实验（`simulation/reproduce_lrao_cauchy.py` 等）
- `results`：仿真输出的图表与 `metrics_summary.json`
- `slides`：PPT 文稿与自动构建脚本（`build_upgraded_pptx.py`、`*.pptx`）
- `governance`：AI 开发规范、多 Agent 协作规范、Git 提交规范
- `ci`：GitHub Actions 工作流与 PR 模板
- `repo`：仓库初始化、依赖清单、`.gitignore`、参考论文资料

### 1.3 `subject` 写作要求

- 使用祈使句，简洁明确，建议不超过 72 个字符；
- 末尾**不加**句号；
- 优先使用英文（便于工具链与开源协作兼容），必要时可在正文补充中文说明。

### 1.4 标准提交示例

```text
feat(sim): add PyTorch AR(3) Cauchy LRao reproduction and extension study

- Implement 3-layer odd-symmetric 1D-CNN (2200 params, tanh, no bias) trained
  exclusively on noise-only data via DFT-domain LFI trace maximization.
- Add zero-retraining transfer evaluation from N=128 (AUC=0.868) to N=1024 (AUC=0.888).
- Add 6-detector baseline comparison, k=1 ablation, and IID Cauchy score visualization (r=0.9997).
```

```text
fix(slides): correct DPI Fisher info wording and uncrop CNN architecture SVG
```

```text
docs(governance): define AI development, multi-agent workflow, and git standards
```

---

## 2. 极简推送策略（Direct-to-Main，无需 PR）

本仓库为轻量小组课题协作，**不强制开分支、无需提交 PR**，协作者直接向 `main` 推送即可：

```bash
# 每次推送前的标准 3 行命令
git pull --rebase origin main
git add <files>
git commit -m "<type>(<scope>): <subject>"
git push origin main
```

- **默认主干直推**：日常新增仿真、修改讲稿、调整 PPT 或文档，直接提交并 `git push origin main`。
- **先拉后推**：推送前执行 `git pull --rebase origin main`，避免无意义的 merge commit 与覆盖冲突。
- **禁止 `force push`**：任何情况下不对 `main` 执行 `git push --force`。
- **可选临时分支**：仅在做高风险大重构或多人同时修改同一脚本时，可按需临时建分支，本地合并后直接推送 `main`。

---

## 3. 原子提交与二进制文件策略

1. **原子提交（Atomic Commits）**：每次提交只做一件独立完整的事。避免把“算法修改 + PPT 排版 + 规范文档”混在同一个 `update files` 提交中。
2. **禁止提交的文件**：
   - `__pycache__/`、`.venv/`、Office 临时锁文件 `~$*.pptx`；
   - 临时逐页渲染导出目录（如 `scratch/`、`tmp/`）；
   - 体积超过 20 MB 的未压缩数据集或大型模型 checkpoint。
3. **二进制产物规范**：
   - 本仓库保留精简的高清实验图（`< 1 MB`）与课程汇报 PPT（`< 2 MB`）便于直接预览与答辩展示；
   - 每次更新 PPT 或图表时，必须同步更新对应的生成脚本（`reproduce_lrao_cauchy.py` / `build_upgraded_pptx.py`），保证二进制产物可追溯重建。

---

## 4. AI 协作声明（可选）

当提交包含 AI Agent 实质性协助编写的代码或实验分析时，可在 Commit 正文中简短注明验证命令与关键结果（无需额外流程）。
