# 任意噪声分布下的弱信号检测：论文复现、拓展仿真与课程汇报

> **统计信号处理（Statistical Signal Processing）期末课题**  
> 论文：*Detection of weak signals under arbitrary noise distributions*（J. Zschetzsche, M. Weimar et al., [`arXiv:2603.01737v1`](https://arxiv.org/abs/2603.01737), 2026）  
> 作者官方代码库：[`jonaslindenberger/LRao-detector`](https://github.com/jonaslindenberger/LRao-detector)

本项目在精读原论文的基础上，使用 **PyTorch 独立复现**了 AR(3) 滤波重尾 Cauchy 噪声下的弱周期信号检测实验，并进一步完成了**6 类检测器定量基线对比**、**卷积核时序感受野消融（`k=5` vs `k=1`）**以及 **学得非线性与解析 Cauchy Score 函数的可解释性验证**；同时配套提供了修正并升级后的 16 页学术汇报 PPT 及可复现构建脚本。

---

## 一、核心思想与统计信号处理脉络

1. **问题建模**：在加性线性弱信号模型 $\mathbf{x} = \mathbf{H}\boldsymbol{\theta} + \mathbf{w}$ 中，对双侧局部假设 $\mathcal{H}_0: \boldsymbol{\theta}=\mathbf{0}$ vs $\mathcal{H}_1: \boldsymbol{\theta}\neq\mathbf{0}$ 进行检测，噪声 $\mathbf{w}$ 分布未知且具有**非高斯重尾、尖峰与时序相关性**。
2. **理论突破**：传统 Rao 检测器渐近最优但要求精确已知噪声 PDF；引入悲观高斯模型下的**线性 Fisher 信息（LFI）**下界 $\mathbf{J}_0 = (\nabla_{\boldsymbol{\theta}}\boldsymbol{\mu}_0)^\top \boldsymbol{\Sigma}_0^{-1}(\nabla_{\boldsymbol{\theta}}\boldsymbol{\mu}_0) \preceq \mathbf{F}_0$，构造仅依赖一、二阶统计量的 **LBLUE** 与 **LRao 检测器**：
   $$T_{\mathrm{LRao}}(\mathbf{x}) = (\hat{\boldsymbol{\theta}}_{\mathrm{LBLUE}} - \boldsymbol{\theta}_0)^\top \mathbf{J}_0 (\hat{\boldsymbol{\theta}}_{\mathrm{LBLUE}} - \boldsymbol{\theta}_0)$$
3. **纯噪声训练机制**：用轻量 3 层奇对称 1D-CNN（`tanh` 激活、无 `bias`、2,200 参数）在**纯噪声数据**上通过中心差分与频域 Toeplitz/DFT 周期图近似最小化 $C(\boldsymbol{\Psi}_W) = -\mathrm{tr}(\hat{\mathbf{J}}_0)$，把变换域 LFI 推向真实 FI，使变换域上的 LRao 渐近等价于最优 Rao 检测器。

---

## 二、自主复现与拓展仿真结果

### 1. AR(3) 滤波 Cauchy 噪声复现（对应论文 Fig. 3）

![AR(3) Cauchy Reproduction](simulation/results/fig1_cauchy_reproduction.png)

### 2. 多检测器基线对比、时序感受野消融与 Score 函数可解释性（自主拓展）

![Extension Baselines and Learned Score](simulation/results/fig2_extension_baselines_score.png)

### 3. 核心定量指标汇总（`SEED = 42`）

| 检测方法 | $N=128$ (`SNR = -25.3 dB`) AUC | $N=1024$ (`SNR = -34.3 dB`, 零重训) AUC | 校准 $\mathrm{tr}(\hat{\mathbf{J}}_0)/\mathrm{tr}(\mathbf{F}_0)$ |
| :--- | :---: | :---: | :---: |
| **Asymptotic Rao 最优理论界** | **0.9186** | **0.9186** | 1.0000 |
| **CNN (`k=5`) + LRao（本组复现）** | **0.8683** | **0.8884** | **0.8853** |
| Sign (Laplace) + GLRT | 0.6027 | 0.5764 | — |
| Scalar NN (`k=1`) + LRao（消融） | 0.5848 | 0.5948 | 0.1202 |
| Limiter ($3\sigma$) + GLRT | 0.5520 | 0.5360 | — |
| Gaussian GLRT（无非线性） | 0.5090 | 0.5161 | — |

- **关键发现 1（零重训长度迁移）**：仅在 $N=128$ 纯噪声上训练的同一轻量 CNN，零重训直接迁移至 $N=1024$（SNR 低至 `-34.3 dB`），AUC 提升至 **0.8884**，显著逼近理论最优界 **0.9186**。
- **关键发现 2（时序感受野不可或缺）**：将卷积核从 `k=5` 退化为逐点 `k=1`，$\mathrm{tr}(\mathrm{LFI})/\mathrm{tr}(\mathrm{FI})$ 从 `0.885` 骤降至 `0.120`（AUC 跌至 `0.595`），定量验证“联合时序去相关 + 抑尖峰”不可分割。
- **关键发现 3（白盒可解释性）**：在 IID Cauchy 噪声上仅最大化 LFI 训练，网络自动学出非单调重降映射，与精确解析 Cauchy score $\psi(u) = \frac{2u}{1+u^2}$ 的皮尔逊相关系数高达 **`0.9997`**。

---

## 三、仓库目录结构

```text
.
├── README.md                                  # 项目说明、核心结果与复现指南
├── AGENTS.md                                  # AI 编码助手与 Agent 最高优先级总规范
├── CONTRIBUTING.md                            # 协作与 PR 流程指南
├── requirements.txt                           # Python 依赖清单
├── 2603.01737v1.pdf                           # 论文原文（arXiv:2603.01737v1）
├── LRao弱信号检测论文汇报.pptx                 # 初版汇报稿（只读归档）
├── LRao弱信号检测论文汇报_升级版.pptx          # 升级版 16 页汇报稿（含复现与拓展结果）
├── docs/
│   ├── AI_DEVELOPMENT_GUIDE.md                # AI 开发规范（统计严谨性、可复现性、红线规则）
│   ├── MULTI_AGENT_WORKFLOW.md                # 多 Agent 协作规范（角色边界、隔离与交叉验收）
│   └── GIT_COMMIT_CONVENTIONS.md              # Git 提交与分支规范（Conventional Commits）
├── .github/
│   └── workflows/lint-and-check.yml           # 自动化语法、路径与指标完整性检查
├── 汇报讲稿与答辩指南.md                       # 汇报逐页讲稿与答辩 Q&A 指南
└── simulation/
    ├── reproduce_lrao_cauchy.py               # 复现与拓展仿真主脚本（PyTorch）
    ├── build_upgraded_pptx.py                 # 升级版 PPT 自动化构建脚本
    └── results/
        ├── fig1_cauchy_reproduction.png       # 复现 6 子图（300 DPI）
        ├── fig2_extension_baselines_score.png # 拓展 3 子图（300 DPI）
        └── metrics_summary.json               # 结构化量化指标
```

---

## 四、快速复现指南

```bash
# 1. 安装依赖（CPU 版 PyTorch 即可，普通笔记本数分钟跑完）
pip install -r requirements.txt

# 2. 运行完整复现、基线对比、消融与 score 可视化仿真
python -u simulation/reproduce_lrao_cauchy.py

# 3. 基于原版 PPT 与最新实验图重新构建升级版 16 页汇报文稿
python simulation/build_upgraded_pptx.py
```

---

## 五、工程与协作规范（Governance）

本仓库显式制定了完整的 AI 时代科研工程协作体系，所有人类成员与 AI Agent 均须遵守：

- **AI 开发总入口**：[AGENTS.md](AGENTS.md)
- **AI 开发详细规范**：[docs/AI_DEVELOPMENT_GUIDE.md](docs/AI_DEVELOPMENT_GUIDE.md)
- **多 Agent 协作协议**：[docs/MULTI_AGENT_WORKFLOW.md](docs/MULTI_AGENT_WORKFLOW.md)
- **Git 提交与分支规范**：[docs/GIT_COMMIT_CONVENTIONS.md](docs/GIT_COMMIT_CONVENTIONS.md)
- **贡献与极简推送指南（无需 PR）**：[CONTRIBUTING.md](CONTRIBUTING.md)
