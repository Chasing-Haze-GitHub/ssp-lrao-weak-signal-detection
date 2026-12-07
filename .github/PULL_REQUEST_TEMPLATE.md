## 变更摘要（Summary）
- 简述本次 PR 的目标与核心改动：

## 关联模块（Scope）
- [ ] `sim` 仿真代码与实验逻辑
- [ ] `results` 实验图表与量化指标
- [ ] `slides` 汇报 PPT 与构建脚本
- [ ] `docs / governance` 文档与协作规范
- [ ] `ci / repo` 工程配置

## 验收与自检清单（Verification Checklist）
- [ ] 遵守 [AGENTS.md](../AGENTS.md) 与 [AI 开发规范](../docs/AI_DEVELOPMENT_GUIDE.md)（无硬编码绝对路径、统计概念准确、随机种子固定）
- [ ] 若改动仿真代码，已完整运行 `simulation/reproduce_lrao_cauchy.py` 且结果与 `metrics_summary.json` 一致
- [ ] 若改动 PPT，已重新运行 `simulation/build_upgraded_pptx.py` 并渲染逐页检查无文字截断/重叠/图像裁切
- [ ] Commit 信息严格符合 [Conventional Commits 规范](../docs/GIT_COMMIT_CONVENTIONS.md)
- [ ] 无临时文件、缓存、隐私信息或超大二进制文件混入

## 多 Agent 协作与验证说明（如适用）
- **参与角色**：
- **验证命令与关键结果**：
