# Where Do the Reasoning Tokens Go?

**Research question.** When a looped transformer writes a shorter chain of thought (CoT), which steps disappear, and what computation takes their place?

**Status.** Research plan. The experiments below have not yet been run.

## Paper goals

[Thinking Machines](https://thinkingmachines.ai/news/inkling-2-mini/) reports shorter traces and fewer signs of backtracking on GPQA Diamond. [Do Loops Count as Reasoning Steps?](https://arxiv.org/abs/2612.25599) compares loop depth and CoT budgets on GSM8K. These observations motivate a paired analysis of the **same question at different depths**.

1. **What changes?** Measure how many tokens go to deriving results, exploring alternatives, correcting errors, and verifying answers as depth increases.
2. **Which computations disappear from the text?** Align solutions to distinguish a shorter explanation of the same calculation, a different solution path, and an omitted intermediate result.
3. **Does the model compute omitted results internally?** On questions with checkable intermediate values, test whether later loops represent those values and whether intervening on them predictably changes downstream answers.

Shorter traces alone cannot establish internalization. A model could make fewer mistakes, check its answer less often, or stop earlier. These explanations can coexist. Token savings also do not imply lower FLOPs.

## Experiment 1 — Collect paired reasoning traces

**Goal.** Reproduce the direction of the reported length effect, check accuracy, and identify specific steps for later interventions. Use existing checkpoints without training. Each loop setting generates its own complete response from the same prompt. One pass means running the recurrent block once.

### 1. Validate the loop settings

| Checkpoint | Passes | What to verify |
| --- | --- | --- |
| [TML-d24-varloop-research](https://huggingface.co/thinkingmachines/TML-d24-varloop-research) | 1, 2, 3, 4, 5 | Use the variable-loop checkpoint. Record the reasoning effort. Post-training used 3 passes. |
| [SenseNova-Loop-9B](https://huggingface.co/sensenova/SenseNova-Loop-9B) | 1, 2, 3, 4 provisional | Set `eval_count` before loading. Check the actual forward calls at each depth. The released default is 2. |
| [NVIDIA Dory-4B](https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory1.0-4B-BF16) | 1, 2, 4 | Set `n_recurrent_loops` and hold the KV cache policy fixed. |

Start with five GSM8K questions across all settings (60 generations). Confirm that a shared layer runs the requested number of times per forward pass, reasoning can be separated from the final answer, and generation terminates normally. Log throughput and peak memory. If a setting fails, diagnose it before scaling up. Report unsupported configurations separately. Reuse valid runs only if the protocol remains unchanged.

### 2. Run the pilot

| Dataset | Sample | Purpose |
| --- | ---: | --- |
| [GSM8K](https://huggingface.co/datasets/openai/gsm8k) | 100 test questions | Trace arithmetic operations and compare with the published GSM8K trend. |
| [MATH-500](https://huggingface.co/datasets/HuggingFaceH4/MATH-500) | 100 test questions | Sample across difficulty levels and inspect alternative solutions. |
| [GPQA Diamond](https://huggingface.co/datasets/Idavidrein/gpqa) | 100 questions | Compare scientific reasoning with the Inkling analysis. Access is gated. |

Freeze dataset revisions and sample IDs using seed 42. Stratify MATH-500 by level. Shuffle GPQA choices once per question and reuse the same order. Start with one generation per question per setting, up to **300 × 12 = 3,600 traces**. This is a pilot, not an exact replication of published scores.

- Use each model's native chat template with reasoning enabled. Use zero-shot prompts requesting a consistently formatted final answer without prescribing reasoning length.
- Within each checkpoint, change only loop count. Start with temperature 0.6, top-p 0.95, seed 42 and a 16,384-token output cap. Fix reasoning effort where supported. Log the resolved settings and any model-specific exceptions.
- Save one record per generation with dataset revision, question ID, prompt hash, choice order, model and tokenizer revisions, inference settings, pass count, seed, raw output, reasoning text, final answer, separate token counts, stop reason and grading result. Keep raw benchmark data and traces out of the public repository.
- Grade GSM8K by normalized numeric answer, MATH-500 by mathematical equivalence, and GPQA by option ID. Audit parsing failures. Report truncation and missing answers separately. Retry heavily truncated comparisons with a higher cap for both depths.

### 3. Analyze the same questions across depths

For each model and dataset, report accuracy, mean and median reasoning tokens, final-answer tokens, and truncation rate. Compare each depth with one pass and with the previous tested depth. Use paired bootstrap intervals over questions.

Report all questions first. Then separate correct → correct, wrong → correct, correct → wrong and wrong → wrong pairs. Also report the number and results of questions answered correctly at every depth. This selected subset helps compare successful paths but can favor easier problems.

**First manual analysis.** Randomly select 20 pairs per model from MATH-500 questions answered correctly at both one pass and the highest validated depth. Include pairs where the deeper trace grew. Blind annotators to depth and randomize display order.

1. Split each trace into spans with one primary function per span. Start with understanding, planning, execution, exploration, correction, verification, repetition and summary. Count each token once.
2. Align spans by mathematical operation or subgoal. Mark retained, merged, omitted, added and replaced steps. Flag changed strategies separately.
3. For each category, compute mean tokens at one pass minus mean tokens at higher depth on the same pairs. Keep negative differences. Check that category differences sum to the total mean saving. Report both event counts and tokens per event.

### 4. Decide what to test next

| Pilot observation | Follow-up test |
| --- | --- |
| Fewer failed approaches or corrections | Provide the same valid plan at both depths and measure whether the length gap shrinks. |
| Less text after the answer first becomes available | Force an answer at successive matched prefixes and compare when accuracy stabilizes. |
| A checkable intermediate result disappears on the same solution path | Vary that result in matched problems and patch hidden states across loops. Test for the predicted answer change against unrelated-state and random controls. |

Before making a mechanism claim, repeat promising comparisons with at least three samples per question and validate the annotation scheme on independently labeled traces. If the length effect disappears after accounting for accuracy or truncation, report that boundary before pursuing hidden-state analysis.
