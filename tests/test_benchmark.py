"""Optional integration tests after sh benchmark.sh."""

import csv
import json
import unittest
from pathlib import Path

import duckdb

from src.api import make_dataset, parse


@unittest.skipUnless(
    Path("work/benchmark/monitor.json").exists(), "Run benchmark.sh first"
)
class BenchmarkTests(unittest.TestCase):
    def test_batch_matches_workspace(self):
        from src.api import resolve

        demo = make_dataset(
            [
                parse(Path(f"work/fixture/test_source{i}.tsv").read_bytes())
                for i in (1, 2, 3)
            ],
            "test",
            True,
            True,
        )
        self.assertTrue(all(p["shap"] for p in demo["pairs"]))
        actual = {
            (p["a"], p["b"]) for p in resolve(demo)["pairs"] if p["status"] == "Matched"
        }
        with Path("work/benchmark/matching_results.tsv").open() as f:
            expected = {
                (r["source1_entity_id"], cid)
                for r in csv.DictReader(f, delimiter="\t")
                for cid in r["matched_entity_ids"].split(",")
                if cid
            }
        self.assertEqual(actual, expected)

    def test_split_disjoint(self):
        for key in ("sid", "cid"):
            self.assertEqual(
                duckdb.sql(f"""select count(*) from (select {key}
            from 'work/benchmark/train.parquet' group by {key} having count(distinct part)>1)""").fetchone()[
                    0
                ],
                0,
            )

    def test_misses_reconcile(self):
        holdout = json.loads(Path("work/benchmark/metrics.json").read_text())["holdout"]
        errors = duckdb.sql(
            "select count(*) from 'work/benchmark/errors.parquet'"
        ).fetchone()[0]
        self.assertEqual(holdout["missed"] + holdout["false_positives"], errors)
        report = json.loads(Path("work/benchmark/monitor.json").read_text())
        self.assertTrue(any("france" in x for x in report["warnings"]))
