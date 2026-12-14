#!/bin/sh
set -eu
python -m src.benchmark
python -m src.pipeline --config configs/benchmark.json
python -m src.pipeline --config configs/benchmark.json --predict
python utils/validate_submission.py --matching work/benchmark/matching_results.tsv --candidate work/benchmark/candidate_pairs.tsv --test-dir work/fixture --check-ids
python -m src.experiments
python -c "from src.api import register_benchmark; register_benchmark()"
