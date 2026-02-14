# Round-2 JSON Fine-tuning Report (2026-02-10)

## What changed
- Converted training targets to strict JSON:
  - Input: `data/instruction_tuning_data.json`
  - Output: `data/instruction_tuning_data_json.json`
- Updated training prompt to force JSON-only output.
- Trained a new adapter directory: `lora_checkpoints_json`
- Evaluated with JSON-aware parser:
  - `reports/lora_field_eval_json_2026-02-10.json`

## Round-2 training status
- Completed: yes
- Final checkpoint: `lora_checkpoints_json/checkpoint-288`
- Final adapter: `lora_checkpoints_json/adapter_model.safetensors`
- Final epoch / step: `3.0 / 288`

## Field-level validation metrics (Round-2)
Validation size: `154`

- materials: P `0.6142`, R `0.3887`, F1 `0.4761`, EM `0.4286`
- products: P `0.2145`, R `0.2518`, F1 `0.2317`, EM `0.0584`
- efficiency: P `0.4791`, R `0.4468`, F1 `0.4624`, EM `0.4026`

## Compared with Round-1 (legacy format)
- materials:
  - F1: `0.5890 -> 0.4761` (down)
  - EM: `0.3247 -> 0.4286` (up)
- products:
  - F1: `0.2664 -> 0.2317` (down)
  - EM: `0.0065 -> 0.0584` (up)
- efficiency:
  - F1: `0.2219 -> 0.4624` (up a lot)
  - EM: `0.0000 -> 0.4026` (up a lot)

## Interpretation
- JSON training significantly improved output-format compliance (higher EM on all fields).
- Biggest practical gain is on `efficiency`.
- `materials/products` token-level recall dropped, likely because model now outputs shorter/more conservative JSON values.

## Next tuning priorities
1. Clean conversion rules for `products` to reduce noisy long phrases in labels.
2. Add a JSON schema validator + retry decoding for inference.
3. Use a dedicated validation split file and early-stop on average field F1.
