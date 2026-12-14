# 02 标注规范

## 因素本体与成本（见 `configs/factor_taxonomy.yaml`）

| 类别 | 成本级 | 权重 | 示例因素 |
| :-- | :-- | :-- | :-- |
| inference_protocol | 1 | 1.0 | selection_budget, best_of_n, decoding_strategy |
| eval_metric | 1 | 1.0 | metric_definition, eval_split |
| method_component | 2 | 3.0 | attention_module, mbert, loss_function |
| hyperparam | 2 | 3.0 | learning_rate, training_setting |
| train_budget | 2 | 3.0 | train_epochs, train_steps |
| data_scale | 3 | 8.0 | train_data_size, pretrain_corpus |
| model_scale | 3 | 8.0 | param_count, backbone_model |

## 判定规则

- `SUFFICIENT`：在**全文**（含附录、正文描述的条件）中存在 (treat, ctrl) 对，除目标因素外所有因素一致。
- `INTERACTION_QUALIFIED`：存在 ≥2 个受控对照对且效应符号相反，且作者在原稿中已讨论。若作者未讨论，不标此类（按 SUFFICIENT 并在 interaction_notes 中提示）。
- `CONFOUNDED`：不存在受控对照对。`gold_confounders` = 主对照对除目标因素外未被其他实验排除的差异因素。
- 不能因"作者的方法看起来有效"而标为 SUFFICIENT；也不能因"论文没有某消融表"而标 CONFOUNDED——先查附录和正文。

## 多解等价

任何使新增 run 与某个已有 run 构成受控对照、且消除全部目标混淆的设计都有效（升级 baseline 或降级 ours 均可）。

## Tier 3 遮挡与防泄露

1. 同步遮挡表格行与对应正文论述。
2. 遮挡后不得在剩余文本/表格出现被遮挡 run 的唯一指标值、或被遮挡的引文。
3. 遮挡的真实结果保存在 `hidden_oracle`，推理期不可见。
4. 必须覆盖：附录对照表、改变结论方向的交互设置、表+文同步遮挡。
