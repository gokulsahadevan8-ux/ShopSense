# ShopSense Retrieval Evaluation - Version 2

Evaluation uses the same golden set for all three methods. Each method retrieves up to 20 chunks; metrics are calculated on the top 5 unique source documents.

| Method | Evaluated cases | Precision@5 | Recall@5 | MRR |
|---|---:|---:|---:|---:|
| dense_baseline | 19 | 0.242 | 0.754 | 0.789 |
| hybrid_no_rerank | 19 | 0.242 | 0.746 | 0.765 |
| hybrid_with_reranking | 19 | 0.263 | 0.825 | 0.853 |

## Evaluation configuration

- Golden-set cases: 20
- Retrieved chunks per question: 20
- Unique source documents scored: 5
