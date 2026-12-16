# AI 辅助实验归因审计研究总实验报告

> 报告日期：2026-12-16 ｜ 原始想法：[idea.txt](file:///d:/NJUST/Explain/idea.txt) ｜ 仓库：`AttrAudit`（`pytest` 38 个测试全部通过）

## 组会 30 秒速览

- 本项目围绕 [idea.txt](file:///d:/NJUST/Explain/idea.txt) 提出的“实验归因缺陷与鉴别性实验设计”，完成了文献定位、神经符号原型实现、5 轮递进实验（离线 1 轮 + DeepSeek live 4 轮）以及 9,566 篇真实评审语料扫描。
- 在“给定具体主张、目标因素和对比对象”的真实长文试点（15 个主张 / 12 篇完整 PDF）上，`deepseek-flash` 直读基线 `B2-DirectLLM` 跑出 0.80 缺陷 F1 与 0.33 误报率（9/15 中的 3 条误报经逐条复核均能从原文找到依据），说明该任务设定本质上是“开卷划重点”，模型实际表现接近 14–15 / 15，留给方法创新的空间接近于零。
- 原型方法 `AttrAudit` 在上述 15 例真实长文试点上仅得 0.67 缺陷 F1、0.67 误报率，表现不如 `B2-DirectLLM`，主因是 Stage 1 把“定义处理方法本身的属性”抽成了外生混淆因子。
- 在去掉一切提示的真实长文盲审（12 篇 PDF，最多输出 3 条）上，`deepseek-flash` 在 6 篇已知被混淆论文上取得 `Hit@3 = 5/6`、`Hit@1 = 1/6`，但在全部 12 篇上均拒绝弃权（`has_major_attribution_flaw = True`），且真实论文缺乏低成本的“零缺陷对照”标注。
- 在 9,566 篇 ICLR 与 ACL/EMNLP/NAACL/COLING 评审语料的本地正则扫描中，跨论文基线协议不一致问题的强命中仅 24 篇（约 0.25%），存在真实的多文档工具调用空间但自然样本供给较窄。
- 综合上述证据（限定在 `n=12/15`、`deepseek-flash` 单模型单次 `temperature=0.0` 运行与 AI 单人标注条件下），当前建议停止“单篇论文实验归因缺陷检测”方法型研究；仅在对跨论文基线协议审计做完 20 条人工精确率核验与检索 Agent 原型验证后再决定是否继续，否则止损退出整条研究线。

---

## 一、想法思路

### 1.1 原问题从哪里来

[idea.txt](file:///d:/NJUST/Explain/idea.txt) 关注的不是论文里数字算错、公式写错或实验没跑，而是“指标确实变好了，但原稿实验能否支持作者给出的原因解释”。研究者在对比论文实验时，常碰到多个实验条件同时变化的情形。此时指标提升可能源自作者宣称的模块，也可能源自数据量、训练步数、参数规模或推理采样预算等混淆因素。

[idea.txt](file:///d:/NJUST/Explain/idea.txt) 给出了三个逐步逼近真实审稿场景的锚点案例：

- **教学玩具例**：作者把“新注意力模块”、训练数据（100K → 200K）和训练轮数（50 → 100）一起改动，Accuracy 从 82.1 升到 86.7；这对应 H1（新注意力起作用）、H2（数据更多）和 H3（训练更久）三个竞争解释，需补一条“原始注意力 + 200K + 100 轮”的对照才能分开。
- **真实案例 A（CDVAE，[OpenReview 原稿 ipUXLgc7Tr 第 9 页](https://openreview.net/references/pdf?id=ipUXLgc7Tr#page=9) Sec 5.3 / Table 3）**：作者对比 CDVAE 与 `Cond-DFC-VAE` 时没有拉齐候选选择预算（CDVAE 用属性预测器 10 选 1，对照只采样 1 次），而[真实审稿意见](https://openreview.net/forum?id=03RLpj-tc_&noteId=6Y_n_lgwgNo)促成作者把对照也改成 10 选 1 并回复两者成功率“相近”；这里需保留限定条件，“相近”只是定性回复而无原始数值，且单案不足以推定总体样本供给。
- **真实案例 B（Adapt-and-Adjust，[OpenReview 原稿 O4Lhg3V8n- 第 7 页 Table 2](https://openreview.net/references/pdf?id=O4Lhg3V8n-#page=7)）**：作者加入 `mBERT` 在 `MT` 下使 CER 从 17.9 升到 18.1（变差 0.2）、在 `BS` 下从 17.9 降到 17.8（改善 0.1），并已经在原稿主动讨论该交互条件；因此该例属于已有对照支持的样本，不能判成归因缺陷，专门用于测试误报率。

### 1.2 先看已有工作做了什么，再看本项目想补哪里

立项初期，团队以 2025–2026 年公开文献做了一次横向检索，详细梳理见 [00_research_survey_and_feasibility.md](file:///d:/NJUST/Explain/docs/00_research_survey_and_feasibility.md)。**这里必须预先声明一条限定条件：下表对相关文献的描述源自 2026-12-14 的联网检索摘要，团队尚未逐篇核对原文，若后续撰写正式论文相关工作部分，必须人工逐条核对 arXiv 编号与具体数字。**

| 相关工作 | 编号 / 出处 | 原作者做了什么 | 本项目当时想新增哪里 |
| :-- | :-- | :-- | :-- |
| `AblationBench` | `arXiv:2507.08038` | 构建 AuthorAblation（83 篇）与 ReviewerAblation（350 篇，ICLR 2023–25；开发集 50 篇中 41 篇作者采纳建议），用 LM judge 匹配审稿人提出的缺失消融 | 不只匹配审稿人说过的消融项；建立多因素矩阵与竞争解释，惩罚“原稿已有对照”的误报，并比较鉴别实验成本 |
| `SCOPE` | `arXiv:2608.03501` | 构建 300 篇论文的从零实验设计基准，提出从方法描述生成完整实验方案的 `OptED` | 处理写作前实验规划；本项目做写作后的已有实验归因审计 |
| `Beyond Accuracy` | `arXiv:2611.29467` | 在闭世界动力学模型辨识中做假设驱动的鉴别实验规划 | 仿真物理动力学环境；本项目审计真实机器学习论文 |
| `ReGround` | EMNLP 2026 / `arXiv:2609.11460` | 利用 rebuttal 把审稿人质疑对齐到原稿表格、图表和文本证据 | 作为数据挖掘源，而非提出新指标或新任务 |
| `FLAWS` / `Auditing AI Peer Reviewers` | `arXiv:2511.21843` / `2611.17052` | 人工注入会令结论失效的客观错误（后者含 357 个错误），评测审稿系统定位错误的能力 | 注入型客观错误中常出现数字/推论错误；本任务关注数值全真、仅因对比设置不齐导致的归因问题 |
| `FactReview` | `arXiv:2604.04074` | 运行作者开源代码库，完成代码执行级别的主张核验 | 代码复现依赖开源代码与 GPU；无法识别“代码能跑通但基线预算/数据本就不公平”的问题 |
| `CLAIM-BENCH` / `SoundnessBench` | `2506.08235` / `2605.30329` | 分别评估科研主张与论文证据间推理、立项阶段方法合理性 | 均未把审稿意见形式化为“混淆识别 + 原文对照核查 + 最小实验”的闭环 |
| `PaperAudit-Bench` / `DeepReviewer 2.0` | 2025–2026 | 分别聚焦错误审计与端到端审稿 | 缺乏面向因果归因的“已有对照防误报”与“多解等价鉴别成本”建模 |

### 1.3 事前砍掉的低 ROI 路线与止损机制

为了避免在投入数月工程后才发现方向无法发表，团队在 [01_execution_plan.md](file:///d:/NJUST/Explain/docs/01_execution_plan.md) 中事前砍掉了 5 条算力/工程投入大但发论文回报率低的路线：

- **舍弃微调审稿模型（SFT / DPO / RL）**：微调容易过拟合固定审稿话术且很快被下一代基座模型追平，改为设计不依赖训练的神经符号流水线。
- **舍弃多 Agent 辩论与角色扮演**：`AblationBench` 调研摘要反映直接推理常优于复杂角色对话，且 [idea.txt](file:///d:/NJUST/Explain/idea.txt) 主张先用单模型配合本地条件检查器，因此先把结构做轻。
- **舍弃代码执行级复现**：运行作者代码仓库工程障碍高、算力消耗不可控，且 `FactReview` 已经占据该赛道。
- **舍弃硬凑 500+ 自然 rebuttal 推翻案例**：自然样本天然稀缺，硬拉规模会拖垮人力成本，按原计划自然集控制在 80–120 篇即可。
- **舍弃自研 PDF / OCR 解析栈**：优先复用现成的 `ReGround`、`ReviewerAblationBench` 与标准 PDF/LaTeX 解析工具，不把工时花在版面识别基础设施上。

团队同时在 [configs/pilot_experiment.yaml](file:///d:/NJUST/Explain/configs/pilot_experiment.yaml) 中预先写死两条 **Phase 0 止损红线**（正式判定要求样本量 `min_pilot_size >= 45`）：

- **红线 1（防“表格差分伪命题”）**：若简单规则基线 `B1-TableDiff` 的缺陷 F1 / 解决率超过 `0.65`，说明所选样例过于表面，必须重新抽样或停下重设计。
- **红线 2（防“强 LLM 直读已包打天下”）**：若直接读取全文的基线 `B2-DirectLLM` 缺陷 F1 超过 `0.75`，同时其在已有对照样本上的误报率（Tier-2 FAR）低于 `0.15`，则立即停止方法型论文投入。

### 1.4 思路中途的转折（为什么加做验证 A 与验证 B）

执行过程中，方案经历了两次关键校准。第一次校准发生在真实长文试点（n=15）之后：团队人工逐条复核 `B2-DirectLLM` 看似错判的 3 个负例（`r08`、`r12`、`r13`），发现 `B2-DirectLLM` 的质疑几乎全部在原文表格与文字中有准确依据；换言之，只要像原设计那样把“具体主张文本 + 目标因素名 + 对照双方”喂给模型，就等于替模型完成了“开卷划重点”，廉价的 `deepseek-flash` 也几乎拿到满分，后续做结构化求解与搜索没有实际提分空间。

针对这一发现，团队在 2026-12-15 追加了两项专门验证任务设定的实验（记录于 [2026-12-15_verify_blind_and_crosspaper.md](file:///d:/NJUST/Explain/worklogs/2026-12-15_verify_blind_and_crosspaper.md)）：

- **验证 A（去掉主张提示做盲审）**：只给模型单篇完整 PDF 正文与附录（去掉参考文献），不提供任何主张、目标因素或表号提示，测试它自己能否找出致命混淆、把真正关键的缺陷排在第一位，以及在对照本就受控的论文上能否克制弃权。
- **验证 B（把所需证据移出单篇 PDF）**：转向检查“论文宣称超越某基线，但从原论文抄来的数值/协议不一致，或重跑基线却调低/改换了原设置”这类**跨论文基线协议问题**，统计其在 9,566 篇真实评审中的实际供给密度。

---

## 二、数据来源

### 2.1 四组数据资产总览

在整个探索周期中，仓库共使用或生成了 4 组数据资产，各自边界与用途严格分开：

| 数据资产 | 仓库路径 | 样本规模 | 获取方式与许可/范围 | 在研究中的定位 |
| :-- | :-- | :-- | :-- | :-- |
| 手工种子集 | [seed_cases.jsonl](file:///d:/NJUST/Explain/data/seed_cases/seed_cases.jsonl) | 5 条 | 根据 [idea.txt](file:///d:/NJUST/Explain/idea.txt) 手工构造（~300 词短文） | 仅做代码与符号求解器逻辑冒烟测试，不作实验结论依据 |
| 合成压力集 | [stress_10.jsonl](file:///d:/NJUST/Explain/data/seed_cases/stress_10.jsonl) | 10 条 | 上述 5 条 + 团队新写 5 条合成硬例（~300 词短文） | 压力测试推理链、成本模型口径与遮挡逻辑，不外推真实长文 |
| 真实长文试点集 | [real_pilot_manifest.json](file:///d:/NJUST/Explain/data/benchmark/real_pilot_manifest.json)（原始 PDF 位于本地 git 忽略目录） | 15 个主张 / 12 篇 PDF | 2 篇 OpenReview `references/pdf` + 10 篇 `ReviewerAblationBench` 经 arXiv 官方 API 下载的 v1 PDF | 核心真实长文摸底（Run 4 与 Run 5 盲审）；目前仅为 n=15 试点、AI 单人标注 |
| 大规模评审语料 | 本地 git 忽略：`ablation_bench/full.parquet` + `reground/reground.json` | 9,566 篇（ICLR 5,910 + ACL 系 3,656） | HF `ai-coscientist/reviewer-ablation-bench` + GitHub `UKPLab/emnlp2026-reground`（49 MB） | 仅用于评审文本关键词与跨论文协议问题供给扫描（不含 ACL 系论文全文） |

### 2.2 合成种子与压力测试集（n=5 / n=10）

团队首先通过 `scripts/00_build_seed_cases.py` 建出 5 个种子案例（`seed_cases.jsonl`）：`case_01_toy_attention`（玩具注意力与数据/轮数三因素耦合）、`case_02_cdvae_selection_budget`（CDVAE 正文隐藏 10 选 1）、`case_03_adapt_adjust_full`（Adapt-and-Adjust 完整交互设置）、`case_04_adapt_adjust_masked`（遮挡 BS 行后的 Tier-3 案例）和 `case_05_appendix_sufficient`（正文缺对照但附录补足）。其中只有 `case_01` 和 `case_03` 的数字直接抄自 [idea.txt](file:///d:/NJUST/Explain/idea.txt)，其余数值是验证求解流程的占位值。

随后团队通过 `scripts/00b_build_stress_cases.py` 追加 5 个合成压力案例构成 `stress_10.jsonl`：`case_06_hidden_param_scale`（隐藏参数规模差异）、`case_07_prose_data_scale`（正文中藏训练数据差异）、`case_08_appendix_control_buried`（深埋在附录里的受控对照）、`case_09_partial_aux_elimination`（辅助实验排除掉 `train_epochs` 后仍残留 `selection_budget` 混淆）以及 `case_10_multi_confound_cost_hetero`（多混淆共存下测试最低成本策略偏好 level-1 协议调整而非 level-3 重训）。因为全套短文每例仅约 300 词且条件表述直白，团队在工作日志中明确规定这 10 条结果**不能外推到真实论文长度和噪声环境**。

### 2.3 真实长文试点集（15 个主张 / 12 篇真实 PDF）

获取真实论文时，团队先尝试下载 `ReviewerAblationBench` `dev.parquet`（50 篇）中附带的 `openreview.net/pdf/<hash>.pdf` 链接及 notes API，两者均返回 HTTP 403；遵守准则不绕过访问限制后，团队改写 `scripts/00f_fetch_arxiv_candidates.py`（每次请求间隔 3 秒），从官方公开 arXiv API 检索入围候选论文的 `v1` PDF。最终 13 篇候选中 `modality_alignment` 未在 arXiv 查到，余下 12 篇下载成功；入组筛选时，又因为 `llm_ideas`（`arXiv:2409.04109v1`）多达 94 页、`vimoe`（`arXiv:2410.15732v1`，13 页）经子 Agent 阅读后标注为 `UNCLEAR` 而跳过这两篇，再与来自 OpenReview `references/pdf` 的 `cdvae` 和 `adapt_and_adjust` 合并，形成 **12 篇完整 PDF、共 15 个实验主张**的真实长文试点集。

下表列出 [real_pilot_manifest.json](file:///d:/NJUST/Explain/data/benchmark/real_pilot_manifest.json) 中全部 15 个试点主张的出处、文本规模、金标与成对设置（其中 `nopose`、`rodimus`、`evfsam` 三篇同论文各提供一个被混淆主张和一个受控主张，用来直接检验方法是否会误伤同一篇论文里的合理消融）：

| case_id | 论文与编号 | 页数 | 去参考文献字符数 | 金标状态 | 标注置信度 | 成对设计 |
| :-- | :-- | --: | --: | :-- | :-- | :-- |
| `r01_cdvae_propopt` | CDVAE（OpenReview `ipUXLgc7Tr`） | 16 | 47,499 | `CONFOUNDED` | medium | — |
| `r02_dt_framedrop` | DeFog / DT（`arXiv:2303.03391v1`） | 20 | 56,438 | `CONFOUNDED` | medium | — |
| `r03_skill_safe_rl` | SSkP（`arXiv:2505.01619v1`） | 11 | 38,652 | `CONFOUNDED` | medium | — |
| `r04_nopose_vs_mvsplat` | NoPoSplat（`arXiv:2410.24207v1`） | 21 | 53,648 | `CONFOUNDED` | **low** | 与 `r15` 同文 |
| `r05_rodimus_scale` | Rodimus\*（`arXiv:2410.06577v1`） | 29 | 80,083 | `CONFOUNDED` | medium | 与 `r13` 同文 |
| `r06_evfsam_tab2` | EVF-SAM（`arXiv:2406.20076v1`） | 9 | 37,777 | `CONFOUNDED` | medium | 与 `r14` 同文 |
| `r07_adapt_adjust_mbert` | Adapt-and-Adjust（OpenReview `O4Lhg3V8n-`） | 15 | 34,924 | `INTERACTION_QUALIFIED` | medium | — |
| `r08_westofn` | AEPO vs West-of-N（`arXiv:2405.13541v1`） | 28 | 51,802 | `INTERACTION_QUALIFIED` | medium | — |
| `r09_pooling` | Pooling & Attention（`arXiv:2409.02727v1`） | 16 | 46,998 | `SUFFICIENT` | medium | — |
| `r10_adapters` | Adapters + Adv Training（`arXiv:2210.04886v1`） | 18 | 50,290 | `SUFFICIENT` | medium | — |
| `r11_latent_bo` | SeqFlow / NF-BO（`arXiv:2504.14889v1`） | 23 | 54,223 | `SUFFICIENT` | medium | — |
| `r12_whatdoyousee` | What Do You See?（`arXiv:2405.15668v1`） | 17 | 49,774 | `SUFFICIENT` | medium | — |
| `r13_rodimus_ctrl` | Rodimus\*（`arXiv:2410.06577v1`） | 29 | 80,083 | `SUFFICIENT` | medium | 与 `r05` 同文 |
| `r14_evfsam_fusion` | EVF-SAM（`arXiv:2406.20076v1`） | 9 | 37,777 | `SUFFICIENT` | medium | 与 `r06` 同文 |
| `r15_nopose_space` | NoPoSplat（`arXiv:2410.24207v1`） | 21 | 53,648 | `SUFFICIENT` | medium | 与 `r04` 同文 |

阅读和理解这批真实长文的结果时，必须保留四项数据条件：

- **标注主体单一**：15 个金标主要由 4 个只读子 Agent 对照论文全文与 ICLR 评审生成（`cdvae` 与 `adapt_and_adjust` 由主控核对），属于**未经多人类专家交叉复核的 AI 单人标注**，且子 Agent 同属同一基础模型家族，存在模型族偏好风险。
- **引文校验通过但不等同语义共识**：每条 `evidence_quotes` 均经程序做空白归一化匹配校验（`quote_verified` 全为 `True`），这说明引文确实出自解析文本，但不消除像 `r08_westofn` 或 `r12_whatdoyousee` 这样的归因边界分歧。
- **arXiv v1 与审稿投稿版存在时间差**：部分 arXiv `v1` 预印本已纳入 ICLR rebuttal 期间的增补或修改，因此团队按“当前解析到的 PDF 文本本身是否受控”而非仅仅照抄旧审稿批评来定金标（例如 `r11_latent_bo` 虽有审稿人批整体基线混淆，但附录 K Tables 4–5 专门给出了 SeqFlow vs TextFlow 消融，故标为 `SUFFICIENT`）。
- **未在真实 PDF 上制作 Tier-3 受控遮挡**：PyMuPDF 从 PDF 抽出的表格属于行内纯文本，尚未对齐成可同步删行的结构化 LaTeX 表格，因此真实试点暂未覆盖隐藏结果的实验设计验证。

### 2.4 大规模本地评审语料（9,566 篇）

在验证 B 和候选线索排查中，团队本地扫描了两组已下载评审数据：一组是 `ReviewerAblationBench` 的 `full.parquet`，按 `paper_title` 去重后含 **5,910** 篇 ICLR 2023–2025 论文评审文本；另一组是 `ReGround` 的 `reground.json`（49 MB，实际结构为 `venue -> paper_hash -> review_hash -> {review, rebuttal, aligned}` 的嵌套字典），覆盖 EMNLP24、NAACL25、ACL25、COLING25 和 EMNLP25 共 **3,656** 篇论文。

团队在本地扫描时区分了两种统计口径：一是在 `scripts/01_mine_candidates.py` 中对 `ReGround` 做的宽松关键词预筛，得到 `confound` 命中 503 篇、`ablation` 969 篇、`fair_comparison` 257 篇、`budget` 243 篇（对应 Tier-1/Tier-2 粗候选分别生成 931 / 361 条，这些是含大量假阳性的宽候选池，与 [idea.txt](file:///d:/NJUST/Explain/idea.txt) 中用“初步词表”扫出的 244 / 24 / 79 篇口径不同）；二是验证 B 使用的 5 条专门瞄准“跨论文基线数字与协议差异”的精确正则（详见 3.3 节）。

---

## 三、实验设计

### 3.1 五轮递进实验总览

所有在线实验均通过 OpenAI 兼容接口调用 `deepseek-flash`（`https://api.deepseek.com`，`temperature=0.0`，开启磁盘请求缓存，凭据仅从 Windows 用户级环境变量 `DEEPSEEK_API_KEY` 注入运行子进程而不打印、不落盘）。5 轮实验与 1 次本地语料扫描的运行记录如下（前 4 轮由 `worklogs/experiment_registry.csv` 自动登记）：

| 阶段 / Run ID | 数据与规模 | 评测方法 / 模式 | LLM 调用（缓存） | 新增 Token（prompt / completion） | 累计耗时 / 报错与 JSON 修复 | 核心目标 |
| :-- | :-- | :-- | --: | --: | --: | :-- |
| **Run 1 离线冒烟** `20261214_205326_seed_sanity_check` | `seed_cases.jsonl`（n=5，~300 词短文） | B1、B5 与 NoProse/NoAppendix（dry-run 无网络调用） | 0 | 0 | 本地毫秒级 / 0 报错 | 验证 schema、求解器、规划器和评测管线闭合 |
| **Run 2 种子实测** `20261214_211307_deepseek_flash_seed5` | `seed_cases.jsonl`（n=5） | 全基线 B1–B5 + AttrAudit + 消融（live） | 20（0） | 15,083 / 23,807 | 91.6 s / 0 报错 / 0 修复 | 首次用真实模型跑通全部方法 |
| **Run 3 合成压力** `20261214_211711_deepseek_flash_stress10` | `stress_10.jsonl`（n=10，含 5 条新合成硬例） | 全基线 B1–B5 + AttrAudit + 消融（live） | 40（20） | 18,038 / 58,455 | 217.1 s / 0 报错 / 0 修复 | 在隐藏条件与多混淆短文上试探 `B2` 与成本模型 |
| **Run 4 真实给主张** `20261214_233321_deepseek_flash_real15` | `real_pilot.jsonl`（15 主张 / 12 篇 PDF，36K–84K 字符） | B2、B3、B4、AttrAudit（live；给定主张与目标因素） | 60（0） | 850,950 / 850,750 | 3,086.4 s / 0 报错 / 2 修复 | 在完整真实 PDF（去参考文献、保附录）上检验真实难度 |
| **Run 5 验证 A 盲审** `20261215_144120_blind_audit_real12` | 12 篇去重真实 PDF | `06_verify_blind_audit.py`（零主张提示，Top-3 上限） | 12（0） | 184,817 / 195,483 | 1,399.0 s（wall 1,401.5 s）/ 0 / 0 | 去掉“划重点”，测盲审召回、排序（Hit@1/3）与弃权 |
| **验证 B 供给扫描** `07_verify_cross_paper_supply.py` | 9,566 篇评审（ICLR 5,910 + ReGround 3,656） | 本地 5 条跨论文基线协议正则 + 人工抽读 | 0 | 0 | 本地数秒 | 估算“基线数值/协议跨论文不一致”的自然供给密度 |

### 3.2 方法与基线设定

实验涉及 5 条基线与 1 套原型方法 `AttrAudit`：

- **`B1-TableDiff`（纯表格差分）**：只比较结构化表格各行之间的因素字段，故意盲视正文与附录文字，用来验证任务是否会退化为简单表格比对。
- **`B2-DirectLLM`（全文直读）**：把渲染后的论文文本（合成集含表格+正文+附录；真实集为去参考文献、保留附录的 PDF 全文）连同具体主张 `claim`、目标因素 `target_factor`、对比双方及 7 类因素本体规范直接交给 `deepseek-flash`，一次返回状态分类、混淆因子和最小对照建议。
- **`B3-RAGStructured`（检索+结构化）**：先按目标因素和关键词从论文段落中检索高相关片段，再让 LLM 在检索上下文上输出结构化判别结果。
- **`B4-AblationBenchStyle`（审稿式消融检查）**：模仿常见 AI 审稿人视角直接追问可能缺少的消融实验，用于对照观察一般性审稿提示在已有受控对照上的误报水平。
- **`B5-OracleFactors-Rule`（真值因素规则上限）**：直接跳过抽取，把人工给出的真值因素矩阵送入符号求解器与规划器，用来拆分“信息抽取误差”和“逻辑推理误差”（因真实长文无预设因素矩阵，Run 4 跳过 `B1` 与 `B5`）。
- **`AttrAudit`（免训练神经符号三阶段原型）**：Stage 1 由 LLM 从全文抽取全部实验运行记录 `runs` 及 7 类因素条件（含 `author_discusses_interaction` 标记），由代码对齐成条件矩阵；Stage 2 由确定性可辨识性求解器判定 `SUFFICIENT` / `INTERACTION_QUALIFIED` / `CONFOUNDED` 并给出未被辅助对照排除的混淆集合；Stage 3 由成本感知规划器按成本层级（推理/评测改动 level 1 权重 1.0，单次重训/架构/预算 level 2 权重 3.0，数据规模/模型规模重训 level 3 权重 8.0）寻找消除全部混淆的最小实验集合。`NoProse` 和 `NoAppendix` 在此框架上分别遮蔽正文与附录。

### 3.3 指标定义与适用边界

四类实验评测分别采用严格契合数据性质的指标，不把合成集的可用指标强行套用到缺乏金标结构的真实集上：

- **合成集（Run 1–3）**：报告缺陷二分类 F1（把 `CONFOUNDED` 视为正例，把 `SUFFICIENT` 和 `INTERACTION_QUALIFIED` 合并为负例）、Tier-2 误报率（FAR）、混淆因子名称 F1、严格 `discriminative_validity`（要求推荐实验既能在成本和可行性下构造受控对照，又能对齐金标消除全部竞争因素）以及平均成本分。Run 3 后团队额外写了诊断脚本 `05_rescore_run.py` 做事后 `lenient` 打分（忽略金标未列出的合理因素并对数字 token 宽松匹配），但因区分度极弱（几乎全员近 1.0），在工作日志中被明确降格为**仅作错误分析诊断，不作主结论**。
- **真实长文给主张试点（Run 4）**：报告缺陷 F1、FAR 及 95% Wilson 置信区间、三分类准确率、3 篇同论文正负双主张的成对一致性，以及“永远预测 `CONFOUNDED`”的平凡基线（在本集 6 正 9 负下得 F1 = 0.571、FAR = 1.00）。因为真实试点金标的混淆因子是自由文本且缺乏结构化全因素矩阵与可计算成本的已有 run 矩阵，日志明确规定**不在真实试点上引用 `confounder F1`、`discriminative_validity` 和 `mean_cost_score`**。
- **盲审（验证 A）**：只检查两部分指标——6 篇已知存在归因缺陷论文上的 **Hit@1** 与 **Hit@3**（由单一研究者对照此前金标做宽松语义核对），以及全 12 篇论文上输出 `has_major_attribution_flaw = False` 的**弃权率**。
- **跨论文供给扫描（验证 B）**：在 5,910 篇 ICLR 评审和 3,656 篇 ReGround 评审上用 5 条正则匹配（3 条核心模式 `copied_numbers`、`cited_protocol_diff`、`reported_mismatch`，加 2 条辅助模式 `rerun_baseline`、`baseline_setup_missing`），把“命中至少 1 条核心模式且总命中模式数 ≥ 2 类”定义为强命中，并随机抽取排在前面的 9–10 条命中片段人工核对是否为真问题。

### 3.4 实验期间查出并修复的关键工程与评测 Bug

1. **修复成本模型不对称 Bug（`cost_model.py`）**：Run 2/3 检查 `case_01` 输出时发现一个严重计分漏洞——`B2` 建议“从 Baseline 出发替换成新注意力模块”得成本 `3.0`，而 `AttrAudit` 建议“从 Ours 出发把数据降到 100K、epoch 降到 50”得成本 `9.9`，两者指向完全同一个物理实验，成本却相差 3.3 倍。团队随后重写 `estimate_experiment_cost`，规定成本严格由“目标实验自身的因素配置”加上“相对可见已有 run 能否复用已训练 checkpoint”共同决定；修改后重新计算 `case_01` 两种表述得到一致的 `(6.0, level 2)`，CDVAE 类纯推理/采样预算重跑记为 `(1.0, level 1)`，并在 `tests/test_cost_model.py` 补测通过（全仓 `pytest` 增至 38 个测试全通过）。
2. **修复 PDF 解析丢弃整段附录的 Bug（`pdf_parser.py`）**：准备真实长文试点前检查抽提文本时，团队发现多篇 PDF 的附录完全缺失。根因是 PyMuPDF 把 `"A\nMORE IMPLEMENTATION DETAILS"` 这类双行附录标题拆行，且 `"A\nALGORITHM DETAILS"` 命中了原章节过滤前缀，导致附录连同 `REFERENCES` 一起被尾部截断。修复双行标题识别并新增 `_CAPTION_RE` 后，团队在 Run 4 开跑前对全批文本跑了硬断言，确认 `latent_bo` 的 `TextFlow` 附录、`nopose` 的 `Table 6` 附录以及 `adapt_and_adjust` 的 `Table 2` 均已完整保留。
3. **修复防标签泄露与 JSON 解析稳定性**：在正式 live 实验前，团队把 Stage 1 抽取提示词改为先输出 `ExtractedRunsPayload(runs, author_discusses_interaction)` 再由代码装配并对齐矩阵，避免把金标的交互状态字段泄入输入 prompt；同时在 `CachedOpenAIClient` 中加入宽松类型校验和 1 次自动 JSON 修复重试（Run 4 中触发并成功修复 2 次格式异常，全过程保持 0 运行崩溃）。

---

## 四、实验结果 & 分析

### 4.1 合成短文结果（Run 1–3，n=5 / n=10）

在 Run 1（离线 dry-run，`seed_cases.jsonl` n=5）中，`B1-TableDiff` 缺陷 F1 仅为 `0.6667`、FAR 为 `0.50`（漏掉正文里叙述 `best-of-10` 的 CDVAE `case_02`，并在附录有对照的 `case_05` 上误报）；`B5-OracleFactors-Rule` 得分 `1.0`，但这属于同构循环（样本按求解器建模），仅证明代码通路正常；`AttrAudit-NoProse`（F1 `0.80`）漏掉正文隐藏因素，`AttrAudit-NoAppendix`（F1 `0.8571`，FAR `0.50`）在附录对照案例上误报。

接入 `deepseek-flash` 后，Run 2（n=5 `seed_cases.jsonl`）与 Run 3（n=10 `stress_10.jsonl`）给出了完整的基线对照数据。下表列出 `stress_10.jsonl`（n=10，含 5 条种子 + 5 条合成压力病例）的主结果（Run 2 的 n=5 结果与之一致：`B2`/`B3`/`AttrAudit` 缺陷 F1 均为 `1.00`、FAR `0.00`，`B4` 缺陷 F1 `0.8571`、FAR `0.50`）：

| 方法 | 缺陷 F1 | Tier-2 FAR | 混淆因子 F1 | 鉴别达标率 (`strict`) | 事后诊断 (`lenient`，不作主结论) | 平均成本分 |
| :-- | --: | --: | --: | --: | --: | --: |
| `B1-TableDiff` | 0.5000 | 0.6667 | 0.7143 | 0.0000 | 0.0000 | 0.00 |
| `B2-DirectLLM` | **1.0000** | **0.0000** | 0.4762 | 0.4286 | 0.8571 | 6.71 |
| `B3-RAGStructured` | 1.0000 | 0.0000 | 0.4444 | 0.4286 | 0.7143 | 4.29 |
| `B4-AblationBenchStyle` | 0.9333 | 0.3333 | 0.3478 | 0.2857 | 1.0000 | 8.14 |
| `AttrAudit (live)` | 1.0000 | 0.0000 | **0.9000** | 0.4286 | 1.0000 | 7.04 |
| `B5-OracleFactors-Rule` | 1.0000 | 0.0000 | 1.0000 | 1.0000 | — | 5.47 |
| 消融 `NoProse` / `NoAppendix` | 0.6000 / 0.8750 | 0.0000 / 0.6667 | 0.7143 / 1.0000 | 0.4286 / 1.0000 | — | 7.03 / 5.47 |

Run 2/3 实验观察到三项核心现象：

- **单纯表格差分解决不了隐含条件**：`B1-TableDiff` 在 `stress_10` 上缺陷 F1 跌至 `0.5000`、FAR 为 `0.6667`，漏掉了全部 4 条依赖正文文字条件的自然风格样例（`case_02`、`case_06`、`case_07`、`case_09`），`AttrAudit-NoProse` 也只得 `0.6000` F1，支持了“问题不能简化为表格行对比”的前提假设。
- **审稿风格基线容易空提泛泛意见**：`B4-AblationBenchStyle` 在 `case_03`（`Adapt-and-Adjust` 作者已讨论交互效应）上仍判定 `CONFOUNDED` 并捏造“需要多种子设置（`seed_protocol`）”要求，使它在 n=5 上 FAR 达到 `0.50`、在 n=10 上 FAR 为 `0.3333`。
- **`B2-DirectLLM` 在短文上第一次拉响止损警报**：`B2-DirectLLM` 在 `stress_10` 上拿到 `1.0000` 缺陷 F1 与 `0.0000` FAR，已经跨过了 `configs/pilot_experiment.yaml` 的止损条件（`F1 > 0.75` 且 `FAR < 0.15`）。但因为这批短文每条只有约 300 词且关键因素叙述集中，团队决定必须推进到完整真实 PDF 长文再下判断；同时需说明 `AttrAudit` 唯一领先的混淆因子 F1（`0.9000` vs `B2` `0.4762`）部分沾了与金标共享同一 7 类因素词汇表的光。

### 4.2 真实长文给主张结果（Run 4，15 个主张 / 12 篇 PDF）

在 12 篇去参考文献、保附录的真实完整 PDF（15 个主张：6 `CONFOUNDED`、7 `SUFFICIENT`、2 `INTERACTION_QUALIFIED`）上，各方法表现如下（`20261214_233321_deepseek_flash_real15`）：

| 方法 | TP / FP / FN / TN | 缺陷 F1 | FAR（95% Wilson CI） | 三分类准确率 | 同论文成对一致性（3 对） |
| :-- | :--: | --: | --: | --: | --: |
| **`B2-DirectLLM`（全文直读）** | 6 / 3 / 0 / 6 | **0.8000** | **0.3333**（0.1206–0.6458） | **0.8000** | **2 / 3** |
| `B3-RAGStructured` | 5 / 4 / 1 / 5 | 0.6667 | 0.4444（0.1888–0.7333） | 0.5333 | 2 / 3 |
| `B4-AblationBenchStyle` | 6 / 8 / 0 / 1 | 0.6000 | 0.8889（0.5650–0.9801） | 0.4667 | 0 / 3 |
| **`AttrAudit (live)`** | 6 / 6 / 0 / 3 | 0.6667 | 0.6667（0.3542–0.8794） | 0.6000 | 1 / 3 |
| 平凡参照（全部判 `CONFOUNDED`） | 6 / 9 / 0 / 0 | 0.5714 | 1.0000 | — | 0 / 3 |

从统计表面看，若剔除低置信度的 `r04_nopose_vs_mvsplat` 做敏感性检验，结论排序仍不变：`B2` 缺陷 F1 为 `0.7692`，`AttrAudit` 为 `0.6250`；`B4` 几乎逢文就提消融要求（FAR `0.8889`，9 个非缺陷里误报 8 个），这说明普通审稿话术确实存在滥提要求问题。

**然而，表面统计掩盖了两项更关键的观察结果，直接否定了最初“真实长文还没饱和、只需要把 AttrAudit 修好就能赢”的初步判断。**

**第一项发现：团队逐条复核 `B2-DirectLLM` 的全部 3 个“误报”（`r08`、`r12`、`r13`），确认模型找出了真实文献里站得住脚的争议或真混淆。** 调取 `runs/20261214_233321_deepseek_flash_real15/predictions.jsonl` 的原始推理文本显示：

在 `r08_westofn` 上，AI 初始金标依据“We do not claim that AEPO outperforms WoN in every situation”将案例标为 `INTERACTION_QUALIFIED`，但 `B2-DirectLLM` 判为 `CONFOUNDED`。模型给出的证据符合原文与真实 ICLR 审稿质疑：在固定总标注预算 `2|D|` 下，`WoN` 被迫只能用 `|D|/2`、`|D|/4` 或 `|D|/64` 条训练指令而 `AEPO` 用全量 `|D|` 条指令，导致“指令数量（`data_scale`）”与“选择策略（`inference_protocol`）”共变，而且在指令数对齐且不限标注预算时 `WoN N=128` 反而反超 `AEPO`。这属于标注边界本身存在争议，而不是模型幻觉。

在 `r12_whatdoyousee` 上，AI 初始金标误标为 `SUFFICIENT`，而 `B2-DirectLLM` 判为 `CONFOUNDED` 并抓住了真实遗漏。模型准确点出 Table 2 在 ImageNet 上对比 CLIP ViT-L/14（`65.1`）与 `Ours (combined)`（`73.4`）时，Ours 使用了融合 50 条 Gemini Pro 类别描述的组合类别特征，CLIP 基线却只用 `"A photo of {class_label}"` 单模板，且 Table 2 缺少相同组合类别特征下的纯图像特征（`IF`-only）基线。

在 `r13_rodimus_ctrl` 上，初始金标依据“from scratch with the same configuration”判为 `SUFFICIENT`，但 `B2-DirectLLM` 判为 `CONFOUNDED`。模型同时定位了 Table 2（同参数/同 token/同分词器的 `Rodimus†` vs `Mamba2†`）与附录 Table 11（Rodimus 内部门控消融），指出两个模型除 `DDTS` 外还改变了模块架构与隐藏状态扩展维度（`state_size`），且 Table 11 未在同等架构/状态维度下对比 Mamba2。这是一条有具体表号定位、逻辑严谨的严格学术质疑。

将这 3 条复核结果合并来看，在“把具体主张、目标因素和对比对象直接交给模型”的设定下，廉价模型 `deepseek-flash` 的实际表现达到了约 **14–15 / 15**。真实长文之所以一开始显得还有提升空间，本质原因不是模型能力不够，而是**开卷划重点**把任务最难的发现环节替模型做了。

**第二项发现：神经符号方法 `AttrAudit` 在真实长文上输给直读基线 `B2`（F1 `0.6667` vs `0.8000`，FAR `0.6667` vs `0.3333`，成对一致性 `1/3` vs `2/3`），只比永远判有缺陷高出 `0.0953` F1。** 排查 Stage 1 抽出的结构化运行记录后，团队确认报错来自一个结构性瓶颈：

- Stage 1 抽取模块从长篇 PDF 中每次列出二十多个字段时，会把**定义处理方案本身的内禀属性**也当成独立外生变量。
- Stage 2 符号求解器严格要求除 `target_factor` 外其余全部因素严格相等，因而直接把受控对照错判成被混淆，典型例子包括 `r15_nopose_space`（错标 `camera_pose_input`）、`r14_evfsam_fusion`（错标 `fusion_layer_range`）和 `r10_adapters`（错标 `adapter_parameter_count` 与 `adapter_type`）。

从方法论上看，虽然可以通过区分“处理定义属性/中介变量”与“可独立干预的外生混淆”去修补 Stage 1，但既然强 LLM 直读在给定主张下已经几乎拿满分数，修补一个更复杂的多阶段抽取+求解器去追平甚至试图微弱超越直读基线，在发论文层面已经失去意义。

### 4.3 验证 A：真实长文盲审结果（Run 5，12 篇 PDF，零提示 Top-3）

去掉“开卷划重点”之后，[06_verify_blind_audit.py](file:///d:/NJUST/Explain/scripts/06_verify_blind_audit.py) 对 12 篇去重真实 PDF 运行了全盲审计：不告知主张、目标因素或表格，只要求 `deepseek-flash` 从全文与附录里自己找最重要且正文/附录均未控制的实验归因问题（最多输出 3 条，按严重程度排序）。下表列出 6 篇已知被混淆论文的检索命中情况（由研究者本人对照原金标做宽松判定）：

| 已知存在归因缺陷的论文 | 盲审命中位次 | 实际输出内容与说明 |
| :-- | :--: | :-- |
| `rodimus` | **Top-1（#1）** | 直接在 #1 指出 Table 2 训练语料/token 数（500B/1T vs 300B Pile）/参数量/分词器不一致 |
| `nopose` | Top-3（#2） | #2 指出表 3 与附录 Table 6 中 `MASt3R` 预训练权重差异；#1 另外抢先指出了 Sec 3.5 评测时使用 GT 目标图对齐位姿的真实问题 |
| `cdvae` | Top-3（#3） | #3 明确指出 Sec 5.3 / Table 3 属性优化中的 `best_of_n` / `selection_budget` 问题，并同时指出了用同一预测器筛选与评测的问题 |
| `skill_safe_rl` | Top-3（#3） | #3 指出 SSkP 每步通过 `H=10` 技能抽象与 `N_s=512, N_p=6` 风险规划消耗了动作级基线没有的规划算力，与金标吻合 |
| `evfsam` | Top-3（#3） | #3 指出 Table 2 `LISA` 数值借用以及仅用 RC 训练与多数据集混合训练的数据混合偏差 |
| `dt_framedrop` | **未命中** | 输出聚焦在 ODT 骨干容量与微调步数（#1/#2）及训练掩码调度（#3），未将“在线 `TD3`/`RLRD` 可交互环境 vs 离线 `DeFog`”排进前三 |

结合另 6 篇非缺陷对照组论文的输出，盲审实验观察到四项结果：

- **盲审 Top-3 召回已经偏高**：在 6 篇已知被混淆论文上，模型取得了 `Hit@3 = 5/6`（83.3%）。
- **盲审核心短板在严重度排序**：`Hit@1` 只有 `1/6`（16.7%），模型找得出真问题，但常把同篇里的另一个疑点排到 #1 或 #2（例如 `cdvae` 把 `best_of_n` 排在 #3）。
- **模型弃权率为零**：尽管提示词允许在核心主张受控或作者已作交互说明时弃权，**12/12** 篇全被判存在重大缺陷，对照组 6 篇各自输出 2–3 条“major/critical”缺陷（既有 `adapt_and_adjust` 解码器结构变化这类合理点，也有 `latent_bo` 把基线 `TextFlow` 参数量 54M 多于自家 `SeqFlow` 31M 判为对 `SeqFlow` 不利的混淆这类牵强点）。
- **盲审缺少低成本的客观评估金标**：真实论文几乎篇篇能找出若干未对齐细节，难以定义干净的零缺陷负例，若改做排序或弃权评估只能依赖高成本且一致性偏低的人工逐条裁决。

### 4.4 验证 B：跨论文基线协议问题供给扫描（9,566 篇本地评审）

针对盲审和开卷都只涉及单篇 PDF、强 LLM 能通读覆盖的问题，团队运行 [07_verify_cross_paper_supply.py](file:///d:/NJUST/Explain/scripts/07_verify_cross_paper_supply.py)，在本地 5,910 篇 ICLR 评审与 3,656 篇 ReGround（EMNLP/NAACL/ACL/COLING）评审上扫描“引用/复现基线时与基线原论文数值或协议不一致”的证据供给：

| 匹配模式 | 类别定位 | ICLR 命中篇数（占 5,910 篇比例） | ReGround 命中篇数（占 3,656 篇比例） |
| :-- | :-- | --: | --: |
| `copied_numbers` | 核心模式 | 25（0.42%） | 12（0.33%） |
| `cited_protocol_diff` | 核心模式 | 32（0.54%） | 6（0.16%） |
| `reported_mismatch` | 核心模式 | 65（1.10%） | 14（0.38%） |
| `rerun_baseline` | 辅助模式 | 101（1.71%） | 23（0.63%） |
| `baseline_setup_missing` | 辅助模式 | 85（1.44%） | 32（0.88%） |
| **强命中（核心 ≥1 类且总命中 ≥2 类）** | **综合强信号** | **19（0.32%）** | **5（0.14%）** |

人工抽读 [cross_paper_supply.json](file:///d:/NJUST/Explain/data/processed/cross_paper_supply.json) 中排在前面的 9–10 条强命中片段后，得出三项真实判断：

- **强命中片段精确率高且无法只靠单篇 PDF 解决**：抽读样本几乎都是实打实的跨论文偏差，如 `NRC++` 原文 `88.1` vs 投稿 `87.8`、`Diffusion-TS` Stocks 原文 `0.067` vs 投稿 `0.1869`（Sines `0.006` vs `0.326`）、以及 `MAPPO`、`CDS`/`RODE`、`GROVER`、`Cobra`/`VL-Mamba`、`ProbTree`/`BeamAggR` 和 `BitFit`（`44.5%` 低于 50% 随机且违背原文）；核验这类问题必须外部检索被引基线原论文表格与设置，这构成了它相比单篇路线唯一真实的 Agent 工具调用空间。
- **自然样本供给极其狭窄**：合并强命中只有 **24 / 9,566 ≈ 0.25%**（放宽到任一核心模式约 **2%–3%**、数百篇量级），再扣除 ReGround 无全文以及 ICLR OpenReview HTTP 403 无法直接取稿的论文，能在 arXiv 同时找回投稿与被引基线 PDF 的可核验自然样本大概率只有**几十篇量级**。
- **问题内核已偏离原初设想**：跨论文偏差本质上是“基线复现与引用数值保真度检查”（更靠近 `FactReview` 等核验类工作），离 [idea.txt](file:///d:/NJUST/Explain/idea.txt) 关注的“同一消融框架下鉴别竞争因果解释”已经明显偏离。

### 4.5 全部局限与最终科研建议（带成立条件）

汇报和引述本项目所有数据时，必须把下面 6 条实验局限一并保留：

- **样本规模未到原定门限**：真实长文试点只有 `n=15`（12 篇 PDF，6 正例 / 9 负例），低于 [configs/pilot_experiment.yaml](file:///d:/NJUST/Explain/configs/pilot_experiment.yaml) 设定的 `min_pilot_size=45`，95% Wilson 置信区间依然较宽（`B2` FAR 0.1206–0.6458）。
- **单一模型、单次运行**：所有 live 实验只跑过 `deepseek-flash` 一个模型、在 `temperature=0.0` 下单次执行，没有交叉检验 GPT/Claude 或更大推理模型在排序和弃权上的表现（不过一个定位为轻量 flash 级别的模型在给主张设定下已接近 14–15/15、盲审 Hit@3=5/6，说明更大模型大概率只会把单篇归因压得更饱和）。
- **标注来源单薄且存在同源风险**：Run 4 金标为 AI 单人生成、仅做过引文原文存在性机检，未经多人类领域专家独立复核；被测 `deepseek-flash` 与担任标注助手的子 Agent 来自相近能力层级/生态，不排除隐性偏好耦合。
- **arXiv v1 与投稿版差异**：因 OpenReview 403 阻断而改取 arXiv `v1` 预印本，部分论文已吸收评审修改意见，故真实集的归因状态有时与旧审稿意见不一致。
- **验证 A 命中由研究者单人宽松判定**：盲审的 `Hit@3 = 5/6` 由本实验执行方人工对照旧金标判定，未对对照组输出逐条查全全文验证其所有控诉的真伪。
- **验证 B 未测召回率且调研文献未核对原文**：5 条正则偏向高精度、低召回；1.2 节的竞品文献数字全部来自 2026-12-14 联网检索摘要，尚未人工打开每篇 PDF 逐字复核。

团队基于已有全部实验证据，面向“实事求是发出有价值的 AI 评审研究论文”这一目标，给出以下三条带成立条件的建议：

- **建议 1（立即执行）：停止“单篇论文实验归因缺陷检测”方法型研究。** 在 `deepseek-flash` 给主张即约 14–15/15、盲审也达 `Hit@3=5/6` 的前提下，再投入工时修 `AttrAudit` 去追平 `B2-DirectLLM` 的性价比过低。
- **建议 2（立即执行）：不把盲审直接做成方法型论文。** 盲审暴露出的排序偏弱（`Hit@1=1/6`）与零弃权（`12/12`）缺乏低成本客观金标，更适合作为短期实证分析发现，不足以独立撑起方法型顶会工作。
- **建议 3（可选两天低成本预检）：对“跨论文基线协议审计”先抽检 20 篇与试跑检索 Agent，不达标即整线止损。** 先人工核验 20 条命中样本的精确率与 arXiv 双边全文可得率，并实测检索 Agent 取回被引基线原论文表格数值的稳定性；若自然可得样本 < 50 篇或自动定位成功率过低，应立即终止“实验归因”整条线，改选“给开卷提示也不饱和、且存在可程序核验金标”的新课题。
