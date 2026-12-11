### Retrieval ablation (test split, n=45 answerable questions)

| Chunking | Retriever | Hit@1 | Hit@5 | Recall@5 | Recall@10 | MRR | ms/query |
|---|---|---|---|---|---|---|---|
| verse | Dense only (bge-small) | 0.422 | 0.600 | 0.466 | 0.520 | 0.515 | 49 |
| verse | BM25 only | 0.333 | 0.600 | 0.459 | 0.498 | 0.449 | 24 |
| verse | Hybrid (RRF) | 0.356 | 0.689 | 0.519 | 0.558 | 0.495 | 62 |
| verse | Hybrid + rerank | 0.533 | 0.711 | 0.536 | 0.574 | 0.609 | 233 |
| verse | Hybrid + rerank + reference router | 0.578 | 0.733 | 0.558 | 0.596 | 0.642 | 235 |
| 3-verse window | Dense only (bge-small) | 0.111 | 0.400 | 0.305 | 0.408 | 0.226 | 55 |
| 3-verse window | BM25 only | 0.089 | 0.400 | 0.337 | 0.433 | 0.212 | 16 |
| 3-verse window | Hybrid (RRF) | 0.111 | 0.467 | 0.346 | 0.469 | 0.246 | 80 |
| 3-verse window | Hybrid + rerank | 0.222 | 0.644 | 0.529 | 0.588 | 0.387 | 356 |
| 3-verse window | Hybrid + rerank + reference router | 0.200 | 0.711 | 0.596 | 0.632 | 0.399 | 358 |
| verse + BSB search aid | Dense only (bge-small) | 0.444 | 0.733 | 0.526 | 0.587 | 0.579 | 26 |
| verse + BSB search aid | BM25 only | 0.378 | 0.644 | 0.465 | 0.534 | 0.482 | 30 |
| verse + BSB search aid | Hybrid (RRF) | 0.467 | 0.778 | 0.542 | 0.575 | 0.589 | 70 |
| verse + BSB search aid | Hybrid + rerank | 0.578 | 0.778 | 0.552 | 0.606 | 0.670 | 310 |
| verse + BSB search aid | Hybrid + rerank + reference router | 0.622 | 0.822 | 0.597 | 0.650 | 0.715 | 336 |
| window + BSB search aid | Dense only (bge-small) | 0.111 | 0.311 | 0.238 | 0.387 | 0.220 | 26 |
| window + BSB search aid | BM25 only | 0.111 | 0.422 | 0.340 | 0.420 | 0.247 | 19 |
| window + BSB search aid | Hybrid (RRF) | 0.156 | 0.467 | 0.371 | 0.495 | 0.298 | 61 |
| window + BSB search aid | Hybrid + rerank | 0.289 | 0.644 | 0.513 | 0.630 | 0.455 | 612 |
| window + BSB search aid | Hybrid + rerank + reference router | 0.267 | 0.733 | 0.602 | 0.674 | 0.473 | 625 |

### Retrieval ablation (all split, n=81 answerable questions)

| Chunking | Retriever | Hit@1 | Hit@5 | Recall@5 | Recall@10 | MRR | ms/query |
|---|---|---|---|---|---|---|---|
| verse | Dense only (bge-small) | 0.333 | 0.531 | 0.397 | 0.489 | 0.439 | 42 |
| verse | BM25 only | 0.296 | 0.518 | 0.390 | 0.453 | 0.397 | 24 |
| verse | Hybrid (RRF) | 0.346 | 0.617 | 0.459 | 0.493 | 0.460 | 60 |
| verse | Hybrid + rerank | 0.494 | 0.667 | 0.508 | 0.550 | 0.568 | 233 |
| verse | Hybrid + rerank + reference router | 0.531 | 0.679 | 0.521 | 0.566 | 0.596 | 229 |
| 3-verse window | Dense only (bge-small) | 0.123 | 0.395 | 0.299 | 0.411 | 0.245 | 55 |
| 3-verse window | BM25 only | 0.123 | 0.370 | 0.307 | 0.390 | 0.226 | 16 |
| 3-verse window | Hybrid (RRF) | 0.111 | 0.444 | 0.332 | 0.426 | 0.251 | 67 |
| 3-verse window | Hybrid + rerank | 0.235 | 0.605 | 0.497 | 0.569 | 0.394 | 362 |
| 3-verse window | Hybrid + rerank + reference router | 0.210 | 0.667 | 0.559 | 0.606 | 0.402 | 375 |
| verse + BSB search aid | Dense only (bge-small) | 0.383 | 0.667 | 0.475 | 0.545 | 0.507 | 30 |
| verse + BSB search aid | BM25 only | 0.309 | 0.568 | 0.398 | 0.477 | 0.420 | 29 |
| verse + BSB search aid | Hybrid (RRF) | 0.420 | 0.679 | 0.471 | 0.546 | 0.532 | 74 |
| verse + BSB search aid | Hybrid + rerank | 0.518 | 0.716 | 0.517 | 0.576 | 0.610 | 285 |
| verse + BSB search aid | Hybrid + rerank + reference router | 0.556 | 0.753 | 0.554 | 0.616 | 0.647 | 310 |
| window + BSB search aid | Dense only (bge-small) | 0.123 | 0.358 | 0.261 | 0.422 | 0.241 | 33 |
| window + BSB search aid | BM25 only | 0.148 | 0.395 | 0.298 | 0.381 | 0.262 | 19 |
| window + BSB search aid | Hybrid (RRF) | 0.173 | 0.481 | 0.372 | 0.474 | 0.312 | 60 |
| window + BSB search aid | Hybrid + rerank | 0.259 | 0.617 | 0.497 | 0.610 | 0.426 | 606 |
| window + BSB search aid | Hybrid + rerank + reference router | 0.235 | 0.679 | 0.559 | 0.634 | 0.434 | 625 |

### Final retriever by question type (test split)

| Type | n | Hit@5 | Recall@10 | MRR |
|---|---|---|---|---|
| direct | 18 | 1.000 | 0.898 | 0.870 |
| topical | 15 | 0.600 | 0.303 | 0.459 |
| reference | 6 | 1.000 | 1.000 | 1.000 |
| multi | 6 | 0.667 | 0.424 | 0.600 |

### Refusal gate (rerank score, tuned on dev)

Threshold -8.935 (strictest gate with zero false refusals on dev (chosen)).

| Split | OOS caught by gate | Answerable wrongly blocked |
|---|---|---|
| dev | 6/10 | 0/30 |
| test | 1/14 | 0/39 |
| test, if tuned for best dev balanced accuracy (t=-1.430, rejected) | 9/14 | 9/39 |

(dev at that alternative: 9/10 caught, 3/30 wrongly blocked)

### End-to-end (gpt-6.2-sol), context expansion off vs on

| Metric | test, ±0 verses | test, ±2 verses (default) | dev, ±0 | dev, ±2 |
|---|---|---|---|---|
| Answerable questions answered | 0.844 | 0.911 | 0.806 | 0.889 |
| Out-of-scope refused (refusal recall) | 1.000 | 1.000 | 1.000 | 1.000 |
| Refusal precision | 0.682 | 0.789 | 0.611 | 0.733 |
| Citations that exist and were in the context | 1.000 | 1.000 | 1.000 | 1.000 |
| Answers citing at least one gold verse | 0.921 | 0.927 | 0.828 | 0.844 |
| Cited verses that are gold (mean per answer) | 0.844 | 0.801 | 0.741 | 0.748 |
| Answer sentences entailed by cited verses (NLI) | 0.960 | 0.833 | 0.811 | 0.727 |
| Answers with every sentence entailed (NLI) | 0.947 | 0.800 | 0.741 | 0.677 |
| Latency p50, ms | 1741 | 1979 | 1743 | 1808 |
| Latency p95, ms | 2929 | 3322 | 3352 | 3180 |

Test split: 60 questions (45 answerable, 15 out-of-scope). Refusal confusion at ±2: {'tp': 15, 'fp': 4, 'fn': 0, 'tn': 41}; at ±0: {'tp': 15, 'fp': 7, 'fn': 0, 'tn': 38}.
Refusal reasons at ±2 (test): {'answered': 41, 'model_not_found': 17, 'low_retrieval_score': 1, 'reference_not_in_text': 1}.

### LLM cost (every paid call made by the two evaluation runs)

| API calls | Input tokens | Output tokens | Cost (USD, 2 per 1M in, 10 per 1M out) | Mean per call |
|---|---|---|---|---|
| 197 | 177,541 | 6,535 | $0.4204 | $0.00213 |
