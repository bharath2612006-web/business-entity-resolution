"""Read-only checks of historical artifacts."""

import json
from pathlib import Path

import duckdb


def audit():
    report = {}
    for name, file in [
        ("training", "data/train_ground_truth.tsv"),
        ("submission", "output/matching_results.tsv"),
    ]:
        row = duckdb.execute(
            """with a as (select source1_entity_id,
           coalesce(len(string_split(matched_entity_ids,',')),0) n from read_csv(?,delim='\t'))
           select count(*), countif(n>0),sum(n), max(n), countif(n>11) from a""",
            [file],
        ).fetchone()
        report[name] = dict(
            zip(("entities", "matched", "pairs", "max", "above11"), row)
        )
        row = duckdb.execute(
            """with ids as (select unnest(string_split(matched_entity_ids,',')) id
           from read_csv(?,delim='\t')), counts as (select id,count(*) n from ids group by id)
           select countif(n>1),max(n),coalesce(sum(n) filter(n>1),0) from counts""",
            [file],
        ).fetchone()
        report[name].update(zip(("conflicts", "owners", "affected"), row))
    # Compare conflict outcomes at several cutoffs without editing the original.
    report["thresholds"] = []
    for threshold in [0.2, 0.5, 0.7, 0.9, 0.95]:
        n, unique, refs = duckdb.execute(
            """with candidates as (select *,row_number() over(
           partition by candidate_entity_id order by score desc,source1_entity_id) r
           from read_csv('work/test_predictions.tsv',delim='\t') where score>=?)
           select count(*),countif(r=1),count(distinct source1_entity_id) filter(r=1) from candidates""",
            [threshold],
        ).fetchone()
        report["thresholds"].append(
            dict(threshold=threshold, original=n, unique=unique, entities=refs)
        )
    Path("reports/audit.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    audit()
