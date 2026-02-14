import json
import re

def tokenize(text):
    """简单的分词，用于计算 token-level F1"""
    return set(re.findall(r'\w+', text.lower()))

def compute_metrics(reference, prediction):
    """
    计算 Precision, Recall, F1
    reference 和 prediction 都是字符串或字符串列表
    """
    if isinstance(reference, list):
        ref_text = ' '.join(reference)
    else:
        ref_text = str(reference)
    
    if isinstance(prediction, list):
        pred_text = ' '.join(prediction)
    else:
        pred_text = str(prediction)
    
    ref_tokens = tokenize(ref_text)
    pred_tokens = tokenize(pred_text)
    
    if len(pred_tokens) == 0:
        precision = 0.0
    else:
        precision = len(ref_tokens & pred_tokens) / len(pred_tokens)
    
    if len(ref_tokens) == 0:
        recall = 0.0
    else:
        recall = len(ref_tokens & pred_tokens) / len(ref_tokens)
    
    if precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    
    # Exact Match: 忽略大小写和空格
    ref_normalized = ref_text.lower().strip()
    pred_normalized = pred_text.lower().strip()
    exact_match = 1.0 if ref_normalized == pred_normalized else 0.0
    
    return {
        'precision': precision,
        'recall': recall,
        'f1': f1,
        'exact_match': exact_match
    }

def evaluate_pattern_matching():
    """
    评估词汇表匹配方法的性能
    """
    # 读取词汇表匹配的结果
    pattern_file = r"d:\DFT\electrocatalytic_db\reports\baseline_pattern_matching_results.json"
    
    with open(pattern_file, 'r', encoding='utf-8') as f:
        pattern_data = json.load(f)
    
    # 读取完整的验证集（用于获取所有样本）
    data_file = r"d:\DFT\electrocatalytic_db\data\instruction_tuning_data_json.json"
    
    with open(data_file, 'r', encoding='utf-8') as f:
        full_data = json.load(f)
    
    # 重新运行词汇表匹配以获取所有样本的结果
    from baseline_pattern_matching import pattern_matching_extract
    
    all_results = []
    for item in full_data:
        input_text = item['input']
        reference = json.loads(item['output'])
        prediction = pattern_matching_extract(input_text)
        
        all_results.append({
            'reference': reference,
            'prediction': prediction
        })
    
    # 计算每个字段的指标
    fields = ['materials', 'products', 'efficiency']
    metrics_by_field = {}
    
    for field in fields:
        precisions = []
        recalls = []
        f1s = []
        exact_matches = []
        
        for result in all_results:
            ref = result['reference'].get(field, [])
            pred = result['prediction'].get(field, [])
            
            m = compute_metrics(ref, pred)
            precisions.append(m['precision'])
            recalls.append(m['recall'])
            f1s.append(m['f1'])
            exact_matches.append(m['exact_match'])
        
        metrics_by_field[field] = {
            'precision': sum(precisions) / len(precisions),
            'recall': sum(recalls) / len(recalls),
            'f1': sum(f1s) / len(f1s),
            'exact_match': sum(exact_matches) / len(exact_matches)
        }
    
    return metrics_by_field, len(all_results)

def create_comparison_table():
    """
    创建对比表格
    """
    print("Evaluating Pattern Matching method...")
    pattern_metrics, total_samples = evaluate_pattern_matching()
    
    # 读取 LoRA 模型的结果
    lora_file = r"d:\DFT\electrocatalytic_db\reports\lora_field_eval_json_2026-02-10.json"
    
    with open(lora_file, 'r', encoding='utf-8') as f:
        lora_data = json.load(f)
    
    lora_metrics = lora_data['metrics']
    
    # 创建对比报告
    report = []
    report.append("# Quantitative Comparison: Pattern Matching vs LoRA-LLM")
    report.append(f"\nTotal validation samples: {total_samples}\n")
    report.append("## Performance Metrics\n")
    
    # 表格头
    report.append("| Field | Method | Precision | Recall | F1 | Exact Match |")
    report.append("|:------|:-------|----------:|-------:|---:|------------:|")
    
    fields = ['materials', 'products', 'efficiency']
    
    for field in fields:
        # Pattern Matching
        pm = pattern_metrics[field]
        report.append(f"| {field} | Pattern Matching | {pm['precision']:.4f} | {pm['recall']:.4f} | {pm['f1']:.4f} | {pm['exact_match']:.4f} |")
        
        # LoRA-LLM
        lm = lora_metrics[field]
        report.append(f"| {field} | **LoRA-LLM** | **{lm['precision_micro']:.4f}** | **{lm['recall_micro']:.4f}** | **{lm['f1_micro']:.4f}** | **{lm['exact_match_rate']:.4f}** |")
        report.append("|  |  |  |  |  |  |")  # 空行分隔
    
    # 计算平均提升
    report.append("\n## Average Improvement (LoRA-LLM vs Pattern Matching)\n")
    
    for field in fields:
        pm = pattern_metrics[field]
        lm = lora_metrics[field]
        
        f1_improvement = ((lm['f1_micro'] - pm['f1']) / pm['f1'] * 100) if pm['f1'] > 0 else float('inf')
        em_improvement = ((lm['exact_match_rate'] - pm['exact_match']) / pm['exact_match'] * 100) if pm['exact_match'] > 0 else float('inf')
        
        report.append(f"- **{field}**:")
        report.append(f"  - F1 improvement: {f1_improvement:+.1f}%" if f1_improvement != float('inf') else f"  - F1 improvement: N/A (baseline = 0)")
        report.append(f"  - EM improvement: {em_improvement:+.1f}%" if em_improvement != float('inf') else f"  - EM improvement: N/A (baseline = 0)")
    
    # 保存报告
    output_file = r"d:\DFT\electrocatalytic_db\reports\quantitative_comparison.md"
    
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(report))
    
    print(f"\nComparison report saved to: {output_file}")
    print("\n" + '\n'.join(report))

if __name__ == "__main__":
    create_comparison_table()
