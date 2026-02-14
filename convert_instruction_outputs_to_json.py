import argparse
import json
import re


FIELD_MAP = {
    'materials': ['materials', 'material'],
    'products': ['products', 'product'],
    'efficiency': ['efficiency', 'faradaicefficiency', 'faradaic efficiency'],
}


def normalize_space(text):
    return re.sub(r'\s+', ' ', (text or '').strip())


def split_values(text):
    cleaned = normalize_space(text).strip(' .;')
    if not cleaned:
        return []
    parts = [p.strip(' .;') for p in re.split(r'\s*,\s*', cleaned) if p.strip(' .;')]
    seen = set()
    out = []
    for p in parts:
        key = p.lower()
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def extract_blocks(raw):
    text = raw or ''
    labels = sorted({x for values in FIELD_MAP.values() for x in values}, key=len, reverse=True)
    pattern = r'(?i)\b(' + '|'.join(re.escape(x) for x in labels) + r')\s*:\s*(.*?)(?=(?:\b(?:' + '|'.join(re.escape(x) for x in labels) + r')\s*:)|$)'
    matches = re.finditer(pattern, text, flags=re.IGNORECASE | re.DOTALL)
    grouped = {'materials': [], 'products': [], 'efficiency': []}
    for m in matches:
        raw_label = m.group(1).lower().replace(' ', '')
        value = m.group(2)
        target = None
        for k, aliases in FIELD_MAP.items():
            if raw_label in [a.replace(' ', '') for a in aliases]:
                target = k
                break
        if target is None:
            continue
        grouped[target].extend(split_values(value))
    return grouped


def main():
    parser = argparse.ArgumentParser(description='Convert legacy output labels to strict JSON output format.')
    parser.add_argument('--input', default='data/instruction_tuning_data.json')
    parser.add_argument('--output', default='data/instruction_tuning_data_json.json')
    args = parser.parse_args()

    data = json.load(open(args.input, 'r', encoding='utf-8'))
    converted = []
    for item in data:
        fields = extract_blocks(item.get('output', ''))
        strict_json = {
            'materials': fields['materials'],
            'products': fields['products'],
            'efficiency': fields['efficiency'],
        }
        converted.append(
            {
                'instruction': (
                    'Extract electrocatalyst information from the text. '
                    'Return only valid JSON with keys materials, products, efficiency. '
                    'Each key must map to an array of strings.'
                ),
                'input': item.get('input', ''),
                'output': json.dumps(strict_json, ensure_ascii=False),
            }
        )

    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump(converted, f, ensure_ascii=False, indent=2)
    print(f'converted {len(converted)} records -> {args.output}')


if __name__ == '__main__':
    main()
