"""Compare candidate recall on validation only. Never select on holdout."""

import json
from pathlib import Path

import duckdb

from .matching import block
from .pipeline import load


def run():
    cfg = json.loads(Path("configs/benchmark.json").read_text())
    with duckdb.connect(config={"threads": 2}) as db:
        load(db, Path(cfg["data"]), "train", cfg)
        db.execute("delete from records where part!='validation'")
        total = db.sql("select count(*) from truth join records on id=sid").fetchone()[
            0
        ]
        results = {}
        for mode in ["keys", "tfidf", "embedding"]:
            block(db, cfg["block_limit"], mode, cfg["neighbors"])
            pairs, hits = db.sql(
                "select count(*), count(t.sid) from pairs p left join truth t using(sid,cid)"
            ).fetchone()
            results[mode] = dict(
                pairs=pairs, hits=hits, truth=total, recall=hits / total
            )
        print(results)
        Path("reports/retrieval.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    run()
