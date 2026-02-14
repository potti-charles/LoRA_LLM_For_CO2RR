# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

NLP pipeline for extracting structured electrocatalysis data from scientific literature. Combines BERT-based Named Entity Recognition with LLM fine-tuning (LoRA on TinyLlama) to extract 9 entity types (material, method, product, faradaic efficiency, cell setup, electrolyte, synthesis method, current density, voltage) from ~835 publications.

## Commands

### NER Training/Evaluation
```bash
python run_ner.py --data_dir=data --bert_model=bert-large-cased --task_name=ner \
  --output_dir=out_test_method --model_dir=out_base_method \
  --max_seq_length=128 --do_eval --warmup_proportion=0.1
```
Replace `--do_eval` with `--do_train` for training.

### LLM Fine-tuning & Inference
```bash
python finetune_lora.py          # LoRA fine-tune TinyLlama
python inference_lora_json.py    # Run inference with fine-tuned model
python evaluate_lora_fields.py   # Evaluate field extraction accuracy
```

### Data Processing
```bash
python data_process.py                        # PDF text extraction
python prepare_llm_data.py                    # Prepare instruction-tuning data
python classfication/datasets/split_data.py   # Build train/val splits
python classfication/run.py                   # Entity classification
```

### C++ Build
```bash
cmake -S cpp-app -B cpp-app/build
cmake --build cpp-app/build --config Release
```

### Smoke Testing
No test framework exists. Validate by running scripts and checking output artifacts:
- NER: run `run_ner.py --do_eval`, check `out_*/entity_results.txt`
- Inference: run `main.py`, inspect `out_entity/entity_results.txt`
- Classification: call `predict()` from `classfication/run.py` on a small input

## Architecture

The pipeline flows in stages:

1. **PDF Ingestion** (`data_process.py`, `corpus_process.py`) — extract text from PDFs using PyMuPDF
2. **BERT NER** (`run_ner.py`) — train/evaluate a bert-large-cased model on labeled JSONL data to recognize domain entities
3. **Entity Classification** (`classfication/run.py`, `classfication/data_our.py`) — map raw entities to canonical categories using numpy-based dictionaries in `classfication/datasets/`
4. **Instruction Tuning** (`prepare_llm_data.py`, `convert_instruction_outputs_to_json.py`) — convert NER outputs into instruction-following format
5. **LLM Fine-tuning** (`finetune_lora.py`) — LoRA adapter training on TinyLlama-1.1B using HuggingFace TRL/PEFT
6. **Inference & Evaluation** (`inference_lora_json.py`, `evaluate_lora_fields.py`) — structured JSON extraction and metrics
7. **Reporting** (`analyze_results_llm.py`) — generate evaluation reports in `reports/`

Key supporting files:
- `bert.py` — BERT inference wrapper class
- `main.py` — end-to-end inference orchestrator
- `extract_pdf_for_inference.py` — PDF-to-text for inference inputs

## Critical Conventions

- **Do not rename `classfication/`** — the directory typo is preserved for compatibility across the codebase.
- **Hardcoded GPU devices** (`CUDA_VISIBLE_DEVICES`) are intentional; preserve unless asked to change.
- **No dependency manifest** — imports include `torch`, `pytorch_transformers`, `transformers`, `peft`, `trl`, `datasets`, `fitz`, `numpy`, `pandas`, `sklearn`, `nltk`, `gensim`.
- **Relative paths** are used heavily; scripts assume they run from the repo root.
- **Prefer minimal, local edits** — the codebase is data-path sensitive and tightly coupled to directory structure.
- **No linter or CI configured** — validate changes by running the relevant script.

Also see `AGENTS.md` for additional agent operating guidance, style conventions, and verification checklists.
