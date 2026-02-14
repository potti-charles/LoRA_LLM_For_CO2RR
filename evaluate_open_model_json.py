import argparse
import json
import os
import random
import re
from datetime import datetime

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer


FIELDS = ['materials', 'products', 'efficiency']
SYSTEM_PROMPT = 'You are an information extraction assistant.'
INSTRUCTION = (
    'Extract electrocatalyst information from the text. '
    'Return only valid JSON with keys materials, products, efficiency. '
    'Each key must map to an array of strings.'
)


def normalize_text(text):
    text = (text or '').strip().lower()
    text = re.sub(r'\s+', ' ', text)
    return text


def tokenize_value(text):
    return re.findall(r'[a-z0-9]+(?:\.[a-z0-9]+)?%?', normalize_text(text))


def parse_json_output(text):
    if not text:
        return {}
    candidate = text.strip()
    if '<|end|>' in candidate:
        candidate = candidate.split('<|end|>', 1)[0].strip()
    left = candidate.find('{')
    right = candidate.rfind('}')
    if left == -1 or right == -1 or right <= left:
        return {}
    candidate = candidate[left:right + 1]
    try:
        obj = json.loads(candidate)
    except json.JSONDecodeError:
        return {}
    return obj if isinstance(obj, dict) else {}


def score_field(ref_obj, pred_obj, field_name):
    ref_values = ref_obj.get(field_name, []) if isinstance(ref_obj, dict) else []
    pred_values = pred_obj.get(field_name, []) if isinstance(pred_obj, dict) else []
    ref = ' '.join(ref_values) if isinstance(ref_values, list) else ''
    pred = ' '.join(pred_values) if isinstance(pred_values, list) else ''

    ref_tokens = set(tokenize_value(ref))
    pred_tokens = set(tokenize_value(pred))
    tp = len(ref_tokens & pred_tokens)
    fp = len(pred_tokens - ref_tokens)
    fn = len(ref_tokens - pred_tokens)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    exact_match = int(normalize_text(ref) == normalize_text(pred) and normalize_text(ref) != '')
    return tp, fp, fn, f1, exact_match, ref, pred


def build_prompt(context):
    return (
        f'{INSTRUCTION}\n\n'
        f'Context:\n{context}'
    )


def load_model(args):
    if args.hf_endpoint:
        os.environ['HF_ENDPOINT'] = args.hf_endpoint

    tokenizer = AutoTokenizer.from_pretrained(args.model_id)

    model_kwargs = {'device_map': 'auto'}
    if args.fp16:
        model_kwargs['dtype'] = torch.float16

    if args.cpu_offload:
        model_kwargs['max_memory'] = {0: args.gpu_max_memory, 'cpu': args.cpu_max_memory}
        model_kwargs['offload_folder'] = args.offload_folder

    model = AutoModelForCausalLM.from_pretrained(args.model_id, **model_kwargs)
    model.eval()
    return tokenizer, model


def evaluate(args):
    random.seed(args.seed)

    data = json.load(open(args.data_file, 'r', encoding='utf-8'))
    random.shuffle(data)
    split_idx = int(len(data) * (1 - args.val_ratio))
    val_data = data[split_idx:]

    tokenizer, model = load_model(args)
    agg = {k: {'tp': 0, 'fp': 0, 'fn': 0, 'f1_sum': 0.0, 'em': 0} for k in FIELDS}

    examples = []
    for idx, item in enumerate(val_data, 1):
        prompt = build_prompt(item.get('input', ''))
        messages = [
            {'role': 'system', 'content': SYSTEM_PROMPT},
            {'role': 'user', 'content': prompt},
        ]
        text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(text, return_tensors='pt', truncation=True, max_length=args.max_input_length).to(model.device)
        with torch.no_grad():
            out = model.generate(
                **inputs,
                max_new_tokens=args.max_new_tokens,
                do_sample=False,
            )
        pred_text = tokenizer.decode(out[0][inputs['input_ids'].shape[1]:], skip_special_tokens=True).strip()
        ref_text = (item.get('output') or '').strip()
        ref_obj = parse_json_output(ref_text)
        pred_obj = parse_json_output(pred_text)

        field_scores = {}
        for field in FIELDS:
            tp, fp, fn, f1, em, ref_field, pred_field = score_field(ref_obj, pred_obj, field)
            agg[field]['tp'] += tp
            agg[field]['fp'] += fp
            agg[field]['fn'] += fn
            agg[field]['f1_sum'] += f1
            agg[field]['em'] += em
            field_scores[field] = {'ref': ref_field, 'pred': pred_field, 'f1': round(f1, 4)}

        if idx <= args.save_examples:
            examples.append(
                {
                    'input_head': item.get('input', '')[:180],
                    'reference': ref_text[:300],
                    'prediction': pred_text[:300],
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
        'model_id': args.model_id,
        'data_file': args.data_file,
        'val_ratio': args.val_ratio,
        'seed': args.seed,
        'val_size': len(val_data),
        'cpu_offload': args.cpu_offload,
        'metrics': metrics,
        'examples': examples,
    }

    with open(args.output_json, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f'saved: {args.output_json}')


def parse_args():
    parser = argparse.ArgumentParser(description='Evaluate open instruct model on JSON extraction task.')
    parser.add_argument('--model_id', required=True)
    parser.add_argument('--data_file', default='data/instruction_tuning_data_json.json')
    parser.add_argument('--output_json', required=True)
    parser.add_argument('--val_ratio', type=float, default=0.2)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--max_input_length', type=int, default=1024)
    parser.add_argument('--max_new_tokens', type=int, default=120)
    parser.add_argument('--save_examples', type=int, default=8)
    parser.add_argument('--fp16', action='store_true')
    parser.add_argument('--cpu_offload', action='store_true')
    parser.add_argument('--gpu_max_memory', default='7GiB')
    parser.add_argument('--cpu_max_memory', default='48GiB')
    parser.add_argument('--offload_folder', default='offload_open_model')
    parser.add_argument('--hf_endpoint', default='https://hf-mirror.com')
    return parser.parse_args()


if __name__ == '__main__':
    evaluate(parse_args())
