# CHANGELOG

## 2026-12-16
- 撰写总实验报告 `docs/03_final_experiment_report.md`（按组会口吻整理想法思路、四类数据来源、五轮实验与盲审/跨论文验证设计、全量量化与逐例分析结果、局限与止损建议），同步更新 `README.md` 并推送 GitHub。

## 2026-12-15
- 复核发现"开卷划重点"设定使强 LLM 近满分；新增验证：盲审（`scripts/06_verify_blind_audit.py`：12 篇真实 PDF，Hit@3=5/6、Hit@1=1/6、弃权 0/6）与跨论文基线协议供给扫描（`scripts/07_verify_cross_paper_supply.py`：强命中约 0.25%）。结论与建议见 `2026-12-15_verify_blind_and_crosspaper.md`。

## 2026-12-14
- 初始化仓库：docs（调研/方案/标注规范）、configs、`src/attr_audit` 全部模块、5 个种子案例、4 个 CLI、25 个测试。
- 离线 dry-run 记录于 `experiment_registry.csv`（n=5，sanity only）。
- 详见 `2026-12-14_bootstrap_and_phase0_scaffold.md`。
- 接入 DeepSeek（`deepseek-flash`，`DEEPSEEK_API_KEY`），加固 schema/prompt，新增 `stress_10.jsonl`、`05_rescore_run.py`；完成两次 live 初步实验（n=5、n=10，SANITY_ONLY）。关键发现：B2 直读全文已达 F1=1.0/FAR=0（若在真实长文复现则触发止损）；成本口径存在不对称 bug。详见 `2026-12-14_deepseek_flash_preliminary_experiment.md`。
- 修复成本口径（`core/cost_model.py`，只依赖结果实验 + 可见 run，复用 checkpoint 为 level 1）、值规范化（`canonical_value`）；新增 PDF 解析（`ingestion/pdf_parser.py`，修复附录被并入参考文献的 bug）、arXiv 取文、真实试点（15 主张/12 篇真实 PDF）。真实长文试点：B2 F1 0.80/FAR 0.33（止损未触发），AttrAudit F1 0.67/FAR 0.67（输给 B2，原因：把"处理定义属性"当混淆）。详见 `2026-12-14_real_papers_killswitch_pilot.md`。已推送 GitHub。
