### Retrieval ablation (test split, n=129 answerable questions)

| Chunking | Retriever | Hit@1 | Hit@5 | Recall@5 | Recall@10 | MRR | ms/query |
|---|---|---|---|---|---|---|---|
| verse | Dense only (bge-small) | 0.318 | 0.512 | 0.415 | 0.449 | 0.410 | 20 |
| verse | BM25 only | 0.264 | 0.465 | 0.374 | 0.406 | 0.356 | 26 |
| verse | Hybrid (RRF) | 0.302 | 0.566 | 0.447 | 0.493 | 0.412 | 44 |
| verse | Hybrid + rerank | 0.403 | 0.605 | 0.466 | 0.503 | 0.487 | 165 |
| verse | Hybrid + rerank + reference router | 0.450 | 0.620 | 0.491 | 0.525 | 0.520 | 173 |
| 3-verse window | Dense only (bge-small) | 0.140 | 0.395 | 0.315 | 0.398 | 0.253 | 15 |
| 3-verse window | BM25 only | 0.116 | 0.326 | 0.283 | 0.348 | 0.206 | 17 |
| 3-verse window | Hybrid (RRF) | 0.140 | 0.419 | 0.328 | 0.410 | 0.256 | 31 |
| 3-verse window | Hybrid + rerank | 0.217 | 0.558 | 0.455 | 0.502 | 0.350 | 236 |
| 3-verse window | Hybrid + rerank + reference router | 0.186 | 0.636 | 0.535 | 0.574 | 0.365 | 249 |
| verse + BSB search aid | Dense only (bge-small) | 0.341 | 0.550 | 0.410 | 0.475 | 0.438 | 18 |
| verse + BSB search aid | BM25 only | 0.295 | 0.496 | 0.381 | 0.445 | 0.382 | 33 |
| verse + BSB search aid | Hybrid (RRF) | 0.349 | 0.566 | 0.421 | 0.497 | 0.448 | 51 |
| verse + BSB search aid | Hybrid + rerank | 0.426 | 0.643 | 0.491 | 0.539 | 0.529 | 235 |
| verse + BSB search aid | Hybrid + rerank + reference router | 0.481 | 0.674 | 0.528 | 0.577 | 0.573 | 235 |
| window + BSB search aid | Dense only (bge-small) | 0.163 | 0.388 | 0.310 | 0.394 | 0.272 | 24 |
| window + BSB search aid | BM25 only | 0.132 | 0.349 | 0.292 | 0.363 | 0.233 | 22 |
| window + BSB search aid | Hybrid (RRF) | 0.186 | 0.450 | 0.352 | 0.431 | 0.306 | 33 |
| window + BSB search aid | Hybrid + rerank | 0.248 | 0.550 | 0.444 | 0.510 | 0.384 | 526 |
| window + BSB search aid | Hybrid + rerank + reference router | 0.217 | 0.636 | 0.532 | 0.583 | 0.402 | 528 |

### Retrieval ablation (all split, n=231 answerable questions)

| Chunking | Retriever | Hit@1 | Hit@5 | Recall@5 | Recall@10 | MRR | ms/query |
|---|---|---|---|---|---|---|---|
| verse | Dense only (bge-small) | 0.294 | 0.493 | 0.386 | 0.447 | 0.391 | 21 |
| verse | BM25 only | 0.260 | 0.446 | 0.353 | 0.396 | 0.349 | 26 |
| verse | Hybrid (RRF) | 0.312 | 0.550 | 0.426 | 0.475 | 0.411 | 41 |
| verse | Hybrid + rerank | 0.407 | 0.593 | 0.463 | 0.505 | 0.486 | 162 |
| verse | Hybrid + rerank + reference router | 0.450 | 0.615 | 0.489 | 0.531 | 0.520 | 172 |
| 3-verse window | Dense only (bge-small) | 0.130 | 0.398 | 0.307 | 0.400 | 0.251 | 18 |
| 3-verse window | BM25 only | 0.108 | 0.329 | 0.271 | 0.359 | 0.206 | 17 |
| 3-verse window | Hybrid (RRF) | 0.126 | 0.420 | 0.328 | 0.407 | 0.252 | 30 |
| 3-verse window | Hybrid + rerank | 0.208 | 0.563 | 0.456 | 0.527 | 0.353 | 243 |
| 3-verse window | Hybrid + rerank + reference router | 0.177 | 0.628 | 0.522 | 0.581 | 0.365 | 248 |
| verse + BSB search aid | Dense only (bge-small) | 0.316 | 0.545 | 0.405 | 0.472 | 0.419 | 22 |
| verse + BSB search aid | BM25 only | 0.277 | 0.493 | 0.370 | 0.440 | 0.376 | 32 |
| verse + BSB search aid | Hybrid (RRF) | 0.355 | 0.541 | 0.403 | 0.487 | 0.446 | 57 |
| verse + BSB search aid | Hybrid + rerank | 0.433 | 0.628 | 0.481 | 0.531 | 0.523 | 238 |
| verse + BSB search aid | Hybrid + rerank + reference router | 0.485 | 0.667 | 0.524 | 0.575 | 0.569 | 238 |
| window + BSB search aid | Dense only (bge-small) | 0.143 | 0.407 | 0.309 | 0.420 | 0.265 | 30 |
| window + BSB search aid | BM25 only | 0.126 | 0.372 | 0.296 | 0.362 | 0.235 | 21 |
| window + BSB search aid | Hybrid (RRF) | 0.160 | 0.476 | 0.360 | 0.442 | 0.297 | 39 |
| window + BSB search aid | Hybrid + rerank | 0.221 | 0.554 | 0.442 | 0.536 | 0.370 | 528 |
| window + BSB search aid | Hybrid + rerank + reference router | 0.191 | 0.628 | 0.517 | 0.593 | 0.385 | 544 |

### Final retriever by question type (test split)

| Type | n | Hit@5 | Recall@10 | MRR |
|---|---|---|---|---|
| direct | 52 | 0.750 | 0.734 | 0.628 |
| topical | 42 | 0.524 | 0.315 | 0.391 |
| reference | 18 | 1.000 | 1.000 | 1.000 |
| multi | 17 | 0.471 | 0.297 | 0.401 |

### Refusal gate (rerank score, tuned on dev)

Threshold -7.980 (strictest gate with zero false refusals on dev (chosen)).

| Split | OOS caught by gate | Answerable wrongly blocked |
|---|---|---|
| dev | 13/28 | 0/86 |
| test | 8/36 | 2/111 |
| test, if tuned for best dev balanced accuracy (t=-4.082, rejected) | 16/36 | 7/111 |

(dev at that alternative: 18/28 caught, 1/86 wrongly blocked)

### End-to-end (gpt-6.2-sol), context expansion off vs on

| Metric | test, ±0 verses | test, ±2 verses (default) | dev, ±0 | dev, ±2 |
|---|---|---|---|---|
| Answerable questions answered | 0.783 | 0.876 | 0.804 | 0.902 |
| Out-of-scope refused (refusal recall) | 1.000 | 1.000 | 1.000 | 1.000 |
| Refusal precision | 0.594 | 0.719 | 0.608 | 0.756 |
| Citations that exist and were in the context | 1.000 | 1.000 | 1.000 | 1.000 |
| Answers citing at least one gold verse | 0.852 | 0.841 | 0.768 | 0.804 |
| Cited verses that are gold (mean per answer) | 0.780 | 0.682 | 0.698 | 0.704 |
| Answer sentences entailed by cited verses (NLI) | 0.847 | 0.829 | 0.824 | 0.680 |
| Answers with every sentence entailed (NLI) | 0.820 | 0.793 | 0.787 | 0.633 |
| Latency p50, ms | 1717 | 1772 | 1677 | 1742 |
| Latency p95, ms | 2933 | 3130 | 3386 | 3376 |

Test split: 170 questions (129 answerable, 41 out-of-scope). Refusal confusion at ±2: {'tp': 41, 'fp': 16, 'fn': 0, 'tn': 113}; at ±0: {'tp': 41, 'fp': 28, 'fn': 0, 'tn': 101}.
Refusal reasons at ±2 (test): {'answered': 113, 'model_not_found': 42, 'low_retrieval_score': 10, 'reference_not_in_text': 5}.

### LLM cost (every paid call made by the two evaluation runs)

| API calls | Input tokens | Output tokens | Cost (USD, 2 per 1M in, 10 per 1M out) | Mean per call |
|---|---|---|---|---|
| 549 | 502,222 | 19,018 | $1.1946 | $0.00218 |
