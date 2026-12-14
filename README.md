# Pairwise

Pairwise links a reference business directory to one or two candidate directories. It runs locally and includes a review dashboard, a batch trainer, and a reproducible benchmark. No business lookup service or external model download is used.

## Open the workspace

The native app runs at [127.0.0.1:8765](http://127.0.0.1:8765). To restart it from this folder, run `./start.sh`. Stop a foreground server with Ctrl+C.

For a fresh install use Python 3.13. This workspace was tested on Apple Silicon. Native tree libraries may require an OpenMP runtime on macOS.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
./start.sh
```

The exact Python environment used for testing is in [requirements-lock.txt](requirements-lock.txt). The UI serves its own Inter font and Lucide icons. The licenses ship in web/. No Node build is required.

### Review records

1. Open **Matches**. The default 32 fictional pairs demonstrate a weighted similarity rule. Click a row to inspect records, retrieval methods, name and address comparisons, and numeric conflicts.
2. Choose **Datasets → Synthetic model demo** for a trained XGBoost example with native TreeSHAP contributions in raw model units. Running the benchmark adds this dataset once, preserving any later decisions.
3. Choose **Import data** for your own reference file and one or two candidate files. See [examples](examples). Use UTF-8 CSV or TSV with the columns below. IDs must be unique across all files. Provide a country and at least one of name or address.
4. Adjust the match threshold using the sliders button. The review floor is 80% of the cutoff, capped at 70%. Accepting a pair assigns the candidate to that reference. A reference can own many candidates. Clear a manual decision to restore automatic scoring. Batch acceptance rejects conflicting selections.
5. **Export** downloads the complete active dataset, regardless of filters. Consolidated CSV retains reference fields, adds linked IDs and keeps unlinked candidates as independent rows. The pair report includes rejected and review pairs. The matching TSV includes every reference, even those without matches.

```csv
entity_id,business_name,business_address,country
S1-101,Northstar Logistics,"42 Residency Road, Bengaluru",India
```

Imports are limited to three files of 3,000 records each, 8 MB combined and 25,000 pairs. Data and decisions persist unencrypted in work/review/workspace.db. Use a private machine. This is a single-user local service without authentication. Keep it bound to loopback. Set PAIRWISE_HOME in the shell to use a different workspace. The API schema is at /openapi.json. Mutations require an X-Pairwise header with value 1.

New native imports use work/production/model.joblib when present. Otherwise they use the weighted rule, which combines name and address similarities with penalties for common names and conflicting numbers. These scores are not calibrated probabilities. Never load an untrusted joblib file. The synthetic model is isolated from real imports. Existing datasets keep their original scores.

## Reproduce the results

```sh
source .venv/bin/activate
sh benchmark.sh
python -m unittest discover -s tests -v
```

The script regenerates synthetic TSVs under work/fixture and artifacts under work/benchmark. It trains three models, checks held-out performance, scores a separate test fixture, validates both exports with the original validator including ID checks, compares retrieval options and registers the optional demo. Three integration tests require these artifacts. [Results and limitations](reports/RESULTS.md) explain the experiments.

## Train on the original challenge

The current copy has labels and historical predictions but lacks the six source tables. Supply train_source1.tsv through train_source3.tsv, train_ground_truth.tsv and test_source1.tsv through test_source3.tsv under data/. Split-specific train/ and test/ subfolders and filenames ending in _cleaned.tsv are supported. The labels use source1_entity_id and comma-separated matched_entity_ids with blanks for singletons. Choose other paths in [configs/default.json](configs/default.json).

```sh
source .venv/bin/activate
python -m src.pipeline --config configs/default.json
python -m src.pipeline --config configs/default.json --predict
python utils/validate_submission.py --matching work/production/matching_results.tsv --candidate work/production/candidate_pairs.tsv --test-dir data --check-ids
```

The validator expects canonical test filenames in the directory specified. Original output/, models/ and work/test_predictions.tsv remain untouched. Use separate run directories for independent experiments. Keep the retrieval policy and ownership rule fixed between training and prediction. The original prototype scripts and documentation are in legacy/ for reference.

### Model and evaluation

- A stable hash partitions references approximately 70/15/15. Each labeled candidate follows its owner. Other candidates are partitioned by ID. Duplicate ownership in the truth is rejected. Candidate generation runs inside each fold, so validation search pools are smaller than deployment pools.
- DuckDB combines normalized name, address, postal/name, consonant, building/name and local address keys within countries. Blocks above 120 total records are skipped by default. Country disagreement or large common blocks can hide real matches. Watch blocking recall before changing limits.
- The keys mode is intended for large files. The tfidf and embedding modes add character n-gram cosine neighbors or locally fitted truncated-SVD embeddings. They use exact neighbor searches and are limited to 30,000 rows per country per partition. Browser imports use TF-IDF alongside keys.
- RapidFuzz and numeric comparisons produce 15 features in batches. Parquet stores features and scores. The training sample is capped per label and similarity stratum, including hard negatives. XGBoost, LightGBM and CatBoost compete on validation macro F0.5 over a 5% threshold grid. Validation ties favor higher cutoffs within a model, then configured model order. The winning fit is scored on the holdout without refitting.
- Every reference is scored. An empty prediction for an empty truth earns 1. All genuine links, including those lost during retrieval, count toward recall. Precision and recall are micro pair metrics. Macro F0.5 averages per-reference scores. By default only the highest-scoring reference owns a candidate, with reference ID breaking ties. Set unique_owner to false for batch experiments with independent predictions.
- metrics.json includes validation curves, the winning holdout score and route counts. errors.parquet records missed and incorrect pairs. MLflow stores runs in tracking.db with metrics artifacts in mlruns/. Set track to false to disable. Train and test quality JSON files summarize field completeness. Prediction writes monitor.json with new groups, changes over ten percentage points in missingness, score bins and conflict counts.
- The 3 GB DuckDB setting does not limit Python or model memory. Full-scale resource use remains unverified. Leave disk space for intermediate files and DuckDB spill. The original audit can be rerun with `python -m src.audit`.

## Optional container

```sh
docker compose up --build -d
docker compose down
```

Compose serves the lightweight dashboard at [127.0.0.1:8766](http://127.0.0.1:8766) with a separate local volume. It includes fictional examples, the weighted matcher and static reports. Training, native model files, user imports and original datasets are excluded from the image. Use the native app for the full ML workflow.
