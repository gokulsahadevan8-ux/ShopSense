# ShopSense M4 Retrieval Evaluation

Timestamp: 2026-11-16T14:24:34

Top K: 5

Evaluation unit: unique source documents.

Cases without expected source documents are excluded from aggregate retrieval metrics.

| Method | Evaluated | Excluded | Precision@5 | Recall@5 | MRR |
|---|---:|---:|---:|---:|---:|
| dense_baseline | 19 | 1 | 0.253 | 0.754 | 0.789 |
| hybrid_with_reranking | 19 | 1 | 0.253 | 0.746 | 0.789 |
