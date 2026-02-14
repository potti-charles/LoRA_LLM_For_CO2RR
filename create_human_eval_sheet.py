import json
import random
import csv

def create_human_evaluation_sheet():
    """
    从完整的评估结果中抽取样本，生成人工评估表格
    """
    # 读取完整的评估结果
    eval_file = r"d:\DFT\electrocatalytic_db\reports\lora_field_eval_json_full.json"
    
    try:
        with open(eval_file, 'r', encoding='utf-8') as f:
            eval_data = json.load(f)
    except FileNotFoundError:
        print(f"Full evaluation file not found. Please run the full evaluation first.")
        print("Trying alternative file...")
        # 尝试使用部分结果
        eval_file = r"d:\DFT\electrocatalytic_db\reports\lora_field_eval_json_2026-02-10.json"
        with open(eval_file, 'r', encoding='utf-8') as f:
            eval_data = json.load(f)
    
    # 获取所有样本
    all_examples = eval_data.get('examples', [])
    
    if len(all_examples) == 0:
        print("No examples found in evaluation file!")
        return
    
    # 抽样
    sample_size = min(50, len(all_examples))
    random.seed(42)
    sampled_examples = random.sample(all_examples, sample_size)
    
    print(f"Sampled {sample_size} examples from {len(all_examples)} total.")
    
    # 准备 CSV 数据
    csv_data = []
    csv_data.append([
        "Sample_ID",
        "Field",
        "Input_Text",
        "Reference_Answer",
        "Model_Prediction",
        "Auto_F1",
        "Human_Rating",
        "Notes"
    ])
    
    for idx, example in enumerate(sampled_examples, 1):
        # 解析参考答案
        try:
            if isinstance(example.get('reference'), str):
                reference = json.loads(example['reference'])
            else:
                reference = example.get('reference', {})
        except:
            reference = {}
        
        # 解析预测结果
        prediction_str = example.get('prediction', '{}')
        prediction_str = prediction_str.replace('<|end|>', '').strip()
        
        try:
            prediction = json.loads(prediction_str)
        except:
            prediction = {}
        
        # 获取输入文本
        instruction = example.get('instruction', '')
        input_text = instruction[:150] + "..." if len(instruction) > 150 else instruction
        
        # 获取字段分数
        field_scores = example.get('field_scores', {})
        
        # 为每个字段创建一行
        for field in ['materials', 'products', 'efficiency']:
            ref_value = reference.get(field, [])
            pred_value = prediction.get(field, [])
            
            # 转换为字符串
            ref_str = ', '.join(ref_value) if isinstance(ref_value, list) else str(ref_value)
            pred_str = ', '.join(pred_value) if isinstance(pred_value, list) else str(pred_value)
            
            # 获取自动评分
            auto_f1 = field_scores.get(field, {}).get('f1', 0.0) if field_scores else 0.0
            
            csv_data.append([
                f"{idx}",
                field.capitalize(),
                input_text if field == 'materials' else "",  # 只在第一个字段显示输入
                ref_str,
                pred_str,
                f"{auto_f1:.2f}",
                "",  # 人工评分（待填写）
                ""   # 备注（待填写）
            ])
    
    # 保存为 CSV
    output_csv = r"d:\DFT\electrocatalytic_db\reports\human_evaluation_sheet.csv"
    
    with open(output_csv, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerows(csv_data)
    
    print(f"\n✓ Human evaluation sheet created: {output_csv}")
    print(f"  Total samples: {sample_size}")
    print(f"  Total rows: {len(csv_data) - 1} (3 fields × {sample_size} samples)")
    
    # 创建使用说明
    print("\n" + "="*60)
    print("INSTRUCTIONS FOR HUMAN EVALUATION")
    print("="*60)
    print("\n1. Open the CSV file in Excel or Google Sheets")
    print("\n2. For each row, compare 'Model_Prediction' with 'Reference_Answer'")
    print("\n3. In the 'Human_Rating' column, enter one of:")
    print("   ✓ = Correct (prediction is accurate or acceptable)")
    print("   ~ = Partial (captures some info but incomplete)")
    print("   ✗ = Wrong (incorrect or irrelevant)")
    print("\n4. Use 'Notes' column for comments (optional)")
    print("\n5. Calculate accuracy:")
    print("   Accuracy = (✓ count) / (total rows)")
    print("   Acceptable = (✓ + ~) / (total rows)")
    print("="*60)

if __name__ == "__main__":
    create_human_evaluation_sheet()
