# AGENTS.md

Repository guidance for coding agents operating in `D:\DFT\electrocatalytic_db`.

## 1) Project Snapshot

- Primary language: Python.
- Secondary component: C++ app under `cpp-app/` built with CMake + LibTorch.
- Main workload: NER training/evaluation/inference and dataset preprocessing.
- Repo state: legacy research codebase (script-driven, minimal automation).

## 2) Rule Files Discovery

- `.cursorrules`: not found.
- `.cursor/rules/`: not found.
- `.github/copilot-instructions.md`: not found.
- Existing `AGENTS.md`: none found at analysis time.

If those files are later added, treat them as higher-priority instructions and merge constraints instead of replacing them.

## 3) Environment and Dependencies

Observed third-party imports:

- ML/NLP: `torch`, `pytorch_transformers`, `nltk`, `sklearn`, `tqdm`.
- Data: `numpy`, `pandas`, `gensim`, `fitz` (PyMuPDF).
- UI: `pywebio` (used in `main.py`, though UI calls are mostly commented).

No pinned dependency manifest (`requirements.txt`, `pyproject.toml`, `setup.py`) is present.
When introducing new dependencies, prefer adding a `requirements.txt` in a separate explicit change.

## 4) Build / Lint / Test Commands

This repo has no standardized lint or test runner config.
Use script-level commands and smoke checks.

### 4.1 Python entry points

- Train/eval NER: `python run_ner.py [args]`
- Preprocess PDFs into token format: `python data_process.py`
- Build classification train/val JSONL splits: `python classfication/datasets/split_data.py`
- Build classification dictionaries/files: `python classfication/data_our.py`
- Run classification report utility: `python classfication/run.py` (imports define `run()`; no CLI parser)
- End-to-end inference helper: `python main.py`

### 4.2 Canonical NER command shape

`run_ner.py` requires:

- `--data_dir`
- `--bert_model`
- `--task_name`
- `--output_dir`
- `--model_dir`
- and at least one of `--do_train` / `--do_eval`

Example eval command pattern (from commented commands in `main.py`):

```bash
python run_ner.py --data_dir=data --bert_model=bert-large-cased --task_name=ner --output_dir=out_test_method --model_dir=out_base_method --max_seq_length=128 --do_eval --warmup_proportion=0.1
```

### 4.3 C++ build command

From `cpp-app/CMakeLists.txt`:

```bash
cmake -S cpp-app -B cpp-app/build
cmake --build cpp-app/build --config Release
```

Executable target: `app`.

### 4.4 Lint commands

- No configured linter was found.
- If linting is needed, propose before adding tools (for example, `ruff` or `flake8`).

### 4.5 Test commands

- No `tests/` directory and no `pytest`/`unittest` suite discovered.
- Treat script execution and output file generation as validation.

### 4.6 Running a single test

There is no formal test framework configured, so "single test" means "single-sample smoke run".

Recommended single-case checks:

- Run one NER eval pass against a small prepared data directory via `run_ner.py --do_eval`.
- Run one inference pass with `python main.py` and inspect `out_entity/entity_results.txt`.
- For classification logic only, call `predict()` from `classfication/run.py` on a tiny crafted input file.

## 5) Code Style and Conventions (Observed)

These are observed conventions, not strictly enforced by tooling.

### 5.1 Imports

- Standard library imports appear first, then third-party, then local imports.
- Multi-line imports use parentheses in long `from ... import (...)` blocks.
- Some files use wildcard imports (for example, `from pywebio.input import *`); avoid adding new wildcard imports.
- Keep one import per line unless grouped tuple import improves readability.

### 5.2 Formatting

- Indentation: 4 spaces.
- Strings: mixed quote styles exist; prefer single quote consistency within touched files.
- Spacing is inconsistent in legacy files (`a=b` and `a = b` both appear).
- For new/edited code, use PEP 8 style spacing unless file-local style strongly differs.

### 5.3 Types

- Type hints are sparse but present in `bert.py` (`model_dir: str`, etc.).
- Do not introduce `Any`-style suppression patterns.
- Add type hints to new functions where straightforward, but avoid huge retrofit refactors.

### 5.4 Naming

- Functions: `snake_case`.
- Variables: mostly `snake_case`; short loop vars (`i`, `j`) are common in legacy loops.
- Classes: `PascalCase` (for example, `Ner`, `InputExample`, `InputFeatures`).
- Keep path names as-is; note existing directory typo `classfication/` must be preserved for compatibility.

### 5.5 Error handling

- Existing pattern favors targeted fallback on lookup errors (`except KeyError: ...`).
- `run_ner.py` uses explicit `ValueError` raises for invalid CLI states.
- For new code, fail fast on invalid inputs and avoid broad `except Exception` without re-raising/context.

### 5.6 File and path handling

- Relative paths are used heavily (for example `./datasets/...`, `data/...`).
- New scripts should resolve paths from `__file__` when possible to reduce CWD fragility.
- Be careful with output overwrite behavior (`'w'` / `'w+'` in many scripts).

### 5.7 GPU/runtime assumptions

- Some scripts hardcode `CUDA_VISIBLE_DEVICES`.
- Preserve this behavior unless user asks to generalize runtime/device handling.

## 6) Agent Operating Guidance

- Prefer minimal, local edits; this codebase is data-path sensitive.
- Do not rename `classfication` directory even though spelling is unusual.
- Avoid broad refactors during bugfixes.
- Verify by running the nearest script-level command instead of inventing new harnesses.
- If adding lint/test infrastructure, do it in a dedicated change with explicit user approval.

## 7) Suggested Verification Checklist Per Change

- Python syntax check on touched files.
- Run one relevant script command tied to the changed area.
- Confirm expected output artifact path exists/updates.
- Confirm no accidental path breakage from working-directory assumptions.

## 8) Known Gaps / Risks

- No locked dependency versions.
- No CI workflow definitions found.
- No canonical test suite, so regressions can be silent.
- Mixed legacy style increases merge-risk for sweeping formatting changes.

For agents: prioritize correctness and reproducibility over cosmetic cleanups.

## 9) Application Pipeline: Batch Scan + Leaderboard + ML Prediction

Three scripts implement the end-to-end application case (论文第 4 节): batch-scan new PDFs with the LoRA-finetuned LLM, build a catalyst performance leaderboard, and train an ML model to predict Faradaic efficiency.

### 9.1 `batch_scan_pdfs.py` — PDF 批量扫描

**Purpose**: Extract structured electrocatalysis data from a directory of PDFs using the LoRA-finetuned TinyLlama model.

**Input**: PDF files in `gold_corpus/pdfs/`
**Output**: `outputs/batch_results.json` + `outputs/catalyst_leaderboard.csv`

**Core logic**:
- Extracts full text from each PDF via `fitz` (PyMuPDF).
- Splits text into paragraph-based chunks (~800 tokens each) to fit `max_input_length=1024`.
- Reuses `build_prompt`, `extract_json_obj`, `validate_schema`, `predict_with_retry` from `inference_lora_json.py`.
- Loads the LoRA model once, iterates over all PDFs and their chunks.
- Merges per-chunk results per PDF (union + dedup of materials/products/efficiency).
- Parses efficiency strings (e.g. `"70.6% at -1.2 V"`) into `efficiency_pct` and `potential_V`.
- Generates a CSV leaderboard: each row is `(pdf_file, material, product, efficiency_raw, efficiency_pct, potential_V)`.

**Key dependencies**: `inference_lora_json.py`, `lora_checkpoints_json/` (LoRA adapter).

**Command**:
```bash
python batch_scan_pdfs.py --pdf_dir gold_corpus/pdfs
```

### 9.2 `build_ml_dataset.py` — 特征工程

**Purpose**: Transform the catalyst leaderboard CSV into an ML-ready feature matrix.

**Input**: `outputs/catalyst_leaderboard.csv`
**Output**: `outputs/ml_dataset.csv`

**Core logic**:
- Drops rows without valid `efficiency_pct`.
- **Element composition vector**: parses element symbols and stoichiometry from material names via regex (e.g. `Cu2O` → Cu:0.667, O:0.333; `Ag-Cu` → Ag:0.5, Cu:0.5). Generates `elem_*` columns.
- **Product one-hot**: normalizes product names to canonical forms (HCOOH→formate, C2H4→ethylene, etc.) and one-hot encodes as `prod_*` columns.
- **potential_V**: kept as a numeric feature column.

**Command**:
```bash
python build_ml_dataset.py --input_csv outputs/catalyst_leaderboard.csv
```

### 9.3 `train_xgboost.py` — ML 预测

**Purpose**: Train a regression model to predict Faradaic efficiency (%) from composition and product features.

**Input**: `outputs/ml_dataset.csv`
**Output**: `outputs/xgb_model.json` + `reports/ml_report.md` + `reports/feature_importance.png` + `reports/parity_plot.png`

**Core logic**:
- Target: `efficiency_pct`.
- 80/20 train/test split + k-fold cross-validation.
- Uses XGBoost regression (`max_depth=4, n_estimators=100, learning_rate=0.1`, strong regularization). Automatically falls back to `RandomForestRegressor` if data has <50 rows or `xgboost` is not installed.
- Reports MAE, RMSE, R², and CV R².
- Generates feature importance bar chart and predicted-vs-true parity plot.
- Writes a Markdown report summarizing metrics and top features.

**Additional pip dependencies**: `xgboost`, `matplotlib` (pandas/scikit-learn already present).

**Command**:
```bash
python train_xgboost.py --input_csv outputs/ml_dataset.csv
```

### 9.4 Full pipeline execution order

```bash
# 1. Place PDFs into gold_corpus/pdfs/
# 2. Run the three stages sequentially:
python batch_scan_pdfs.py --pdf_dir gold_corpus/pdfs
python build_ml_dataset.py --input_csv outputs/catalyst_leaderboard.csv
python train_xgboost.py --input_csv outputs/ml_dataset.csv
```

### 9.5 Verification checklist

1. **batch_scan**: `outputs/batch_results.json` is valid JSON; `outputs/catalyst_leaderboard.csv` has rows >= number of PDFs; FE% values are in [0, 100].
2. **build_ml**: Element parsing is correct (Cu2O → Cu:0.667, O:0.333); product normalization maps known synonyms; no NaN in target column.
3. **train_xgboost**: CV R² is reported; `reports/feature_importance.png` shows chemistry-relevant features (element fractions, product types, potential); `reports/parity_plot.png` exists.
