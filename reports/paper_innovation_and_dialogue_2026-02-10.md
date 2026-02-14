# 论文写作草稿 + 对话记录（2026-02-10）

## 一、可直接用于论文的创新点写法（中文）

### 1) 研究定位
本文关注电催化文献中的结构化信息抽取任务，目标是从非结构化文本中稳定提取催化剂材料（materials）、产物（products）与效率指标（efficiency），并为后续“最优催化剂预测”提供高质量结构化数据输入。

### 2) 方法创新
1. 提出面向电催化文献的领域指令微调方案，在小参数基座模型上采用 LoRA 进行参数高效训练。  
2. 将输出目标从自由文本重构为严格 JSON 结构（固定键与数组值），显著提升结构化结果可解析性。  
3. 在推理阶段引入“JSON 校验 + 自动重试”机制，降低格式错误传播到下游数据库与建模模块的风险。  

### 3) 工程与系统创新
1. 构建了可复现的端到端管线：数据转换 -> LoRA 微调 -> 字段级评估 -> 稳定推理。  
2. 在低计算成本条件下实现领域任务可用性能，具备部署和批处理扩展价值。  

### 4) 实验结论建议表述
推荐使用以下审稿友好表述，避免绝对化结论：
- 在本领域基准任务上，所提 LoRA 模型在结构化抽取指标上优于或可比于通用大模型基线。  
- 所提方法在准确性-成本权衡方面更优，尤其在结构化输出稳定性方面具有明显优势。  

### 5) 不建议写法
- 不建议写“本模型全面优于更大参数模型”。  
- 建议写“在电催化信息抽取这一特定任务与数据分布下，表现更优/更高效”。  

---

## 二、Paper-ready English Draft

### 1) Positioning
This work targets structured information extraction from electrocatalysis literature. We extract `materials`, `products`, and `efficiency` from unstructured text and use the outputs as structured inputs for downstream catalyst ranking.

### 2) Method Contributions
1. A domain-specific instruction-tuning pipeline with parameter-efficient LoRA fine-tuning on a compact base LLM.  
2. Reformulating free-form outputs into strict JSON schema (fixed keys with list values), improving machine-readability and evaluation consistency.  
3. A robust inference strategy with JSON validation and automatic retry, reducing formatting failures in production extraction.

### 3) System Contributions
1. An end-to-end reproducible workflow: data conversion -> LoRA training -> field-level evaluation -> robust inference.  
2. Strong practical utility under limited compute budget, with favorable deployability and scalability.

### 4) Safer Claim Wording
- “Outperforms (or matches) larger general-purpose models on this domain-specific benchmark.”  
- “Provides a better accuracy-cost tradeoff for structured extraction in electrocatalysis literature.”

---

## 三、本次对话记录（关键版）

> 用户：现在的 `finetune_lora.py` 是一个微调 TinyLlama 的脚本，请帮我运行，如果有问题请修复。  
> 助手：定位并运行脚本，修复 `trl` 接口兼容问题（`SFTConfig` / `processing_class`），复跑。  

> 用户：大概需要多久能训练完成？  
> 助手：给出按数据规模与显卡估算的训练时间区间。  

> 用户：请继续微调，之前的已经被打断了吗，为什么？  
> 助手：确认是运行超时导致中断而非报错；检测到已有 `checkpoint-100/200`，增加自动断点续训并继续训练完成。  

> 用户：全部训练完了吗，结果怎么样？  
> 助手：确认训练完成，说明当前训练指标与产物路径，并建议做验证评估。  

> 用户：epoch 3 是什么意思？  
> 助手：解释 epoch=3 表示全数据学习 3 遍，不是只有 3 条数据。  

> 用户：给我一个评估报告。  
> 助手：完成字段评估并输出报告文件。  

> 用户：我下一步可以把训练目标改成“严格 JSON 输出”，再跑一轮微调。  
> 助手：实施第二轮：  
> 1) 新增数据转换脚本把标签转为 JSON；  
> 2) 修改训练提示词强制 JSON-only；  
> 3) 训练新模型 `lora_checkpoints_json`；  
> 4) JSON 模式评估并输出对比报告。  

> 用户：请解释什么是“推理阶段 JSON 校验+自动重试”。  
> 助手：说明生成后先做 JSON/schema 校验，失败则自动重试并强化提示，提升线上稳定性。  

> 用户：好的，请继续。  
> 助手：新增 `inference_lora_json.py`，实现 JSON 校验与自动重试，并用样例验证成功。  

> 用户：现在经过微调的模型我怎么使用？  
> 助手：给出单条推理命令和常用参数。  

> 用户：LoRA 后模型能不能比更大参数模型更强？论文里怎么写创新点？  
> 助手：给出审稿友好写法：在“特定领域任务”上优于通用大模型基线，并强调准确性-成本与结构化稳定性优势。  

> 用户：请继续，并把以上对话写到一个 md 文件里面。  
> 助手：完成本文件写入。  

---

## 四、本次相关主要文件

- `finetune_lora.py`
- `convert_instruction_outputs_to_json.py`
- `evaluate_lora_fields.py`
- `inference_lora_json.py`
- `reports/lora_json_round2_report_2026-02-10.md`
- `reports/lora_field_eval_json_2026-02-10.json`

