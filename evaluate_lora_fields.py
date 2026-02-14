import argparse
import json
import random
import re
from datetime import datetime

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer


SYSTEM_PROMPT = 'You are a helpful chemistry research assistant.'
FIELDS = ['materials', 'products', 'efficiency']


def normalize_text(text):
    text = (text or '').strip().lower()
    text = re.sub(r'\s+', ' ', text)
    return text


def tokenize_value(text):
    return re.findall(r'[a-z0-9]+(?:\.[a-z0-9]+)?%?', normalize_text(text))


def extract_field_block(text, field_name):
    if not text:
        return ''
    labels = ['materials', 'products', 'efficiency', 'methods']
    pattern = rf'(?i)\b{re.escape(field_name)}\s*:\s*(.*?)(?=(?:\b(?:{"|".join(labels)})\s*:)|$)'
    match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return ''
    return normalize_text(match.group(1))


def parse_json_output(text):
    if not text:
        return {}
    candidate = text.strip()
    if '<|end|>' in candidate:
        candidate = candidate.split('<|end|>', 1)[0].strip()
    start = candidate.find('{')
    end = candidate.rfind('}')
    if start == -1 or end == -1 or end <= start:
        return {}
    candidate = candidate[start:end + 1]
    try:
        obj = json.loads(candidate)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        return {}
    return {}


def build_prompt(item):
    return (
        '<|system|>\n'
        f'{SYSTEM_PROMPT}<|end|>\n'
        '<|user|>\n'
        f"{item.get('instruction', '')}\n\n"
        f"Context:\n{item.get('input', '')}<|end|>\n"
        '<|assistant|>\n'
    )


def score_field(ref_text, pred_text, field_name, output_mode='legacy'):
    if output_mode == 'json':
        ref_obj = parse_json_output(ref_text)
        pred_obj = parse_json_output(pred_text)
        ref_values = ref_obj.get(field_name, []) if isinstance(ref_obj, dict) else []
        pred_values = pred_obj.get(field_name, []) if isinstance(pred_obj, dict) else []
        ref = ' '.join(ref_values) if isinstance(ref_values, list) else ''
        pred = ' '.join(pred_values) if isinstance(pred_values, list) else ''
    else:
        ref = extract_field_block(ref_text, field_name)
        pred = extract_field_block(pred_text, field_name)

    ref_tokens = set(tokenize_value(ref))
    pred_tokens = set(tokenize_value(pred))

    tp = len(ref_tokens & pred_tokens)
    fp = len(pred_tokens - ref_tokens)
    fn = len(ref_tokens - pred_tokens)

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    exact_match = int(ref == pred and ref != '')
    return tp, fp, fn, precision, recall, f1, exact_match, ref, pred


def evaluate(args):
    random.seed(args.seed)

    data = json.load(open(args.data_file, 'r', encoding='utf-8'))
    random.shuffle(data)
    split_idx = int(len(data) * (1 - args.val_ratio))
    val_data = data[split_idx:]

    tokenizer = AutoTokenizer.from_pretrained(args.adapter_path)
    base_model = AutoModelForCausalLM.from_pretrained(
        args.base_model,
        dtype=torch.float16,
        device_map='auto',
    )
    model = PeftModel.from_pretrained(base_model, args.adapter_path)
    model.eval()

    agg = {k: {'tp': 0, 'fp': 0, 'fn': 0, 'f1_sum': 0.0, 'em': 0} for k in FIELDS}
    examples = []

    for idx, item in enumerate(val_data, 1):
        prompt = build_prompt(item)
        inputs = tokenizer(prompt, return_tensors='pt', truncation=True, max_length=args.max_input_length).to(model.device)
        with torch.no_grad():
            out = model.generate(
                **inputs,
                max_new_tokens=args.max_new_tokens,
                do_sample=False,
                eos_token_id=tokenizer.eos_token_id,
                pad_token_id=tokenizer.pad_token_id,
            )
        pred = tokenizer.decode(out[0][inputs['input_ids'].shape[1]:], skip_special_tokens=True).strip()
        ref = (item.get('output') or '').strip()

        field_scores = {}
        for field in FIELDS:
            tp, fp, fn, _, _, f1, em, ref_field, pred_field = score_field(ref, pred, field, args.output_mode)
            agg[field]['tp'] += tp
            agg[field]['fp'] += fp
            agg[field]['fn'] += fn
            agg[field]['f1_sum'] += f1
            agg[field]['em'] += em
            field_scores[field] = {'ref': ref_field, 'pred': pred_field, 'f1': round(f1, 4)}

        if idx <= args.save_examples:
            examples.append(
                {
                    'instruction': item.get('instruction', ''),
                    'reference': ref,
                    'prediction': pred,
                    'field_scores': field_scores,
                }
            )

        if idx % 20 == 0:
            print(f'evaluated {idx}/{len(val_data)}')

    metrics = {}
    for field in FIELDS:
        tp = agg[field]['tp']
        fp = agg[field]['fp']
        fn = agg[field]['fn']
        p = tp / (tp + fp) if (tp + fp) else 0.0
        r = tp / (tp + fn) if (tp + fn) else 0.0
        f1_micro = 2 * p * r / (p + r) if (p + r) else 0.0
        f1_macro = agg[field]['f1_sum'] / len(val_data) if val_data else 0.0
        em_rate = agg[field]['em'] / len(val_data) if val_data else 0.0
        metrics[field] = {
            'precision_micro': round(p, 4),
            'recall_micro': round(r, 4),
            'f1_micro': round(f1_micro, 4),
            'f1_macro': round(f1_macro, 4),
            'exact_match_rate': round(em_rate, 4),
            'tp': tp,
            'fp': fp,
            'fn': fn,
        }

    out = {
        'timestamp': datetime.now().isoformat(timespec='seconds'),
        'data_file': args.data_file,
        'val_ratio': args.val_ratio,
        'seed': args.seed,
        'val_size': len(val_data),
        'base_model': args.base_model,
        'adapter_path': args.adapter_path,
        'metrics': metrics,
        'examples': examples,
    }

    with open(args.output_json, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f'saved: {args.output_json}')


def parse_args():
    parser = argparse.ArgumentParser(description='Evaluate LoRA model by structured field metrics.')
    parser.add_argument('--data_file', default='data/instruction_tuning_data.json')
    parser.add_argument('--base_model', default='TinyLlama/TinyLlama-1.1B-Chat-v1.0')
    parser.add_argument('--adapter_path', default='lora_checkpoints')
    parser.add_argument('--val_ratio', type=float, default=0.2)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--max_input_length', type=int, default=1024)
    parser.add_argument('--max_new_tokens', type=int, default=220)
    parser.add_argument('--save_examples', type=int, default=999)
    parser.add_argument('--output_json', default='reports/lora_field_eval_2026-02-10.json')
    parser.add_argument('--output_mode', choices=['legacy', 'json'], default='legacy')
    return parser.parse_args()


if __name__ == '__main__':
    evaluate(parse_args())
