# 01 执行方案

## 1. 明确舍弃（低 ROI）

| 舍弃项 | 理由 |
| :-- | :-- |
| 微调审稿模型（SFT/DPO/RL） | 耗算力、易过拟合模板、很快被新基座超越；改用模型无关的免训练框架 |
| 多 Agent 辩论/角色扮演 | AblationBench 观察到 CoT 常优于复杂 Agent；idea.txt 也主张先单模型+本地检查器 |
| 代码执行级复现（FactReview 路线） | 工程泥潭、算力不可控，赛道已占 |
| 追求 500+ 自然 rebuttal 推翻案例 | 稀疏，拖垮项目；自然集 80–120 即可 |
| 自研 PDF/OCR 解析 | 复用 ReGround 结构化数据与 arXiv LaTeX |

## 2. 任务形式化

输入：论文全文 + 目标主张 c（目标因素 f_target，指标 y）。
1. 恢复实验运行集合 E，每个 run 是多因素条件向量（方法组件、数据量、训练预算、模型规模、推理/选择预算、评测协议、超参）。
2. 判定：存在除 f_target 外所有因素均一致的对照对 → `SUFFICIENT`；对照对间效应方向相反且作者已讨论 → `INTERACTION_QUALIFIED`；否则 `CONFOUNDED`，并列出未排除的竞争解释。
3. 对 `CONFOUNDED`，给出成本最小、能消除全部未解决混淆的鉴别实验（允许多种等价设计）。

## 3. AttrAudit-Bench 三层数据

| Tier | 规模 | 来源 | 评什么 |
| :-- | :-- | :-- | :-- |
| 1 Natural Confounded | 80–120 | ReGround + ReviewerAblationBench 挖矿 + 人工精审 | 真实隐式混淆、rebuttal 结局 |
| 2 Already-Sufficient | 100–150 | rebuttal 指向原稿已有表/附录的实例 | 误报率 |
| 3 Masked Oracle | 150–200 | arXiv LaTeX，同步遮挡表格行与正文，保留隐藏结果 | 程序可核验的鉴别能力 |

自然集与受控集**分开报告**。

## 4. 方法 AttrAudit（免训练神经符号）

Stage 1 LLM 抽取条件矩阵（带证据锚点）→ Stage 2 确定性可辨识性求解器 → Stage 3 成本感知最小鉴别实验规划。

## 5. 基线与指标

B1 TableDiff；B2 DirectLLM；B3 RAG-Structured；B4 AblationBench-style；B5 Oracle-Factors（给定真值因素矩阵，拆分抽取误差/推理误差）；消融：NoProse、NoAppendix、NoCost。
指标：缺陷 F1、Tier-2 误报率、混淆因子 F1、鉴别有效率、实验数/成本、Tier-3 oracle 对齐率。

## 6. 路线图与止损（14 周）

| 阶段 | 周 | 产出 | 止损 |
| :-- | :-- | :-- | :-- |
| Phase 0 摸底 | 1–2 | 45 篇 pilot；跑 B1/B2/B4 | B1 解决率>65% → 重做抽样；B2 F1>75% 且 Tier-2 FAR<15% → 停止方法论文 |
| Phase 1 数据 | 3–6 | 三层基准 + 50 篇双人标注 | κ≥0.75，无跨层泄露 |
| Phase 2 方法 | 7–10 | AttrAudit + 全基线 ≥3 基座 | 相对最强 prompt 基线 F1 ≥+8~10 或 FAR 相对降 ≥30% |
| Phase 3 分析写作 | 11–14 | 误差分解、人工盲评、初稿 | 目标：COLM 2027 / ARR 2027 / NeurIPS 2027 |
