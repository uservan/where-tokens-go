# 概率分析 A/B 阶段报告（prob_v1，2026-12-24）

对应计划：`docs/probability-analysis.md`（3a7308c）。代码：`src/teacher_force.py`、`src/tf_sanity.py`、`src/tf_analysis.py`、`src/tf_figures.py`、`tests/test_tf.py`。
范围：TML 1 vs 5、Dory 1 vs 4；MATH-500 和 GPQA；seed 42；只用 cc_eos 配对（两个深度都答对且正常结束）。SenseNova 和 AIME 暂未纳入。
Δ_t = log p_D(x_t | prompt, x_<t) − log p_1(x_t | prompt, x_<t)，在固定的来源文本 x 上计算。两种来源文本（1 次循环写的、深的模型写的）分开报告。
统计单位：先在每条推理内对 token 取平均，再以题目为单位做聚类 bootstrap（2000 次）。所有表都给出全部题目、发现组、验证组三份结果（按 qid 的 md5 奇偶划分，确定性）。

## A. 审计

| 检查项 | 结果 |
|---|---|
| SGLang 位置约定 | **发现 bug**：返回的第一个目标位置的 logprob 是 None。旧的 TML 答案打分只包含右花括号 `}`（GPQA 的答案只有一个字母），**旧结果作废**。已修复（logprob_start_len = start − 1，并逐个核对返回的 token id），TML 全部重跑，结果在 `exp1/tf_v2`。 |
| 与精确前缀逐位置比对（A3） | 每个后端 5 条推理 × 首/中/尾 3 个位置，与“精确前缀 + 生成 1 个 token”的 logprob 比较：Dory max\|d\| = 0.058（1 次循环）、0.016（4 次循环）；TML v2 max\|d\| = 0.005。属于 bf16 批处理噪声，没有位置错位。 |
| 服务端设置 | 循环次数是固定参数（TML 用 `--inkling2-loop-num-passes`，Dory 用 `n_recurrent_loops`，`recurrent_kv_cache_mode=per_loop`）；没有投机解码，也没有自适应退出；temperature 0。 |
| 分词 | 分段编码（prompt / 推理开头标记 / 推理）与整段编码 100% 一致（v2 记录）。原始生成时的 token id 没有保存，所以严格说是**对重建出的分词序列打分**。 |
| 配对 | 按 (model, dataset, qid, seed, trace_passes, kind, frac) 配对；trace 行两个深度的 ids 完全相同（0 不一致）；ans 行的 k 和答案字符串完全相同（0 不一致）；不完整的答案分数一律拒收（0 条）。 |
| 重复 | TML 0 条；Dory 正向和反向两路重叠 15859 条，按“保留第一条”去重。 |
| 单元测试（A5） | 4 个全部通过：两个 seed 不冲突、缺深度时不配对、不完整答案被拒收、SGLang 错位一位会被检出。 |

**MAXTOK=16000 造成的排除**（按来源深度，括号内为被排除推理的平均长度）：

| 模型 | 数据集 | 来源 | 合格配对 | 因超长排除 | 已打分配对 |
|---|---|---|---|---|---|
| TML | MATH | 1 | 467 | 4（0.9%，22.6k） | 463 |
| TML | MATH | 5 | 467 | 0 | 467 |
| TML | GPQA | 1 | 115 | 13（11.3%，21.6k） | 102 |
| TML | GPQA | 5 | 115 | 0 | 115 |
| Dory | MATH | 1 | 483 | 6（1.2%） | 477 |
| Dory | MATH | 4 | 483 | 4（0.8%） | 479 |
| Dory | GPQA | 1 | 125 | 25（**20%**，21.9k） | 100 |
| Dory | GPQA | 4 | 125 | 16（12.8%） | 109 |

所以 GPQA 的结论只代表较短的推理。与 ThinkARM 标注的对齐：TML 能对上的推理 830 条（9 条句子对不上）；Dory 1126 条（39 条没有标注文档）。

## B1. 概率在哪里变化（`behavior_delta_*.csv`、`boundary_delta_*.csv`、fig1、fig2）

1. **强烈的来源偏好。** 每个深度都更偏好自己写的文本：
   - TML GPQA：在 1 次循环的文本上平均 Δ = −0.075，在 5 次循环的文本上 +0.095；
   - Dory GPQA：−0.057 / +0.071；MATH 方向相同。

   因此不比较带符号的均值大小，改用 |Δ| 和各类步骤的“|Δ| 占比 ÷ token 占比”。
2. **|Δ| 不成比例地集中在 Explore、Analyze、Verify**，在 Read 和 Implement 上偏低。两种来源、两个模型、两个数据集都是这样（fig1）：

   | 模型 | Explore | Analyze | Verify | Read | Implement |
   |---|---|---|---|---|---|
   | TML | 1.6–2.0 | 1.35–1.5 | 1.15–1.4 | 0.55–0.7 | 0.8 |
   | Dory | 1.3–1.37 | 1.22–1.26 | 1.1–1.3 | 0.4–0.5 | 0.8–0.95 |

   结论：两个深度的分歧集中在“探索、分析、检查”上，读题和执行几乎一致。
3. **分歧集中在 episode 开头。** 每个 episode 前 4 个 token 的 |Δ| 比段内其余位置高 0.02–0.16。这在两个模型、两个数据集、两种来源、发现组和验证组上全部为正，几乎都显著。fig2 显示，进入 Explore 或 Verify 的第一个 token 处，|Δ| 出现尖峰，随后几个 token 内回落。
   - 尖峰的方向跟着来源走：在 1 次循环的文本上，深的模型给这个“开头 token”的概率更低；在深的模型的文本上则反过来。
   - 也就是说，分歧发生在“下一步做什么”的决策点上，而不是步骤内部的措辞上。
4. **与匹配对照位置相比**（对照位置按相对位置和 shallow surprisal 匹配，窗口 4 个 token；W=1 和 W=8 也已计算）：
   - **TML，1 次循环来源，进入 Explore**：发现组 −0.075 [−0.116, −0.034]，验证组 −0.077 [−0.134, −0.029]（MATH）；GPQA 验证组 −0.079，发现组 +0.004（不显著）。在 1 次循环写的推理里，5 次循环模型对“开始探索”额外地更不认同。
   - **Dory 没有复现这个 Explore 效应**（约 ±0.01，不显著）。Dory 唯一在两半数据上都稳定的是：在 4 次循环来源上，进入 Monitor 的位置为 −0.013 到 −0.037。
   - 其余组合在两半数据之间不一致，按计划视为探索性结果，不作结论。
5. **被删的步骤和被保留的步骤**（只看 1 次循环来源；同一类型步骤内比较；协变量调整了 log 长度、相对位置和平均 shallow surprisal；按题目聚类 bootstrap）：
   - 被评判模型判为“删除”的段，Δ 比被保留的段更负，也就是深的模型更不认同它们。
   - TML MATH：Plan −0.049/−0.056、Explore −0.051/−0.035、Monitor −0.043/−0.035、Analyze −0.037/−0.023（DeepSeek/GLM，均显著），Verify 约 0。
   - Dory MATH：Explore −0.025/−0.059，Implement −0.016/−0.015，Monitor −0.016/−0.024。
   - GPQA 样本少，主要是 TML 的 Plan 和 Monitor、Dory 的 Implement 和 Explore 显著。
   - 这是观察性结果：对齐覆盖不全（长样本缺失），Dory 的评判一致性也低（κ=.34）。

## B2. 同一段前缀下，深的模型能否更早给出正确答案（`answer_curve_*.csv`、fig3）

目标串是该推理自己的 boxed 答案加上 `}`。

- **TML MATH**：f=0 时差值已有 +0.57（不看推理就有优势）；随着前缀变长，差值单调下降，到 f=1 时约为 0。减去 f=0 的差值后，f=0.5 处约为 0，f=1 处 −0.6。也就是说，**TML 的优势主要是直接作答的能力，而不是随证据积累更快变得确定**。
- **TML GPQA**：各个前缀上差值为 +0.1 到 +0.37，同样大体是一个常数偏移，减去 f=0 后不显著。
- **Dory MATH**：f=0 时 +0.25，之后逐渐降到约 0。
- **Dory GPQA**：f ≤ 0.9 时差值为负（约 −0.1 到 −0.6），f=1 时 +0.7。也就是说，看到部分推理时，深的模型分给正确选项字母的概率更低；看完整条推理后才更确定。这需要 C1 的选项边际差来区分：是对正确选项的把握降低了，还是概率分散到了别的选项上。
- 与 `results/report/force.txt` 的强制作答准确率对照：TML 在 f=0 时深的模型准确率更高（GPQA .35→.45，MATH .30→.38），和这里的 log 概率一致。

## 三张图

- `fig1_behavior_share_{tml,dory}.png`：各类步骤的 |Δ| 占比 ÷ token 占比
- `fig2_boundary_profile_{tml,dory}.png`：进入 Explore / Verify 前后 ±16 个 token 的 Δ
- `fig3_answer_gap_{tml,dory}.png`：答案 log 概率差随前缀比例的变化

## 这些分数不能说明什么

teacher forcing 的 logprob 只衡量“对已经写下的 token 有多认同”。它不能区分：深的模型是换了下一步的计划，还是只是对同样的计划更有或更没有把握，还是更早想停下来。Δ 为正也不代表这个 token 有用。来源偏好会让带符号的比较和“谁写的文本”纠缠在一起。top-20 加剩余质量的熵只是粗略诊断，无法据此重建 KL、JS 散度、top-1 是否翻转，也无法知道未观察到的候选 token 有多少概率。答案曲线衡量的是“在强制作答提示下的准备度”，不是模型自愿停止的倾向。对齐标注是观察性的，并且缺少长样本。以上结论只适用于 seed 42、cc_eos、推理不超过 16k token 的子集。

## 命令

```
TFDIR=tf_v2 bash script/run_tf.sh 0 30720 tml 1     # 以及 tml 5；dory 1/4 写到 exp1/tf（vLLM 路径未受影响），另有 --reverse 反向辅助任务
python src/tf_sanity.py --model {tml|dory} --backend {sglang|vllm} --port P --score-file F --n 5
python src/tf_analysis.py --model tml  --score-dir $EXP/tf_v2 --out outputs/prob_v1
python src/tf_analysis.py --model dory --score-dir $EXP/tf    --out outputs/prob_v1
python src/tf_figures.py --dir outputs/prob_v1 --model {tml|dory}
PYTHONPATH=src python tests/test_tf.py
```
