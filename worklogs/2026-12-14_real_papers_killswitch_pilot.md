# 2026-12-14 真实长文 kill-switch 试点（15 个主张 / 12 篇真实 PDF，deepseek-flash）

> 状态：**试点（n=15），不是 Phase 0 的正式 Go/No-Go**（需 ≥45）。金标由 AI 标注，**未经人工核验**。

## 1. 数据（真实论文）
- 来源：CDVAE、Adapt-and-Adjust 的 OpenReview 稿（`references/pdf`）；其余 10 篇为 ReviewerAblationBench（ICLR 评审）中的论文，经 **arXiv 官方 API** 取 v1 PDF（OpenReview `/pdf/<hash>.pdf` 与 notes API 返回 403，未尝试绕过）。ReGround 只含评审/回复，不含论文原文，仅用于候选统计（3656 篇；关键词命中：confound 503 / ablation 969 / fair_comparison 257 / budget 243，均为**候选**，含假阳性）。
- 15 个主张（`data/benchmark/real_pilot_manifest.json`，全文 PDF 在 git 忽略的 `data/processed/`）：6 CONFOUNDED、7 SUFFICIENT、2 INTERACTION_QUALIFIED；其中 nopose / rodimus / evfsam 三篇各出一个"被混淆的主张"和一个"受控的主张"。
- 金标流程：4 个只读子 agent 读论文全文+ICLR 评审，给出带**逐字引文**的标注；CDVAE 与 A&A 由我自己核对。所有引文已机器验证确实出现在解析后的 PDF 文本中（`quote_verified` 全 True）。**单标注者、AI 标注、置信度 medium（r04 为 low）**；arXiv v1 可能已修复评审指出的问题，故部分案例按"论文文本本身"标注而非按评审标注。
- 渲染：去掉参考文献、**保留附录**（修复了一个解析 bug：附录曾被并入 REFERENCES 而被整段丢弃；断言 latent_bo 的 TextFlow 附录、nopose 的 Table 6 附录、A&A 的 Table 2 均保留后才开跑）。单篇 36K–84K 字符。
- 未做/放弃：真实 PDF 上的 Tier-3 遮挡（表格是行内文本，遮挡器需要结构化行）；B1 表格差分与 B5 oracle（无解析表格/无金标矩阵）；llm_ideas（94 页）、vimoe（标注为 UNCLEAR）。

## 2. 结果（run `20261214_233321_deepseek_flash_real15`，0 报错，2 次 JSON 修复）
调用 60 次，prompt 85.1 万 / completion 85.1 万 tokens，累计延迟 3086 s。

| 方法 | TP | FP | FN | TN | 缺陷 F1 | FAR（95% Wilson CI） | 三分类准确率 |
|---|---|---|---|---|---|---|---|
| B2 直读全文 | 6 | 3 | 0 | 6 | **0.80** | **0.33**（0.12–0.65） | 0.80 |
| B3 检索+结构化 | 5 | 4 | 1 | 5 | 0.67 | 0.44（0.19–0.73） | 0.53 |
| B4 AblationBench 式 | 6 | 8 | 0 | 1 | 0.60 | 0.89（0.56–0.98） | 0.47 |
| AttrAudit（live） | 6 | 6 | 0 | 3 | 0.67 | 0.67（0.35–0.88） | 0.60 |
| 参照：永远判 CONFOUNDED | 6 | 9 | 0 | 0 | 0.57 | 1.00 | — |

去掉低置信度的 r04 后结论不变（B2 F1 0.77，AttrAudit 0.63）。成对检验（同一篇论文的"被混淆主张 vs 受控主张"是否都判对）：B2 2/3，B3 2/3，AttrAudit 1/3，B4 0/3。
`confounder F1`、`discriminative validity`、`cost` 在真实集上**不可用**：金标因素名是自由文本、没有因素矩阵、成本模型缺少已有 run 信息 —— 不要引用这些数字。

## 3. 结论（先说最重要的）
1. **止损红线（B2 F1>0.75 且 FAR<0.15）在真实长文上没有触发**：B2 召回 6/6，但 FAR=0.33（3/9 个无缺陷主张被误报：r08、r12、r13）。这与合成短文上的"F1=1、FAR=0"形成对比——**真实长文确实更难**，说明之前"直读全文已解决"的担心被过度解读了。但 n=9 个负例，FAR 的置信区间 0.12–0.65 与 0.15 仍有重叠，**样本太小，不能说 B2 "不够好"，只能说"没证明它够好"**。
2. **我们的方法 AttrAudit 目前没有优势，反而比 B2 差**（F1 0.67 vs 0.80，FAR 0.67 vs 0.33，成对一致性 1/3 vs 2/3）。它只比"永远判有缺陷"的平凡基线高 0.10 F1。**这是本试点最重要的负面证据：现有实现不能支撑论文主张。**
3. 原因（已核查 Stage-1 抽取结果）：求解器要求"除目标因素外所有因素完全一致"，而 Stage-1 会抽出**由处理本身决定的描述性因素**并把它们当作混淆：r15 抽出 `camera_pose_input`（pose-free vs pose-required 本就是处理的定义）、r14 抽出 `fusion_layer_range`、r10 抽出 `adapter_parameter_count/adapter_type`。于是受控对照对（同骨干/同数据/同超参）被误判为混淆。另一类误差是 LLM 抽取值格式不一致与过度枚举因素（每个 run 20+ 个因素）。
4. 这些是**可修的设计缺陷**（例如：区分"处理定义的属性/中介变量"与"外生混淆"，让抽取只列可独立干预的因素），但**不能在这同一批 15 例上调参后再报告结果**（会过拟合）。修完必须在新论文上重测。
5. 评审式 B4 在这批真实论文上 FAR=0.89，基本是"见论文就要求补实验"——与 idea.txt 里"普通 AI 审稿人提一堆看似合理的消融意见"的动机一致，这是对"防误报"这个问题存在性的一个弱支持。

## 4. 局限（必须随结果一起报告）
- n=15（6 正例/9 负例），3 篇论文重复使用；标注为单人 AI 标注、arXiv v1 非投稿版；部分负例（r08 westofn 的 INTERACTION_QUALIFIED、r12 whatdoyousee）本身有争议，B2 的"误报"可能部分是标注分歧。
- 同一份 deepseek-flash 同时做被测系统与（子 agent 的）标注辅助之外，标注模型与被测模型家族未隔离，存在偏置风险。
- 单次运行、温度 0、无重复；没有跑 GPT/Claude 等强模型。

## 5. 建议（Go / Pivot / Stop）
- **不建议现在 Stop**：真实长文上 B2 并不饱和（FAR 0.33），"防误报 + 精确归因"仍有空间。
- **也不建议按现状 Go**：AttrAudit 现版本输给直读基线。
- **Pivot 方向（需在新数据上验证）**：① 修"处理定义属性 vs 外生混淆"的区分与抽取范围，再测；② 评测重心放在"防误报 + 受控主张/被混淆主张成对判别"（本试点最有区分度的指标），而非单纯缺陷检测；③ 扩到 ≥45 篇、≥2 个标注者、换一个独立强模型做被测系统与标注，再按 `configs/pilot_experiment.yaml` 做正式 Phase 0。
