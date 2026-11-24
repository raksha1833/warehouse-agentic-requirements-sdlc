# Evaluation Report

Run with the offline mock LLM for reproducibility (`LLM_PROVIDER=mock`). Requirement extraction is scored against hand-authored gold-standard requirement themes using TF-IDF cosine similarity (match threshold: 0.15), not exact string matching.

| Scenario | Requirements Produced | Precision | Recall | F1 | SDLC Recommended | Agreement |
|---|---|---|---|---|---|---|
| Smart warehouse / inventory tracking | 8 | 1.00 | 0.88 | 0.93 | Agile-DevSecOps hybrid | Yes |
| Production scheduling | 8 | 1.00 | 0.88 | 0.93 | Agile-DevSecOps hybrid | Yes |
| Supplier and vendor management | 8 | 1.00 | 1.00 | 1.00 | Agile-DevSecOps hybrid | No |
| Quality control and inspection tracking | 8 | 1.00 | 1.00 | 1.00 | Agile-DevSecOps hybrid | Yes |

**Average precision:** 1.00  
**Average recall:** 0.94  
**Average F1:** 0.97  
**SDLC agreement rate:** 0.75