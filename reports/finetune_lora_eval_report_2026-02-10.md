# LoRA Fine-tuning Evaluation Report (2026-02-10)

## 1) Training completion
- Status: completed successfully.
- Final checkpoint: `lora_checkpoints/checkpoint-288`
- Final adapter: `lora_checkpoints/adapter_model.safetensors`
- Final epoch: `3.0`
- Global steps: `288`

Source: `lora_checkpoints/checkpoint-288/trainer_state.json`

## 2) Training data snapshot
- Dataset file: `data/instruction_tuning_data.json`
- Sample count: `767`
- Avg chars/sample (instruction+input+output): `1565.2`
- Median chars/sample: `1541`
- P90 chars/sample: `2027`

## 3) Training curve summary (from logged steps)
- Loss points: `28`
- Loss: first `2.0140` -> last `1.3496` (min `1.3395`)
- Mean token accuracy: first `0.5780` -> last `0.6854` (max `0.6923`)
- Last-5 avg loss: `1.3593`
- Last-5 avg token accuracy: `0.6858`

Interpretation:
- Training is stable and converged.
- Final stage is near plateau; further epochs may bring limited gains unless data/format is improved.

## 4) Quick generation quality check (8-sample, in-domain, greedy decoding)
Method:
- Randomly sampled 8 records from training data.
- Prompt format matched training template.
- Metric: unigram set overlap P/R/F1 against reference answer (rough heuristic only).

Results:
- Avg precision: `0.4664`
- Avg recall: `0.6151`
- Avg F1: `0.4544`

Observations:
- Model generally captures key fields (e.g., `Materials`, `Products`, some `Efficiency` values).
- Common issues: overly verbose continuation, missing fields in some cases, occasional field mismatch.
- Output sometimes contains trailing `<|end|>` token text.

## 5) Conclusion
- The run is usable as a first LoRA baseline and training completed correctly.
- Current quality is moderate; structured extraction consistency still needs improvement.
- Recommended next step: add a held-out validation split and report exact-match/F1 by field.
