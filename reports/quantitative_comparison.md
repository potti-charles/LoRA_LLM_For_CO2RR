# Quantitative Comparison: Pattern Matching vs LoRA-LLM

Total validation samples: 767

## Performance Metrics

| Field | Method | Precision | Recall | F1 | Exact Match |
|:------|:-------|----------:|-------:|---:|------------:|
| materials | Pattern Matching | 0.3408 | 0.5686 | 0.3712 | 0.0169 |
| materials | **LoRA-LLM** | **0.6142** | **0.3887** | **0.4761** | **0.4286** |
|  |  |  |  |  |  |
| products | Pattern Matching | 0.2561 | 0.1809 | 0.1488 | 0.0000 |
| products | **LoRA-LLM** | **0.2145** | **0.2518** | **0.2317** | **0.0584** |
|  |  |  |  |  |  |
| efficiency | Pattern Matching | 0.4718 | 0.4864 | 0.4226 | 0.4250 |
| efficiency | **LoRA-LLM** | **0.4791** | **0.4468** | **0.4624** | **0.4026** |
|  |  |  |  |  |  |

## Average Improvement (LoRA-LLM vs Pattern Matching)

- **materials**:
  - F1 improvement: +28.3%
  - EM improvement: +2428.7%
- **products**:
  - F1 improvement: +55.7%
  - EM improvement: N/A (baseline = 0)
- **efficiency**:
  - F1 improvement: +9.4%
  - EM improvement: -5.3%