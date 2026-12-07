# 任意噪声分布下的弱信号检测（LRao 复现与拓展）

统计信号处理课程期末项目，基于论文 *Detection of weak signals under arbitrary noise distributions*（[`arXiv:2603.01737v1`](https://arxiv.org/abs/2603.01737)，官方代码 [`jonaslindenberger/LRao-detector`](https://github.com/jonaslindenberger/LRao-detector)）。

包含 PyTorch 独立复现（AR(3) 滤波重尾 Cauchy 噪声）、6 类检测器对比、`k=1` 时序消融、学得 Score 函数可视化、16 页升级版汇报 PPT 及答辩讲稿。

## 实验结果（`SEED = 42`）

![AR(3) Cauchy Reproduction](simulation/results/fig1_cauchy_reproduction.png)
![Extension Baselines and Learned Score](simulation/results/fig2_extension_baselines_score.png)

| 检测器 | $N=128$ (`-25.3 dB`) AUC | $N=1024$ (`-34.3 dB`, 零重训) AUC | $\mathrm{tr}(\hat{\mathbf{J}}_0)/\mathrm{tr}(\mathbf{F}_0)$ |
| :--- | :---: | :---: | :---: |
| **Asymptotic Rao 理论界** | **0.9186** | **0.9186** | 1.0000 |
| **CNN (`k=5`) + LRao** | **0.8683** | **0.8884** | **0.8853** |
| Sign (Laplace) + GLRT | 0.6027 | 0.5764 | — |
| Scalar NN (`k=1`) + LRao | 0.5848 | 0.5948 | 0.1202 |
| Limiter ($3\sigma$) + GLRT | 0.5520 | 0.5360 | — |
| Gaussian GLRT | 0.5090 | 0.5161 | — |

- IID Cauchy 纯噪声训练下，CNN 学得的非单调重降映射与解析 score $\frac{2u}{1+u^2}$ 相关系数达 **`0.9997`**。

## 假设边界拓展实验（对称性 & 平稳性压力测试与修复）

![Stress Tests Extensions](simulation/results/fig3_stress_tests_extensions.png)

- **实验 A（打破对称假设 — 零均值偏态 GMM）**：论文 `bias=False` 奇函数约束受限于原点对称（`LFI/FI=0.78`, `AUC=0.879`）；放开 `bias=True` 后精确复原非对称 score（**`r=0.998`, `LFI/FI=0.990`, `AUC=0.919`**，逼近 Rao 理论界 `0.925`）。
- **实验 B（打破平稳假设 — 突发 Cauchy 噪声 $\kappa=1\to 8$）**：静止频域 DFT-LRao 的 5% 名义阈值实际虚警率从 `4.2%` 飙升至 **`28.0%`**（CFAR 彻底失效）；改用**时域异方差 LRao**（逐时刻鲁棒归一化 + 对角协方差）后全范围稳锁 CFAR（**`4.7%–5.2%`**）、`LFI/FI≈1.00` 且 AUC 保持 `0.89–0.91`。

## 快速运行

```bash
pip install -r requirements.txt
python -u simulation/reproduce_lrao_cauchy.py   # 核心复现与基线消融
python -u simulation/run_extensions.py          # 非对称/非平稳假设压力测试
python simulation/build_upgraded_pptx.py        # 重建升级版 17 页 PPT
```

## 协作者直接推送（无需 PR）

```bash
git pull --rebase origin main
git add <修改的文件>
git commit -m "feat(sim): 简述改动"
git push origin main
```

AI 开发、多 Agent 分工与提交规范统一见 [AGENTS.md](AGENTS.md)。
