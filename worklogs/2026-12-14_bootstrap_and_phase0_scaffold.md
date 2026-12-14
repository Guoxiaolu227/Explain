# 2026-12-14 Bootstrap & Phase 0 scaffold

## 做了什么
1. 读 `idea.txt`，联网调研最近邻工作（AblationBench / SCOPE / 2611.29467 / ReGround / FLAWS / 2611.17052 / FactReview 等），结论写入 `docs/00_*`。**检索摘要未逐篇核对原文。**
2. 形成执行方案、标注规范（`docs/01_*`、`docs/02_*`）。
3. 实现 `src/attr_audit`：schemas、taxonomy、可辨识性求解器、成本感知规划器、LLM 客户端（磁盘缓存 + mock）、B1–B5 基线、LaTeX 解析、Tier-3 遮挡器（带泄露检查）、评测与止损、run 日志。
4. 手工建模 5 个种子案例（`scripts/00_build_seed_cases.py` → `data/seed_cases/seed_cases.jsonl`）。**数值仅 case_01/case_03 来自 idea.txt，其余为占位，仅验证逻辑。**
5. 测试 25 个全部通过（`python -m pytest -q`，25 passed）。
6. 离线 dry-run：`runs/20261214_205326_seed_sanity_check`（`runs/` 被 git 忽略，结果摘录如下，并已写入 `experiment_registry.csv`）。

## Dry-run 结果（n=5，**sanity only，不是 Phase 0 的 Go/No-Go 依据**）

| method | defect F1 | FAR | confounder F1 | disc. validity | mean cost |
|---|---|---|---|---|---|
| B1-TableDiff | 0.6667 | 0.5 | 0.8571 | 0.0 | 0.0 |
| B5-OracleFactors-Rule | 1.0 | 0.0 | 1.0 | 1.0 | 4.6333 |
| AttrAudit-NoProse | 0.8 | 0.0 | 0.8571 | 0.6667 | 6.45 |
| AttrAudit-NoAppendix | 0.8571 | 0.5 | 1.0 | 1.0 | 4.6333 |

逐案例：B1 抓到 01/04，漏 02（正文隐含 best-of-10），在 05 误报（对照在附录）；B5 全对；NoProse 漏 02；NoAppendix 在 05 误报。

## 如何解读（实事求是）
- B5 = 100% 是**同构循环**：种子案例是按求解器逻辑建模、并给了真值因素矩阵，所以它只证明代码实现正确，**不证明方法有效**。
- 真正的风险（B2 强 LLM 直读、条件抽取错误率）完全未测。这些只有在真实论文 + live 模式下才能回答。
- 当前**不能**说"方案可行"已被验证，只能说"实现就绪，可启动 Phase 0"。

## 已知局限 / 待办
- `mine_candidates`、`ablationbench_loader`、`latex_parser` 仅用合成输入冒烟测试，未在真实数据上验证；ReGround/AblationBench 的真实字段名未核对。
- 因素本体仅 7 类；真实论文中的因素归一化（Stage 1）是最大不确定性。
- 求解器假设各因素取值可字符串比较；数值型"近似相等"（如 100K vs 100,000）未处理。
- pytest 需要 `--basetemp=.pytest_tmp`（沙箱下系统 Temp 无权限），已写入 pyproject。

## 下一步（启动真实 Phase 0）
1. 下载 `UKPLab/emnlp2026-reground` 与 `ai-coscientist/reviewer-ablation-bench` 到 `data/raw/`（需联网，需用户确认）。
2. `python scripts/01_mine_candidates.py --reground ... --ablation ...`，人工挑 45 篇（Tier1 15 / Tier2 15 / Tier3 15），手工标注因素矩阵。
3. 配置 `.env`，`python scripts/03_run_pilot_killswitch.py --dataset <pilot_45.jsonl> --mode live --run-name phase0`。
4. 按 `configs/pilot_experiment.yaml` 阈值做 Go/No-Go，并在 `worklogs/` 记录结论。
