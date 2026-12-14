# Pairwise evaluation

## Synthetic benchmark

The fixture contains 1,600 labeled references split into 1,100 training, 243 validation and 257 holdout records. A separate test fixture includes 300 references and 458 candidates, including a country absent from training. All records are fictional. These results verify pipeline behavior. They cannot estimate original challenge accuracy.

| Validation model | Cutoff | Macro F0.5 | Pair precision | Pair recall |
| --- | ---: | ---: | ---: | ---: |
| XGBoost | 0.35 | 0.9241 | 98.77% | 85.37% |
| LightGBM | 0.25 | 0.9222 | 98.46% | 85.11% |
| CatBoost | 0.40 | 0.9241 | 99.07% | 84.84% |

XGBoost tied CatBoost on validation macro F0.5 and was first in configuration order. At the selected threshold, holdout macro F0.5 was **0.9258**, pair precision **98.07%**, pair recall **85.13%** and retrieval recall **93.29%**. The holdout contained 1,377 candidate pairs. Seven false positives and 62 missed links were recorded. Of the misses, 28 never reached scoring, 20 lost the ownership ranking and the remaining 14 fell below threshold. These categories use ownership rank before score for misses that meet both conditions.

| Validation retrieval method | Candidate pairs | Found / true | Recall |
| --- | ---: | ---: | ---: |
| Keys | 415 | 292 / 376 | 77.66% |
| Keys plus TF-IDF | 1,275 | 337 / 376 | 89.63% |
| Keys plus SVD embeddings | 1,282 | 336 / 376 | 89.36% |

TF-IDF recovered 45 extra links at the cost of 860 additional comparisons. SVD did not improve this fixture. Test exports passed the supplied format and ID validator. The native API and batch pipeline selected the same 408 links before any human review. The test fixture does not measure generalization to real French records.

## Original artifact audit

Across 2,206,821 original training references, 7,638,365 true links contained no reused candidate IDs. Among 1,704,278 historical predicted links, 61,601 candidate IDs had multiple owners. Those IDs accounted for 413,274 assignments. At the historical cutoff of 0.20, retaining only the top owner would remove 351,673 assignments and reduce reference coverage from 866,436 to 845,552. No ground truth exists here to determine how many removals would be correct. The historical files are unchanged.

See [audit counts](audit.json), [retrieval experiment](retrieval.json) and [full validation curves](synthetic.json).
