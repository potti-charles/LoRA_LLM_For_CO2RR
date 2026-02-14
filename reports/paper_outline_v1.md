# Electrocatalysis AI Paper Outline (V1)

## 论文标题 (Title)
**Automated Knowledge Extraction from Electrocatalytic Literature using Fine-tuned Lightweight Large Language Models: A Cost-Effective Workflow for CO2 Reduction Catalyst Discovery**
*(基于微调轻量化大语言模型的电催化文献自动化知识提取：一种低成本的二氧化碳还原催化剂辅助挖掘流程)*

---

## 摘要 (Abstract)
*   **背景**：电催化二氧化碳还原 (CO2RR) 文献呈爆炸式增长，人工筛选效率极低。
*   **挑战**：传统 NER 方法难以处理复杂语义关联，且闭源大模型 (如 GPT-4) 存在成本过高和数据隐私问题。
*   **方法**：提出一种基于 TinyLlama-1.1B 的轻量化方案，通过 LoRA 技术对 700 多条专家标注数据进行指令微调 (Instruction Tuning)，并在此过程中强制模型执行结构化 JSON 输出。
*   **结果**：模型在材料、方法和效率字段表现出卓越的抽取能力，特别是在“法拉第效率”字段的精确匹配度上实现了跨越式提升（从 0% 提升至 40% 以上）。
*   **意义**：该流程为中小规模实验室提供了自动化文献挖掘的“普惠级/低成本”方案，降低了科研辅助 AI 的门槛。

---

## 1. 引言 (Introduction)
*   **研究背景**：CO2RR 催化剂的多样性与复杂性。
*   **核心痛点**：PDF 格式下的非结构化数据难以直接利用，数据清洗成为科研瓶颈。
*   **本文贡献**：
    1. 建立了一套端到端的开源模型处理管线。
    2. 证明了 1.1B 参数的小型模型在通过指令微调后，在特定化学领域具有极高的可用性。
    3. 设计了针对化学实体的 JSON 约束微调策略。

---

## 2. 研究方法 (Methodology)
*   **2.1 数据工程 (Data Engineering)**：
    *   介绍原本用于训练 NER 的 `Gold Corpus`。
    *   详解如何将标记偏移量 (Offsets) 转换为大模型指令集 (Instruction-Input-Output JSON)。
*   **2.2 模型训练 (Training Strategy)**：
    *   **架构**：TinyLlama-1.1B + Hugging Face Transformers。
    *   **算法**：LoRA (Low-Rank Adaptation)。
    *   **多阶段优化**：对比自然语言抽取与“严格 JSON (Strict JSON)”约束微调的优劣。

---

## 3. 结果与讨论 (Results & Discussion)
*   **3.1 性能指标评估**：
    *   对比 F1-Score 与 Exact Match (EM)。
    *   特别强调第二轮 JSON 微调对“效率指标”提取准确性的革命性改进。
*   **3.2 错误模式分析 (Error Analysis)**：
    *   探讨长化学式识别中的字符敏感性。
    *   分析模型在区分“目标产物”与“竞争产物”时的逻辑判定。
*   **3.3 专家验证 (Expert/Human Validation)**：
    *   展示人工打分结果（相比于死板的计算分数，人工验证通常更能体现模型的科研辅助价值）。

---

## 4. 应用案例：催化剂性能排行榜 (Case Study)
*   运行模型对新发表的（或现有 PDF 库）文献进行扫描。
*   展示生成的催化剂排行榜表格。
*   **知识发现**：讨论 AI 提取结果中所呈现的某种科学规律（如：特定负载策略与 FE 之间的正相关性）。

---

## 5. 结论 (Conclusion)
*   验证了轻量化 LLM 在本地科研任务中的高度可行性。
*   讨论了未来将该工作流应用到 OER/HER 等更广泛电催化领域的可能性。

---

## 附录：核心卖点与发文策略 (Special Advice)

1.  **突出“低门槛/普惠级”**：强调只需要一张消费级显卡（如 RTX 4060）即可在几分钟内完成训练和推理，这对于大多数化学课题组具有极大的吸引力。
2.  **数据可视化**：展示传统脚本提取失败 vs LLM 提取成功的对比 Case，视觉化展示 LLM 的智能性。
3.  **开源贡献**：如果可能，将处理脚本作为 Supplementary Material，增加文章的引用率。
