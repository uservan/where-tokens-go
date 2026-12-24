# 阶段性结果（2026-12-24）

核心问题：同一个循环模型，循环次数多（深）时推理文本更短、准确率更高。**少写的 token 去哪了？**

- 模型：TML（1–5 次循环）、Dory（1/2/4）、SenseNova（1/2；SenseNova 只训练过 2 次循环，它的 1 次循环设置本身是坏的）
- 数据：GSM8K、MATH500、GPQA、AIME 24+25、OlympiadBench、MMLU-Pro（子集）
- 生成协议：temperature 0.6，top_p 0.95，上限 32k 推理 token，seed 42（AIME 用 8 个 seed）；按 (qid, seed) 配对，置信区间按题目聚类做 bootstrap
- `cc_eos`：两个深度都答对、并且都正常结束的配对

## 1. 长度与准确率（`report/step3*.txt`，`summary/*/summary.csv`）
TML 和 Dory 在 6 个数据集上的 cc_eos 长度缩短全部显著，题越难省得越多（AIME/GPQA 约 1.7k–3k token）。
在“1 次循环错、多次循环对”的配对里，多次循环的推理反而长很多，所以在难的数据集上，“全部配对”的平均节省会被抵消。

## 2. 步骤标注 / episode（`report/episodes_v2_stats.txt`）
按 ThinkARM 的 8 类标签切分推理，由 3 个 LLM 标注模型（DeepSeek-V4.1-Flash、GLM-5.3-Flash、Qwen3.6-35B-A3B）多数投票。
多循环下 **episode 数量减少，但每个 episode 的长度基本不变**：省 token 靠的是整段不写，而不是每步写得更简洁。

## 3. 答案首次出现（`report/answer_first.txt`）
正确答案在推理中第一次出现之前和之后的文本都变短：找答案更快，答完之后的检查也更少。

## 4. 强制作答（`report/force.txt`）
把推理截到比例 f 处，直接让模型作答。**同一段文本交给深的模型，它更早稳定答对**：
- Dory AIME 早 429 token，OlympiadBench 早 378 token
- TML GPQA 早 507 token，OlympiadBench 早 180 token
- 在 f=0（一点推理都不看）时，深的模型直接答对的比例也更高

## 5. 共享前缀续写（`report/cont.jsonl`）
同一段前缀（25% 或 50%）分别交给两个深度续写，深的模型后面仍然写得更短、更准：
- TML：AIME 节省 1.2–1.8k，GPQA 1.0–1.7k，MATH 0.24–0.44k
- Dory：AIME 0.6–1.0k；GPQA 和 MATH 只在 f=0.25 处显著
- 节省不只来自“开头的计划”，而是分布在整个执行过程中；Dory 的节省更集中在前半段

## 6. 逐步对齐（`report/align.txt`，`report/align_agreement.txt`）
用 DeepSeek 和 GLM 两个评判模型，判断浅推理的每一步在深推理里是保留、压缩、合并、删除还是替换：
- 解题策略基本不变（same_strategy 93–100%）
- TML 删得最多的是 Explore（0.43–0.51）、Verify（0.41–0.53）、Monitor；Read 只删 0.07–0.13
- Dory 很少删，主要靠压缩和合并；SenseNova 几乎删光 Explore 和 Monitor
- 被删部分里很少有后面要用的中间结果（每对 0.02–0.24 个）
- 两个评判模型在“是否删除”上的一致性：TML κ=.73，SenseNova κ=.76，Dory κ=.34（Dory 的差异细微，结论偏弱）
- 覆盖不全：DeepSeek 1274/1347，GLM 1144/1347；缺的主要是长样本

## 总体解释
多循环不改变解题思路，主要少写的是显式的探索和自我检查。这部分计算很可能被移进了循环内部，所以看同样的文字，深的模型更早确定答案。

## 进行中
- Teacher-forced token 概率（`src/teacher_force.py`）：同一段文本在两个深度下的逐 token 概率、熵，以及答案概率随前缀长度的变化；然后找概率差最大的位置
- Hidden state / patching 分析（Q3）
