# Business Entity Resolution — High-Precision Pipeline

This project solves the 3-source Business Entity Resolution challenge using the already-cleaned TSV data.

Pipeline:
1. Load/inspect cleaned data
2. Build scalable blocking keys
3. Generate high-recall candidate pairs
4. Compute name/address similarity features
5. Train an XGBoost binary matcher
6. Tune the decision threshold for F0.5
7. Produce `candidate_pairs.tsv` and `matching_results.tsv`

## Data expected

Set `DATA_DIR` to a directory containing:

- train_source1_cleaned.tsv
- train_source2_cleaned.tsv
- train_source3_cleaned.tsv
- train_ground_truth.tsv
- test_source1_cleaned.tsv
- test_source2_cleaned.tsv
- test_source3_cleaned.tsv

The ground truth format is:

`source1_entity_id<TAB>matched_entity_ids`

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# edit DATA_DIR

python -m src.inspect_data
python -m src.build_candidates --split train
python -m src.build_features --split train
python -m src.train_model
python -m src.tune_threshold
python -m src.build_candidates --split test
python -m src.build_features --split test
python -m src.predict
python -m src.make_submission
```

Start with the validation workflow before generating the test submission.

## Design principle

Do not compare every Source 1 row against every Source 2/3 row. Blocking is used to create a high-recall candidate set first. The matcher then makes the precision-heavy decision.

## Important

This repository assumes the supplied cleaned files have already been normalized. Do not add external business lookups, APIs, geocoding, or internet entity data.
