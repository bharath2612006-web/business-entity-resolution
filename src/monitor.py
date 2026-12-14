"""Track coverage, candidate ownership and changes in incoming data."""

import json


def monitor(db, out, quality, threshold):
    path = out / "train_quality.json"
    previous = json.loads(path.read_text()) if path.exists() else []
    baseline = {(r["country"], r["ref"]): r for r in previous}
    warnings = set()
    for row in quality:
        key = row["country"], row["ref"]
        if key not in baseline:
            warnings.add(f"New country or source group: {key[0]}")
            continue
        old = baseline[key]
        for field in ["missing_name", "missing_address"]:
            delta = row[field] / row["records"] - old[field] / old["records"]
            if abs(delta) > 0.1:
                warnings.add(
                    f"{key[0]} {'references' if key[1] else 'candidates'}: {field} changed by {delta:+.1%}"
                )
    row = db.execute(
        """select (select count(*) from records where ref),
          (select count(distinct sid) from pairs), count(*),count(distinct sid),
          count(*)-count(distinct cid) from scores where score>=?""",
        [threshold],
    ).fetchone()
    result = dict(
        zip(
            (
                "references",
                "retrieved",
                "above_threshold",
                "covered_before_conflicts",
                "excess_assignments",
            ),
            row,
        )
    )
    result["warnings"] = sorted(warnings)
    result["threshold"] = threshold
    result["score_bins"] = (
        db.sql("""select least(9,floor(score*10))::int as bin,count(*) n
        from scores group by all order by bin""")
        .df()
        .to_dict("records")
    )
    (out / "monitor.json").write_text(json.dumps(result, indent=2))
