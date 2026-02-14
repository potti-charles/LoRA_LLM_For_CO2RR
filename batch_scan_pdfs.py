"""Batch-scan PDFs with LoRA-finetuned LLM and generate catalyst leaderboard."""

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List

import fitz
import pandas as pd
import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from inference_lora_json import (
    build_prompt,
    extract_json_obj,
    predict_with_retry,
    validate_schema,
)

# ---------------------------------------------------------------------------
# Text extraction & chunking
# ---------------------------------------------------------------------------

def extract_text(pdf_path: str) -> str:
    """Extract full text from a PDF using PyMuPDF."""
    doc = fitz.open(pdf_path)
    pages = [page.get_text() for page in doc]
    doc.close()
    return "\n".join(pages)


def _split_long_paragraph(para: str, max_tokens: int) -> List[str]:
    """Split a single paragraph that exceeds *max_tokens* into smaller pieces."""
    words = para.split()
    pieces: List[str] = []
    for i in range(0, len(words), max_tokens):
        pieces.append(" ".join(words[i : i + max_tokens]))
    return pieces


def chunk_text(text: str, max_tokens: int = 800) -> List[str]:
    """Split text into paragraph-based chunks of roughly *max_tokens* whitespace tokens."""
    paragraphs = re.split(r"\n{2,}", text)
    chunks: List[str] = []
    current: List[str] = []
    current_len = 0
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        para_len = len(para.split())
        # If a single paragraph exceeds the limit, split it further
        if para_len > max_tokens:
            if current:
                chunks.append("\n".join(current))
                current, current_len = [], 0
            for piece in _split_long_paragraph(para, max_tokens):
                chunks.append(piece)
            continue
        if current_len + para_len > max_tokens and current:
            chunks.append("\n".join(current))
            current = [para]
            current_len = para_len
        else:
            current.append(para)
            current_len += para_len
    if current:
        chunks.append("\n".join(current))
    return chunks


# ---------------------------------------------------------------------------
# Result merging
# ---------------------------------------------------------------------------

def _dedup_strings(items: List[str]) -> List[str]:
    """Deduplicate strings (case-insensitive) while preserving order."""
    seen: set = set()
    out: List[str] = []
    for v in items:
        vl = v.strip().lower()
        if vl and vl not in seen:
            seen.add(vl)
            out.append(v.strip())
    return out


MAX_ENTITY_LEN = 80  # strings longer than this are likely hallucinated sentences


def merge_chunk_results(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Merge extraction results from multiple chunks of the same PDF."""
    merged: Dict[str, List[str]] = {"materials": [], "products": [], "efficiency": []}
    for r in results:
        if not r.get("success"):
            continue
        data = r["result"]
        for key in merged:
            merged[key].extend(data.get(key, []))
    # deduplicate and filter out overly long strings (hallucinated sentences)
    for key in merged:
        merged[key] = _dedup_strings(merged[key])
        merged[key] = [s for s in merged[key] if len(s) <= MAX_ENTITY_LEN]
    return merged


# ---------------------------------------------------------------------------
# Efficiency parsing
# ---------------------------------------------------------------------------

_FE_PCT_RE = re.compile(r"([\d.]+)\s*%")
_POTENTIAL_RE = re.compile(r"(-?[\d.]+)\s*V")


def parse_efficiency(eff_str: str):
    """Return (efficiency_pct, potential_V) parsed from a string like '70.6% at -1.2 V'."""
    m_pct = _FE_PCT_RE.search(eff_str)
    m_pot = _POTENTIAL_RE.search(eff_str)
    pct = float(m_pct.group(1)) if m_pct else None
    pot = float(m_pot.group(1)) if m_pot else None
    return pct, pot


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Batch-scan PDFs and generate catalyst leaderboard.")
    parser.add_argument("--pdf_dir", default="gold_corpus/pdfs", help="Directory containing PDF files.")
    parser.add_argument("--output_dir", default="outputs", help="Directory for output files.")
    parser.add_argument("--base_model", default="TinyLlama/TinyLlama-1.1B-Chat-v1.0")
    parser.add_argument("--adapter_path", default="lora_checkpoints_json")
    parser.add_argument("--max_input_length", type=int, default=1024)
    parser.add_argument("--max_new_tokens", type=int, default=180)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max_retries", type=int, default=2)
    parser.add_argument("--chunk_tokens", type=int, default=800)
    args = parser.parse_args()

    pdf_dir = Path(args.pdf_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    pdf_files = sorted(pdf_dir.glob("*.pdf"))
    if not pdf_files:
        print(f"No PDF files found in {pdf_dir}")
        return
    print(f"Found {len(pdf_files)} PDF(s) in {pdf_dir}")

    # Load model once
    print("Loading model …")
    tokenizer = AutoTokenizer.from_pretrained(args.adapter_path)
    base_model = AutoModelForCausalLM.from_pretrained(
        args.base_model, torch_dtype=torch.float16, device_map="auto",
    )
    model = PeftModel.from_pretrained(base_model, args.adapter_path)
    model.eval()
    print("Model loaded.")

    instruction = "Extract electrocatalyst information from the text."
    all_results: List[Dict[str, Any]] = []
    leaderboard_rows: List[Dict[str, Any]] = []

    for pdf_path in pdf_files:
        print(f"Processing {pdf_path.name} …")
        text = extract_text(str(pdf_path))
        chunks = chunk_text(text, max_tokens=args.chunk_tokens)
        print(f"  {len(chunks)} chunk(s)")

        chunk_outputs: List[Dict[str, Any]] = []
        for idx, chunk in enumerate(chunks):
            result = predict_with_retry(
                model=model,
                tokenizer=tokenizer,
                instruction=instruction,
                context=chunk,
                max_retries=args.max_retries,
                max_input_length=args.max_input_length,
                max_new_tokens=args.max_new_tokens,
                temperature=args.temperature,
            )
            chunk_outputs.append(result)

        merged = merge_chunk_results(chunk_outputs)
        entry = {
            "pdf_file": pdf_path.name,
            "num_chunks": len(chunks),
            "merged": merged,
        }
        all_results.append(entry)

        # Build one leaderboard row per PDF.
        # Collect all numeric efficiencies; pick the highest FE% and
        # its associated potential as the representative value.
        best_pct, best_pot, best_raw = None, None, ""
        for eff_raw in merged["efficiency"]:
            pct, pot = parse_efficiency(eff_raw)
            if pct is not None and (best_pct is None or pct > best_pct):
                best_pct, best_pot, best_raw = pct, pot, eff_raw

        if best_pct is not None:
            leaderboard_rows.append({
                "pdf_file": pdf_path.name,
                "material": "; ".join(merged["materials"]) if merged["materials"] else "",
                "product": "; ".join(merged["products"]) if merged["products"] else "",
                "efficiency_raw": best_raw,
                "efficiency_pct": best_pct,
                "potential_V": best_pot,
            })

    # Save JSON results
    json_path = output_dir / "batch_results.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    print(f"Saved batch results → {json_path}")

    # Save leaderboard CSV
    df = pd.DataFrame(leaderboard_rows)
    csv_path = output_dir / "catalyst_leaderboard.csv"
    df.to_csv(csv_path, index=False)
    print(f"Saved leaderboard ({len(df)} rows) → {csv_path}")


if __name__ == "__main__":
    main()
