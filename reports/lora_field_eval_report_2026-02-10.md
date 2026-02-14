# LoRA Field-Level Evaluation Report (2026-02-10)

## Setup
- Model: `TinyLlama/TinyLlama-1.1B-Chat-v1.0` + LoRA adapter `lora_checkpoints`
- Data: `data/instruction_tuning_data.json`
- Split: random hold-out validation (`val_ratio=0.2`, `seed=42`)
- Validation size: `154`
- Decoding: greedy (`do_sample=False`)

Raw result file: `reports/lora_field_eval_2026-02-10.json`

## Field Metrics
### Materials
- Precision (micro): `0.6250`
- Recall (micro): `0.5569`
- F1 (micro): `0.5890`
- F1 (macro): `0.7006`
- Exact match rate: `0.3247`

### Products
- Precision (micro): `0.2199`
- Recall (micro): `0.3379`
- F1 (micro): `0.2664`
- F1 (macro): `0.2140`
- Exact match rate: `0.0065`

### Efficiency
- Precision (micro): `0.1983`
- Recall (micro): `0.2518`
- F1 (micro): `0.2219`
- F1 (macro): `0.2237`
- Exact match rate: `0.0000`

## Interpretation
- `Materials` extraction is currently the strongest part and has reached a usable baseline.
- `Products` and `Efficiency` lag significantly, mostly due to verbose generation and value-format mismatch.
- Current model tends to over-generate long explanatory text, which hurts structured-field exactness.

## Recommended Next Changes
1. Switch target format to strict JSON (fixed keys only) and retrain.
2. Add output-length constraints at inference (`max_new_tokens` lower + stop strategy).
3. Normalize efficiency labels in data (percentage, potential, units) before training.
4. Use validation-driven early stopping and track field F1 per checkpoint.
