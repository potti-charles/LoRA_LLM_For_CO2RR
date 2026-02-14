import argparse
import json
from typing import Any, Dict, List, Optional, Tuple

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer


SYSTEM_PROMPT = (
    'You are a chemistry IE assistant. Return only strict JSON with keys: '
    'materials, products, efficiency. Each value must be an array of strings. '
    'Do not output any extra text.'
)

RETRY_SUFFIXES = [
    '',
    '\nIMPORTANT: Return JSON only. No markdown, no explanation.',
    '\nIMPORTANT: Output exactly this shape: {"materials": [], "products": [], "efficiency": []}',
]


def build_prompt(instruction: str, context: str, retry_note: str = '') -> str:
    user_text = f'{instruction}\n\nContext:\n{context}{retry_note}'
    return (
        '<|system|>\n'
        f'{SYSTEM_PROMPT}<|end|>\n'
        '<|user|>\n'
        f'{user_text}<|end|>\n'
        '<|assistant|>\n'
    )


def extract_json_obj(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    candidate = text.strip()
    if '<|end|>' in candidate:
        candidate = candidate.split('<|end|>', 1)[0].strip()
    left = candidate.find('{')
    right = candidate.rfind('}')
    if left == -1 or right == -1 or right <= left:
        return None
    candidate = candidate[left:right + 1]
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def validate_schema(obj: Dict[str, Any]) -> Tuple[bool, str]:
    required = ['materials', 'products', 'efficiency']
    for key in required:
        if key not in obj:
            return False, f'missing key: {key}'
        if not isinstance(obj[key], list):
            return False, f'key "{key}" is not a list'
        if not all(isinstance(x, str) for x in obj[key]):
            return False, f'key "{key}" must contain only strings'
    return True, ''


def generate_once(
    model: PeftModel,
    tokenizer: AutoTokenizer,
    prompt: str,
    max_input_length: int,
    max_new_tokens: int,
    temperature: float,
) -> str:
    inputs = tokenizer(prompt, return_tensors='pt', truncation=True, max_length=max_input_length).to(model.device)
    do_sample = temperature > 0.0
    with torch.no_grad():
        out = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=do_sample,
            temperature=temperature if do_sample else None,
            eos_token_id=tokenizer.eos_token_id,
            pad_token_id=tokenizer.pad_token_id,
        )
    return tokenizer.decode(out[0][inputs['input_ids'].shape[1]:], skip_special_tokens=True).strip()


def predict_with_retry(
    model: PeftModel,
    tokenizer: AutoTokenizer,
    instruction: str,
    context: str,
    max_retries: int,
    max_input_length: int,
    max_new_tokens: int,
    temperature: float,
) -> Dict[str, Any]:
    attempts: List[Dict[str, str]] = []
    for i in range(max_retries + 1):
        retry_note = RETRY_SUFFIXES[min(i, len(RETRY_SUFFIXES) - 1)]
        prompt = build_prompt(instruction, context, retry_note)
        raw = generate_once(model, tokenizer, prompt, max_input_length, max_new_tokens, temperature)
        parsed = extract_json_obj(raw)
        if parsed is not None:
            ok, err = validate_schema(parsed)
            if ok:
                return {
                    'success': True,
                    'attempt': i + 1,
                    'result': parsed,
                    'raw_output': raw,
                    'attempt_logs': attempts,
                }
            attempts.append({'attempt': str(i + 1), 'error': err, 'raw': raw[:300]})
        else:
            attempts.append({'attempt': str(i + 1), 'error': 'invalid JSON', 'raw': raw[:300]})

    return {
        'success': False,
        'attempt': max_retries + 1,
        'result': {'materials': [], 'products': [], 'efficiency': []},
        'raw_output': attempts[-1]['raw'] if attempts else '',
        'attempt_logs': attempts,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description='LoRA inference with JSON validation and auto-retry.')
    parser.add_argument('--base_model', default='TinyLlama/TinyLlama-1.1B-Chat-v1.0')
    parser.add_argument('--adapter_path', default='lora_checkpoints_json')
    parser.add_argument('--instruction', default='Extract electrocatalyst information from the text.')
    parser.add_argument('--context', required=True, help='Input text context.')
    parser.add_argument('--max_retries', type=int, default=2)
    parser.add_argument('--max_input_length', type=int, default=1024)
    parser.add_argument('--max_new_tokens', type=int, default=180)
    parser.add_argument('--temperature', type=float, default=0.0)
    args = parser.parse_args()

    tokenizer = AutoTokenizer.from_pretrained(args.adapter_path)
    base_model = AutoModelForCausalLM.from_pretrained(
        args.base_model,
        dtype=torch.float16,
        device_map='auto',
    )
    model = PeftModel.from_pretrained(base_model, args.adapter_path)
    model.eval()

    result = predict_with_retry(
        model=model,
        tokenizer=tokenizer,
        instruction=args.instruction,
        context=args.context,
        max_retries=args.max_retries,
        max_input_length=args.max_input_length,
        max_new_tokens=args.max_new_tokens,
        temperature=args.temperature,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
