# 评分表使用说明

## 文件

- 评分表：`reports/human_eval_sheet.csv`（用 Excel 打开）
- 评分标准详细文档：`reports/human_evaluation_guide.md`

## 列说明

| 列名 | 含义 | 是否需要填写 |
|------|------|-------------|
| 序号 | 样本编号（1-80） | 不需要 |
| materials_ref | 标注的材料（正确答案） | 不需要 |
| materials_pred | 模型预测的材料 | 不需要 |
| materials_auto_f1 | 自动评估的 F1 分数 | 不需要 |
| **materials_human** | **你的评分** | **填 0、1 或 2** |
| products_ref | 标注的产物（正确答案） | 不需要 |
| products_pred | 模型预测的产物 | 不需要 |
| products_auto_f1 | 自动评估的 F1 分数 | 不需要 |
| **products_human** | **你的评分** | **填 0、1 或 2** |
| efficiency_ref | 标注的法拉第效率（正确答案） | 不需要 |
| efficiency_pred | 模型预测的法拉第效率 | 不需要 |
| efficiency_auto_f1 | 自动评估的 F1 分数 | 不需要 |
| **efficiency_human** | **你的评分** | **填 0、1 或 2** |
| 备注 | 可选，记录特殊情况 | 按需填写 |

只需要填写 **materials_human**、**products_human**、**efficiency_human** 三列。

## 评分规则

每个字段独立打分，标准如下：

| 分数 | 含义 |
|------|------|
| **2** | 正确 — 模型输出在化学语义上等价于标注，可直接用于数据库 |
| **1** | 部分正确 — 抓到了核心信息，但有遗漏或多余 |
| **0** | 错误 — 完全错误、幻觉、或该有值却返回空 |

## 逐行操作示例

### 第 1 行

```
materials_ref:  copper-modified boron-doped diamond electrodes
materials_pred: copper-modified boron-doped diamond
auto_f1: 0.91
```

判断：pred 只少了 "electrodes" 一词，材料主体完全正确 → 填 **2**

```
products_ref:  copper-modified boron-doped diamond
products_pred: C-2/C-3 species
auto_f1: 0.0
```

判断：ref 本身看起来不像产物（可能是标注问题），pred 给出了 C-2/C-3 species。需要结合化学知识判断：如果原文确实讨论了 C2/C3 产物，填 **1** 或 **2**；如果是幻觉，填 **0**。在备注列记录你的判断依据。

```
efficiency_ref:  42.4%
efficiency_pred: 42.4%
auto_f1: 1.0
```

判断：完全一致 → 填 **2**

### 第 2 行

```
materials_ref:  Cu Modified TiO2
materials_pred: Cu
```

判断：只提取了 Cu，漏了 TiO2 → 填 **1**

```
efficiency_ref:  70%
efficiency_pred: (空)
```

判断：标注有值但模型没提取 → 填 **0**

### 第 3 行

```
efficiency_ref:  85%
efficiency_pred: 85% at -2.8 V
```

判断：核心数值 85% 正确，多了电压条件但不算错误 → 填 **2**

## 常见判断要点

1. **大小写不影响评分**：`Formic Acid` = `formic acid` → 给 2
2. **化学式与英文名等价**：`HCOOH` = `formic acid`，`CuZn` = `copper-zinc` → 给 2
3. **ref 中混入描述性长句**：有些标注的 products 字段包含整段句子而非产物名称。如果模型只提取了产物名（如 `CO`），这反而更精准 → 给 2
4. **模型多输出了额外条件**：如 ref 是 `59%`，pred 是 `59% for C2 products at -1.2V`，核心值正确 → 给 2
5. **两者都为空**：说明原文没有该信息，模型正确识别 → 给 2
6. **不确定时**：在备注列写明原因，评分时偏保守（给 1 而非 2）

## 评分完成后

保存 CSV，然后运行以下命令统计结果：

```bash
python -c "
import csv
scores = {'materials': [], 'products': [], 'efficiency': []}
with open('reports/human_eval_sheet.csv', encoding='utf-8-sig') as f:
    reader = csv.DictReader(f)
    for row in reader:
        for field in scores:
            val = row[f'{field}_human'].strip()
            if val != '':
                scores[field].append(int(val))

print('Field           | Avg   | Correct(=2) | Usable(>=1)')
print('----------------|-------|-------------|------------')
for field, vals in scores.items():
    n = len(vals)
    avg = sum(vals) / n
    correct = sum(1 for v in vals if v == 2) / n * 100
    usable = sum(1 for v in vals if v >= 1) / n * 100
    print(f'{field:15s} | {avg:.2f}  | {correct:5.1f}%      | {usable:5.1f}%')
"
```

输出的 Correct 和 Usable 就是论文 3.3 节表格中 Human Accuracy 和 Human Usability 的值。
