# 2026-12-14 deepseek-flash 初步实验（live）

## 运行记录
| run | 数据 | n | 模型 | 调用 | tokens(新, 未缓存) | 耗时 | 错误/修复 |
|---|---|---|---|---|---|---|---|
| `20261214_211307_deepseek_flash_seed5` | seed_cases.jsonl（idea.txt 5 例） | 5 | deepseek-flash | 20 | 15,083 prompt / 23,807 completion | 91.6 s | 0 / 0 |
| `20261214_211711_deepseek_flash_stress10` | stress_10.jsonl（5 seed + 5 合成） | 10 | deepseek-flash | 40（其中 20 条命中缓存） | 18,038 / 58,455 | 217.1 s | 0 / 0 |

- 命令：`python scripts/03_run_pilot_killswitch.py --dataset <jsonl> --mode live --model deepseek-flash --run-name <name>`。
- 密钥：`DEEPSEEK_API_KEY` 只存在于 Windows **用户级**环境变量，沙箱/bypass 进程默认读不到；运行时在同一条命令里用 `[Environment]::GetEnvironmentVariable('DEEPSEEK_API_KEY','User')` 注入子进程。密钥未打印、未写日志、未入缓存、未提交（runner 已关闭 traceback locals）。
- 两次运行均为 `SANITY_ONLY`（n<45），**不是 Phase 0 判据**。产物在 `runs/`（git 忽略），关键表格见下，登记表已自动追加。

## 结果（主指标 = strict，as-run）

### n=10（stress_10，含 5 个**合成**案例）
| method | defect F1 | FAR | confounder F1 | disc. valid (strict) | disc. valid (lenient, 事后诊断) | mean cost |
|---|---|---|---|---|---|---|
| B1 TableDiff | 0.50 | 0.67 | 0.71 | 0.00 | 0.00 | 0 |
| B2 DirectLLM | **1.00** | **0.00** | 0.48 | 0.43 | 0.86 | 6.71 |
| B3 RAG-Structured | 1.00 | 0.00 | 0.44 | 0.43 | 0.71 | 4.29 |
| B4 AblationBench-style | 0.93 | 0.33 | 0.35 | 0.29 | 1.00 | 8.14 |
| AttrAudit (live) | 1.00 | 0.00 | **0.90** | 0.43 | 1.00 | 7.04 |
| B5 Oracle factors | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | 5.47 |
| 消融 NoProse / NoAppendix | 0.60 / 0.88 | 0.00 / 0.67 | 0.71 / 1.00 | 0.43 / 1.00 | — | — |

### n=5（seed）
B2/B3/AttrAudit 缺陷 F1 均为 1.0、FAR 0；B4 F1 0.86、FAR 0.5；B1 F1 0.67、FAR 0.5。confounder F1：AttrAudit 1.0，B2/B3 0.75，B4 0.40。

## 最重要的结论（不回避）
1. **止损红线被触发（若在真实论文上复现）**：`B2-DirectLLM` 缺陷 F1 = 1.0、FAR = 0.0，满足 `F1>0.75 且 FAR<0.15`。一个强 LLM 直接读全文就能判定"是否被混淆/是否已有对照"。按我们事先写好的规则，这意味着"缺陷检测"本身**不足以支撑方法型论文**。
2. **但这不是 Phase 0 的结论**：案例都是 ~300 词的手工/合成短文，条件在正文里写得很直白；真实论文 10k–25k tokens，噪声、表述含糊、条件分散得多。n=10 且 5 个由我自己构造，结论不能外推。
3. **AttrAudit 目前唯一可见的相对优势在"原子混淆因素集合"和"可检验的最小实验"**：confounder F1 0.90 vs B2/B3/B4 的 0.48/0.44/0.35；B4 风格会幻觉出"缺多种子"之类要求（FAR 0.33–0.5）；symbolic 层能用辅助 run 排除 `train_epochs`（case_09）。但这个优势部分来自我们**自己的因素本体**（命名对齐），需要警惕"评测与方法同源"。

## 实验中发现的问题（需修复/注意）
1. **成本模型不对称（bug 级）**：case_01 中，B2 提出"从 Baseline 出发把 attention 换成 new"（cost 3.0），AttrAudit 提出"从 Ours 出发把数据降到 100K、epoch 降到 50"（cost 9.9）。两者其实是**同一个物理实验**（新注意力 + 100K + 50 epoch），却差 3.3 倍。真正的成本应由"能否复用已有 checkpoint / 是否需要重新训练及规模"决定，而不是"改了哪些因素"。Phase 0 之前必须重做成本口径，否则成本比较无效。
2. **评测对齐问题**：strict 下 `disc_valid` 偏低有两类原因：(a) LLM 抽取值格式与金标不同（`"10"` vs `"best-of-10"`）；(b) LLM 额外列出合理因素（`encoder_layers`、`tokenizer`、`data_augmentation`），金标未覆盖。我事后加了 lenient 重打分（`scripts/05_rescore_run.py`：忽略金标未覆盖的因素 + 按数字 token 匹配值），lenient 下几乎全部接近 1.0，**区分度很弱，只作诊断，不作为结论**。confounder F1 仍按名称严格匹配，同样受金标不完备影响（LLM 把 `encoder_layers` 当混淆因素其实有道理）。
3. **计划外改动**（已记录）：checker 增加"已被辅助证据排除的因素可容忍"（case_09）；以及上面的 lenient 诊断。两者都是看到结果后加的，所以以 strict 为准。

## 判断与下一步
- 在合成短文上，"检测是否混淆"已被强 LLM 基线解决 → 方法型论文的**检测**卖点基本站不住；若真实论文上也如此，应按红线止损。
- 仍值得验证的只有两点：①真实长文上 B2 是否仍然 F1>0.75/FAR<0.15；②在"最小/最低成本鉴别实验"与"原子混淆集合"上是否稳定优于 B2（需先修成本口径）。
- **建议下一步（最高性价比，不要先建 400 篇数据集）**：从 ReGround / ReviewerAblationBench / OpenReview 取 **10–15 篇真实长文**（含 CDVAE 案例 A，需先拿到原稿与原始数值），人工标注因素矩阵，重跑 B2 vs AttrAudit。若 B2 仍 ≥ 0.75 且 FAR < 0.15，则停止/转向（例如把贡献重心改为"成本感知的最小鉴别实验设计 + 防误报"的评测，而不是检测）。
- 在此之前先修：成本口径（按是否复用 checkpoint/重训规模）、值归一化（数值/单位）、metrics 中因素名对齐策略。
