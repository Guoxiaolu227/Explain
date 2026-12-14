# AttrAudit

**问题**：AI 审稿人能否发现"实验结果无法支持作者归因"的缺陷（混淆因素），并提出真正能区分竞争解释的最小实验？

**可行性结论（≤500 字版本见 `docs/00_research_survey_and_feasibility.md`）**：有条件可行，必须先通过 Phase 0 止损验证；若表格差分或强 LLM 直接解决绝大多数问题，立即停止。

## 目录

```
idea.txt                原始想法（不修改）
docs/                   调研、执行方案、标注规范
configs/                因素本体、模型、Phase 0 阈值
data/seed_cases/        5 个手工建模的种子案例（仅用于代码逻辑验证，非实验证据）
src/attr_audit/         schemas / core(求解器+规划器) / baselines / ingestion / evaluation / llm
scripts/                01 挖矿 02 遮挡 03 Phase0 04 评估导出
tests/                  单元与端到端测试
worklogs/               CHANGELOG、实验登记表、每次工作记录（留痕）
runs/                   每次运行产物（git 忽略，摘要记入 worklogs）
```

## 快速开始（Windows PowerShell）

```powershell
python -m pytest -v
python scripts/03_run_pilot_killswitch.py --dataset data/seed_cases/seed_cases.jsonl --mode dry-run --run-name seed_sanity_check
python scripts/04_evaluate_and_export.py --run-dir runs/<最新目录>
```

Live 模式需复制 `.env.example` 为 `.env` 并填写 `OPENAI_API_KEY`。

## Phase 0 止损阈值（configs/pilot_experiment.yaml）

- B1-TableDiff 解决率 > 0.65 → 重做样本选择。
- B2-DirectLLM 缺陷 F1 > 0.75 且 Tier-2 误报率 < 0.15 → 停止方法型论文。
- 样本数 < 45 的运行一律标记为 sanity dry-run，不构成 Go/No-Go 依据。

## 留痕规范

每次工作：写一份 `worklogs/<date>_<topic>.md`，更新 `worklogs/CHANGELOG.md`，实验运行自动追加 `worklogs/experiment_registry.csv`，并 git commit。
