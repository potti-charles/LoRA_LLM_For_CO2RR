import re
import json

# 预定义词汇表 (从 corpus_process.py 中提取的典型材料和产物)
MATERIAL_KEYWORDS = [
    'Cu', 'CuO', 'CuOx', 'Cu2O', 'Copper', 'copper',
    'Au', 'Ag', 'Pd', 'Pt', 'Ni', 'Co', 'Fe',
    'Cu-Zn', 'Cu-Sn', 'Cu-Bi', 'CuZn', 'CuSn', 'CuBi',
    'Cu2Sb', 'CuAg', 'CuAu',
    'nanoparticle', 'nanowire', 'nanosheet', 'nanoneedle',
    'oxide', 'alloy', 'composite', 'catalyst'
]

PRODUCT_KEYWORDS = [
    'CO', 'CO2', 'CH4', 'C2H4', 'C2H6', 'ethylene', 'ethanol',
    'formate', 'formic acid', 'HCOOH', 'HCOO-',
    'methane', 'ethane', 'propane',
    'acetate', 'propanol', 'butanol'
]

EFFICIENCY_PATTERNS = [
    r'(\d+\.?\d*)\s*%',  # 匹配 "80%", "80.5%"
    r'FE[:\s]*(\d+\.?\d*)\s*%',  # 匹配 "FE: 80%"
    r'Faradaic efficiency[:\s]*(\d+\.?\d*)\s*%',  # 匹配 "Faradaic efficiency: 80%"
]

def pattern_matching_extract(text):
    """
    使用简单的词汇表匹配和正则表达式提取实体
    """
    results = {
        "materials": [],
        "products": [],
        "efficiency": []
    }
    
    # 材料匹配 (简单的字符串查找)
    for keyword in MATERIAL_KEYWORDS:
        # 使用单词边界匹配，避免部分匹配
        pattern = r'\b' + re.escape(keyword) + r'\b'
        if re.search(pattern, text, re.IGNORECASE):
            if keyword not in results["materials"]:
                results["materials"].append(keyword)
    
    # 产物匹配
    for keyword in PRODUCT_KEYWORDS:
        pattern = r'\b' + re.escape(keyword) + r'\b'
        if re.search(pattern, text, re.IGNORECASE):
            if keyword not in results["products"]:
                results["products"].append(keyword)
    
    # 效率匹配 (正则表达式)
    for pattern in EFFICIENCY_PATTERNS:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            efficiency_str = f"{match}%"
            if efficiency_str not in results["efficiency"]:
                results["efficiency"].append(efficiency_str)
    
    return results

def evaluate_on_validation_set(data_file, output_file):
    """
    在验证集上运行词汇表匹配，并与参考答案对比
    """
    print(f"Loading validation data from {data_file}...")
    
    with open(data_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    results = []
    total_samples = len(data)
    
    for i, item in enumerate(data):
        input_text = item['input']
        reference = json.loads(item['output'])
        
        # 运行词汇表匹配
        prediction = pattern_matching_extract(input_text)
        
        # 记录结果
        results.append({
            "input": input_text[:200] + "..." if len(input_text) > 200 else input_text,
            "reference": reference,
            "prediction": prediction
        })
        
        if (i + 1) % 50 == 0:
            print(f"Processed {i + 1}/{total_samples} samples...")
    
    # 保存结果
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump({
            "method": "Pattern Matching (Vocabulary + Regex)",
            "total_samples": total_samples,
            "results": results[:20]  # 只保存前20个样本用于展示
        }, f, indent=2, ensure_ascii=False)
    
    print(f"\nResults saved to {output_file}")
    print(f"Total samples processed: {total_samples}")

if __name__ == "__main__":
    # 测试单个句子
    test_sentence = """
    Copper-Bismuth alloy nanoparticles were synthesized via electrodeposition. 
    The catalyst achieved 95% Faradaic efficiency for formate production at -0.93 V.
    """
    
    print("=== Pattern Matching Demo ===")
    print(f"Input: {test_sentence.strip()}")
    print(f"\nExtracted entities:")
    result = pattern_matching_extract(test_sentence)
    print(json.dumps(result, indent=2))
    
    # 在验证集上评估
    print("\n=== Evaluating on validation set ===")
    data_file = r"d:\DFT\electrocatalytic_db\data\instruction_tuning_data_json.json"
    output_file = r"d:\DFT\electrocatalytic_db\reports\baseline_pattern_matching_results.json"
    
    try:
        evaluate_on_validation_set(data_file, output_file)
    except FileNotFoundError:
        print(f"Data file not found: {data_file}")
        print("Please make sure the validation data exists.")
