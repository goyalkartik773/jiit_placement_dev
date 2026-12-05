# Retrieval Ablation Comparison

Identical benchmark (sha256 `8bc87ee9e055e7af0cb04b3744d58e7925f50608fe38225498d0eb6f5329f231`), gold builder, session `2026-27`, candidate pool 100, final depth 20, fresh retriever per mode, no result caching. Single-signal modes (BM25/dense) use no fusion and no metadata boosts; the QI mode runs the full router (hints + ambiguity/refusal behaviour).

| Metric | BM25 only | Dense only | Hybrid (no hints) | Hybrid + QI hints |
|---|---:|---:|---:|---:|
| Recall@5 | 0.232 | 0.3034 | 0.3152 | 0.3257 |
| Recall@10 | 0.3758 | 0.421 | 0.4367 | 0.4783 |
| Recall@15 | 0.4648 | 0.501 | 0.509 | 0.5465 |
| Recall@20 | 0.5446 | 0.5433 | 0.5571 | 0.5789 |
| Precision@5 | 0.2427 | 0.3191 | 0.3416 | 0.3618 |
| MRR@5 | 0.5142 | 0.6665 | 0.6522 | 0.5826 |
| Hit@5 | 0.6966 | 0.9438 | 0.8989 | 0.8202 |
| Coverage@20 | 0.5054 | 0.5054 | 0.5199 | 0.565 |
| Coverage@50 | 0.7148 | 0.6986 | 0.731 | 0.6913 |
| Coverage@100 | 0.8574 | 0.8357 | 0.8971 | 0.7834 |
| Questions zero-gold@100 | 2/89 | 1/89 | 0/89 | 10/89 |
| Rule R@20 | 0.5048 | 0.3314 | 0.4176 | 0.4425 |
| Relationship R@20 | 0.1364 | 0.2159 | 0.1742 | 0.2689 |
| Function R@20 | 0.4882 | 0.3471 | 0.4882 | 0.3294 |
| Table R@20 | 0.6051 | 0.6648 | 0.678 | 0.6686 |
| Intent R@20 | 0.7255 | 0.8569 | 0.7922 | 0.8039 |
| Join-path accuracy | 0.1333 | 0.2 | 0.1333 | 0.2667 |
| Join-path success | 2/15 | 3/15 | 2/15 | 4/15 |
| Unanswerable rejection | 0.8421 | 0.7895 | 0.7895 | 0.9474 |
| Answerable false-refusals | 3 | 2 | 3 | 1 |
| Unsupported false-acceptances | 3 | 4 | 4 | 1 |
| Latency avg ms | 0.78 | 192.16 | 51.66 | 114.79 |
| Latency p50 ms | 0.68 | 38.24 | 51.39 | 122.19 |
| Latency p95 ms | 1.46 | 61.46 | 96.07 | 208.04 |

Notes:

- `hybrid_with_hints` runs the full Query Understanding pipeline: ambiguous questions receive a clarification and no retrieval (by design), so their recall is 0 there.
- Candidate coverage is measured from a separate top-100 pass with the same candidate pool.
- `headline_vs_deep_top20_mismatches` is 0 for single-query modes. In QI mode it can be >0 (39/89 here) because the router merges multiple sub-query result lists; the merge order depends on each sub-query's retrieval depth, so the deep pass can reshuffle the top 20. Headline metrics always use the headline pass; coverage metrics always use the deep pass — the two are never mixed within a metric.
- Per-question results are stored inside each `*.json` for failure comparison.
