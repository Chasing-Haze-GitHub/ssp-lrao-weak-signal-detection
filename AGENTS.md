# AGENTS.md

Single source of truth for AI agents working on this repo (Paper: *Detection of weak signals under arbitrary noise distributions*, `arXiv:2603.01737v1`).

## Repo Map
- `simulation/reproduce_lrao_cauchy.py` — AR(3) Cauchy LRao reproduction, 6-detector ROC, `k=1` ablation, IID Cauchy score.
- `simulation/run_extensions.py` — Assumption stress tests & fixes: asymmetric GMM (`bias=False/True`) & non-stationary burst Cauchy (CFAR + AUC).
- `simulation/results/` — `fig1_cauchy_reproduction.png`, `fig2_extension_baselines_score.png`, `fig3_stress_tests_extensions.png`, `metrics_summary.json`, `extension_metrics.json`.
- `simulation/build_upgraded_pptx.py` — Builds `LRao弱信号检测论文汇报_升级版.pptx` (17 slides, Modern Scientific Editorial style) from `simulation/results/` + `simulation/assets/` (extracted paper Figs. 2, 4, 7).
- `2603.01737v1.pdf`, `汇报讲稿与答辩指南.md` — Reference paper & speaker notes.

## AI Dev Rules
1. **Math rigor**: Strictly frequentist (LBLUE / CRLB, never Bayesian); LFI maximization pushes $\mathbf{J} \preceq \mathbf{F}$ up to $\mathbf{F}$ (transformations cannot increase $\mathbf{F}$).
2. **Reproducibility**: Keep `SEED = 42`; never fabricate or hand-edit numbers — all reported metrics must come from `simulation/results/metrics_summary.json`.
3. **No hardcoding / read-only originals**: Never hardcode local paths (`C:\`, `D:\`, `/Users/`); never overwrite `2603.01737v1.pdf` or `LRao弱信号检测论文汇报.pptx`.
4. **Verify before pushing**: Run code/PPT scripts after edits; visually inspect rendered slides if PPT changes.

## Multi-Agent Protocol
- **Single-Writer Ownership**: At most one agent edits a given file at a time:
  - *Sim Agent*: `simulation/reproduce_lrao_cauchy.py`, `simulation/run_extensions.py`, `simulation/results/*`, `requirements.txt`
  - *Slides Agent*: `simulation/build_upgraded_pptx.py`, `*_升级版.pptx`, `汇报讲稿与答辩指南.md`
  - *Coordinator / QA*: `AGENTS.md`, `README.md`, independent verification & git push
- **Data Contract**: Downstream agents read `metrics_summary.json` and PNGs directly; handoff notes state only: changed files, verify command/status, key metrics.

## Git & Direct Push (No PR)
Push directly to `main` after rebasing (never `force push`):
```bash
git pull --rebase origin main
git add <files>
git commit -m "<type>(<scope>): <imperative summary>"
git push origin main
```
- `type`: `feat | fix | docs | refactor | chore`
- `scope`: `sim | results | slides | repo | ci`

## Verify Commands
```bash
python -m py_compile simulation/reproduce_lrao_cauchy.py simulation/run_extensions.py simulation/build_upgraded_pptx.py
python -u simulation/reproduce_lrao_cauchy.py   # core reproduction
python -u simulation/run_extensions.py          # stress-test extensions
python simulation/build_upgraded_pptx.py        # rebuild 17-slide PPTX
```
