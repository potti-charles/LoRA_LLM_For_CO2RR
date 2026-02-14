# 人工评估操作指南

本文档描述如何对 LoRA 微调模型的推理结果进行人工（专家）评估，用于论文第 3.3 节。

## 1. 评估目标

自动评估（`evaluate_lora_fields.py`）使用 token 级精确匹配来打分，对格式差异极其敏感。例如标注写 `copper-zinc`、模型输出 `CuZn`，自动评估判 F1=0，但化学上完全等价。

人工评估的目标是：由领域专家从**化学语义**角度判断模型输出是否正确，得到一个更能反映模型实际可用性的指标。

论文中的预期结论形式：*"自动精确匹配率为 X%，但经领域专家语义评估，实际可用率达到 Y%。"*

## 2. 数据来源

评估数据文件：`reports/lora_field_eval_json_full.json`

该文件包含 154 条验证样本，每条结构如下：

```json
{
  "instruction": "Extract electrocatalyst information from the text...",
  "reference": "{\"materials\": [...], \"products\": [...], \"efficiency\": [...]}",
  "prediction": "{\"materials\": [...], \"products\": [...], \"efficiency\": [...]}",
  "field_scores": {
    "materials": {"ref": "...", "pred": "...", "f1": 0.0},
    "products": {"ref": "...", "pred": "...", "f1": 0.0},
    "efficiency": {"ref": "...", "pred": "...", "f1": 0.0}
  }
}
```

其中：
- `reference`：标注答案（Gold Standard）
- `prediction`：模型输出
- `field_scores` 中的 `ref` 和 `pred`：每个字段的标注值和预测值（已拆分，方便直接对比）

## 3. 抽样方法

从 154 条中随机抽取 80 条进行人工评估。抽样脚本：

```python
import json
import random

random.seed(42)
data = json.load(open("reports/lora_field_eval_json_full.json", encoding="utf-8"))
examples = data["examples"]
sample = random.sample(examples, 80)

# 保存抽样结果
with open("reports/human_eval_sample.json", "w", encoding="utf-8") as f:
    json.dump(sample, f, ensure_ascii=False, indent=2)
print(f"已抽取 {len(sample)} 条样本")
```

## 4. 评分标准

对每条样本的 **materials**、**products**、**efficiency** 三个字段分别打分。

### 4.1 三级评分制

| 分数 | 含义 | 判断依据 |
|------|------|----------|
| **2** | 正确 | 模型输出在化学语义上与标注等价，可直接用于数据库 |
| **1** | 部分正确 | 提取到了核心信息，但存在遗漏、多余或轻微偏差 |
| **0** | 错误 | 完全错误、严重幻觉、或该提取的字段返回了空值 |

### 4.2 各字段的具体判断规则

**Materials 字段：**

| 情形 | 示例 | 分数 |
|------|------|------|
| 完全一致 | ref=`Cu2Sb`, pred=`Cu2Sb` | 2 |
| 化学等价写法 | ref=`copper-zinc`, pred=`CuZn` | 2 |
| 包含核心材料但多了修饰语 | ref=`Cu`, pred=`Cu (100) facet-enhanced ionic liquid/copper hybrid catalysis` | 1 |
| 只提取了部分组分 | ref=`Cu Modified TiO2`, pred=`Cu` | 1 |
| 完全错误的材料 | ref=`Ag`, pred=`Cu` | 0 |

**Products 字段：**

| 情形 | 示例 | 分数 |
|------|------|------|
| 产物名称正确 | ref=`Formic Acid`, pred=`formic acid` | 2 |
| 化学式与名称等价 | ref=`HCOOH`, pred=`formic acid` | 2 |
| 提取到主要产物但漏了次要产物 | ref=`CO, CH4`, pred=`CO` | 1 |
| 标注中混入了描述性句子，模型只抽了产物名 | ref=`CO, The improving selectivity...`, pred=`CO` | 2（模型的提取反而更精准） |
| 模型输出了原文中不存在的产物 | ref=`(空)`, pred=`Ethanol` | 0（幻觉） |

**Efficiency 字段：**

| 情形 | 示例 | 分数 |
|------|------|------|
| 数值完全一致 | ref=`86.5%`, pred=`86.5%` | 2 |
| 核心数值正确但缺少附加条件 | ref=`95% at -0.93 V vs RHE`, pred=`95%` | 2 |
| 数值正确但包含额外描述 | ref=`59%`, pred=`59% FE for multicarbon products at -1.2 V` | 2 |
| 数值错误 | ref=`25%`, pred=`9.2` | 0 |
| 标注有值但模型返回空 | ref=`70%`, pred=`(空)` | 0 |
| 标注为空且模型也返回空 | ref=`(空)`, pred=`(空)` | 2 |

### 4.3 特殊情况处理

- **标注本身有问题**（如 products 字段混入了描述性长句而非产物名称）：以化学事实为准，不惩罚模型的合理提取。在备注列记录"标注质量问题"。
- **模型输出包含 `<|end|>` 等特殊 token**：忽略这些 token，只看有效内容。
- **大小写差异**（如 `Formic Acid` vs `formic acid`）：视为正确，给 2 分。

## 5. 评分表格模板

建议使用 Excel 或 CSV，格式如下：

| 序号 | materials_ref | materials_pred | materials_auto_f1 | materials_human | products_ref | products_pred | products_auto_f1 | products_human | efficiency_ref | efficiency_pred | efficiency_auto_f1 | efficiency_human | 备注 |
|------|-------------|--------------|-------------------|-----------------|-------------|-------------|-------------------|-----------------|---------------|----------------|---------------------|------------------|------|
| 1 | Copper-Bismuth | Copper-Bismuth | 1.0 | 2 | Microspheres, Formate | formate | 0.67 | 1 | 95% at -0.93V vs RHE | 95% | 0.18 | 2 | efficiency标注含冗余描述 |
| 2 | Cu | Cu | 1.0 | 2 | Formic Acid | formic acid | 1.0 | 2 | (空) | (空) | 0.0 | 2 | |
| 3 | copper-zinc | CuZn | 0.0 | 2 | (空) | Ethanol, Ethylene | 0.0 | 0 | 25% | 9.2 | 0.0 | 0 | materials化学等价; products幻觉 |

可以用以下脚本自动生成空白评分表：

```python
import csv
import json

data = json.load(open("reports/human_eval_sample.json", encoding="utf-8"))

with open("reports/human_eval_sheet.csv", "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f)
    writer.writerow([
        "序号",
        "materials_ref", "materials_pred", "materials_auto_f1", "materials_human",
        "products_ref", "products_pred", "products_auto_f1", "products_human",
        "efficiency_ref", "efficiency_pred", "efficiency_auto_f1", "efficiency_human",
        "备注"
    ])
    for i, ex in enumerate(data, 1):
        fs = ex["field_scores"]
        writer.writerow([
            i,
            fs["materials"]["ref"], fs["materials"]["pred"], fs["materials"]["f1"], "",
            fs["products"]["ref"], fs["products"]["pred"], fs["products"]["f1"], "",
            fs["efficiency"]["ref"], fs["efficiency"]["pred"], fs["efficiency"]["f1"], "",
            ""
        ])

print("已生成 reports/human_eval_sheet.csv")
```

## 6. 统计与汇报

评分完成后，按以下方式统计：

```python
import csv

scores = {"materials": [], "products": [], "efficiency": []}
with open("reports/human_eval_sheet.csv", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    for row in reader:
        for field in scores:
            val = row[f"{field}_human"].strip()
            if val != "":
                scores[field].append(int(val))

for field, vals in scores.items():
    n = len(vals)
    avg = sum(vals) / n
    correct = sum(1 for v in vals if v == 2) / n * 100
    usable = sum(1 for v in vals if v >= 1) / n * 100
    print(f"{field}: 平均分={avg:.2f}, 完全正确率={correct:.1f}%, 可用率(>=1)={usable:.1f}%")
```

论文中需要报告的指标：

| 指标 | 含义 | 计算方式 |
|------|------|----------|
| 完全正确率 | 分数=2 的比例 | count(score==2) / N |
| 可用率 | 分数>=1 的比例 | count(score>=1) / N |
| 平均分 | 三级评分的均值 | sum(scores) / N |

建议在论文中以表格形式呈现：

| Field | Auto EM | Auto F1 | Human Accuracy | Human Usability |
|-------|---------|---------|----------------|-----------------|
| Materials | 0.43 | 0.48 | ?% | ?% |
| Products | 0.06 | 0.23 | ?% | ?% |
| Efficiency | 0.40 | 0.46 | ?% | ?% |

其中 Auto EM 和 Auto F1 来自 `reports/lora_json_round2_report_2026-02-10.md`，Human 列来自本次人工评估。

## 7. 操作步骤清单

1. 运行抽样脚本（第 3 节），生成 `reports/human_eval_sample.json`
2. 运行表格生成脚本（第 5 节），生成 `reports/human_eval_sheet.csv`
3. 用 Excel 打开 CSV，逐行对比 ref 和 pred，在 `*_human` 列填入 0/1/2
4. 遇到不确定的情况，在"备注"列记录原因
5. 填写完毕后运行统计脚本（第 6 节），得到各字段的正确率和可用率
6. 将结果填入论文 3.3 节的表格
