"""Train, compare and score using on-disk features and bounded batches."""

import argparse
import json
from pathlib import Path

import duckdb
import joblib
import pyarrow as pa
import pyarrow.parquet as pq

from .matching import FEATURES, block, compare, comparisons, keys, prepare
from .metrics import evaluate
from .monitor import monitor


def source(root, split, name):
    for folder in (root / split, root):
        for suffix in ("", "_cleaned"):
            path = folder / f"{split}_{name}{suffix}.tsv"
            if path.is_file():
                return path
    raise FileNotFoundError(f"Missing {split}_{name}.tsv under {root}")


def load(db, root, split, config):
    db.execute(
        "create temp table inputs(id varchar, nm varchar, addr varchar, c varchar, ref boolean)"
    )
    for i in range(1, 4):
        path = source(root, split, f"source{i}")
        db.execute(
            """insert into inputs select entity_id, business_name,business_address,
            lower(trim(country)), ? from read_csv(?,delim='\t',header=true,all_varchar=true)""",
            [i == 1, str(path)],
        )
    if db.sql("select count(*)-count(distinct id) from inputs").fetchone()[0]:
        raise ValueError("Null or duplicate entity IDs")
    db.execute("create temp table truth(sid varchar,cid varchar)")
    if split == "train":
        db.execute(
            """create temp table labels as select source1_entity_id sid, matched_entity_ids ids
           from read_csv(?,delim='\t',header=true,all_varchar=true)""",
            [str(source(root, split, "ground_truth"))],
        )
        if (
            db.sql("""select count(*) from (select id from inputs where ref) full join labels on sid=id
          where sid is null or id is null""").fetchone()[0]
            or db.sql("select count(*)-count(distinct sid) from labels").fetchone()[0]
        ):
            raise ValueError("Ground truth must cover every reference once")
        db.execute(
            "insert into truth select sid,unnest(string_split(ids,',')) from labels where ids!=''"
        )
        if db.sql("""select count(*)-count(distinct id) from truth left join
              (select id from inputs where not ref) on id=cid""").fetchone()[0]:
            raise ValueError("Unknown or repeated candidate in ground truth")
    db.create_function(
        "make_keys", keys, ["VARCHAR", "VARCHAR"], "VARCHAR[]", null_handling="special"
    )
    db.execute(
        """create temp table normalized as
       with base as materialized (select id,ref,coalesce(c,'') c,make_keys(nm,addr) v,
       hash(coalesce(sid,id),?)%100 bucket from inputs left join truth on cid=id)
       select id,ref,c, v[1] n,v[2] a,v[3] z,v[4] h,v[5] s,
          case when ? then 'test' when bucket<70 then 'fit' when bucket<85 then 'validation'
          else 'holdout' end as part from base""",
        [config["seed"], split == "test"],
    )
    prepare(db)


def features(db, path, config):
    block(db, config["block_limit"], config["retrieval"], config["neighbors"])
    comparisons(db)
    reader = db.sql("""select v.*, (g.cid is not null)::int as label
                  from comparisons v left join truth g using(sid,cid)""").to_arrow_reader(
        config["batch_size"]
    )
    schema = pa.schema(
        [(x, pa.string()) for x in ["sid", "cid", "part", "routes"]]
        + [("label", pa.int32())]
        + [(x, pa.float32()) for x in FEATURES]
    )
    with pq.ParquetWriter(path, schema, compression="zstd") as out:
        for batch in reader:
            values = [
                compare(*r[4:-1])
                for r in zip(*[col.to_pylist() for col in batch.columns])
            ]
            out.write_table(
                pa.Table.from_arrays(
                    [
                        *batch.columns[:4],
                        batch.columns[-1],
                        *[pa.array(col, type=pa.float32()) for col in zip(*values)],
                    ],
                    schema=schema,
                )
            )
    db.read_parquet(str(path)).create_view("features")


def train(db, name, config):
    from catboost import CatBoostClassifier
    from lightgbm import LGBMClassifier
    from xgboost import XGBClassifier

    common = dict(
        n_estimators=180, learning_rate=0.08, max_depth=6, random_state=config["seed"]
    )
    models = {
        "xgboost": XGBClassifier(
            **common, n_jobs=config["threads"], tree_method="hist"
        ),
        "lightgbm": LGBMClassifier(**common, n_jobs=config["threads"], verbosity=-1),
        "catboost": CatBoostClassifier(
            **common,
            thread_count=config["threads"],
            verbose=False,
            allow_writing_files=False,
        ),
    }
    # Keep difficult negatives alongside uniform negatives. Stable sample across models.
    limit = config["training_limit"]
    frame = db.sql(f"""select {",".join(FEATURES)},label from features where part='fit'
        qualify row_number() over(partition by label, (greatest(name_ratio,address_ratio)>.82)
        order by hash(sid,cid,{config["seed"]})) <= {limit // 4} order by hash(sid,cid)""").df()
    if frame.label.nunique() != 2:
        raise ValueError("Need both matching and nonmatching training pairs")
    model = models[name]
    model.fit(frame[FEATURES], frame.label)
    return model


def score(db, model, path, part, config):
    schema = pa.schema(
        [
            ("sid", pa.string()),
            ("cid", pa.string()),
            ("part", pa.string()),
            ("label", pa.int32()),
            ("score", pa.float64()),
        ]
    )
    with pq.ParquetWriter(path, schema) as out:
        for batch in db.execute(
            "select * from features where part=?", [part]
        ).to_arrow_reader(config["batch_size"]):
            prob = model.predict_proba(batch.to_pandas()[FEATURES])[:, 1]
            out.write_table(
                pa.Table.from_arrays(
                    [*batch.columns[:3], batch.columns[4], pa.array(prob)],
                    schema=schema,
                )
            )
    db.read_parquet(str(path)).create_view("scores", replace=True)


def export(db, folder, threshold, unique):
    db.execute(
        """create temp view selected as select * from scores
        qualify row_number() over(partition by cid order by score desc,sid)=1"""
        if unique
        else "create temp view selected as select * from scores"
    )
    for filename, column, sql in [
        ("candidate_pairs", "candidate_entity_ids", "select sid,cid from pairs"),
        (
            "matching_results",
            "matched_entity_ids",
            f"select sid,cid from selected where score>={float(threshold)}",
        ),
    ]:
        db.execute(
            f"""copy (select id as source1_entity_id,string_agg(cid,',' order by cid) {column}
          from records left join ({sql}) on sid=id where ref group by id order by id)
          to ? (format csv,delimiter '\t',header true)""",
            [str(folder / (filename + ".tsv"))],
        )


def run(config, predict=False):
    out = Path(config["run"])
    out.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(
        config={
            "threads": config["threads"],
            "memory_limit": config["memory"],
            "temp_directory": str(out / "spill"),
            "preserve_insertion_order": False,
        }
    ) as db:
        split = "test" if predict else "train"
        load(db, Path(config["data"]), split, config)
        features(db, out / f"{split}.parquet", config)
        quality = (
            db.sql("""select c country,ref,count(*) as records,countif(n='') missing_name,
        countif(a='') missing_address from records group by all order by c,ref""")
            .df()
            .to_dict("records")
        )
        (out / f"{split}_quality.json").write_text(json.dumps(quality, indent=2))
        if predict:
            bundle = joblib.load(out / "model.joblib")
            score(db, bundle["model"], out / "test_scores.parquet", "test", config)
            export(db, out, bundle["threshold"], config["unique_owner"])
            monitor(db, out, quality, bundle["threshold"])
            return
        report = {"config": config, "validation": {}, "curves": {}}
        for name in config["models"]:
            model = train(db, name, config)
            score(db, model, out / f"{name}.parquet", "validation", config)
            curve = evaluate(
                db,
                "validation",
                [i / 100 for i in range(5, 101, 5)],
                config["unique_owner"],
            )
            best = max(curve, key=lambda x: (x["macro_f05"], x["threshold"]))
            print(name, best)
            report["validation"][name] = best
            report["curves"][name] = curve
            joblib.dump(
                {
                    "model": model,
                    "threshold": best["threshold"],
                    "name": name,
                    "features": FEATURES,
                },
                out / f"{name}.joblib",
            )
        winner = max(
            report["validation"],
            key=lambda k: round(report["validation"][k]["macro_f05"], 10),
        )
        bundle = joblib.load(out / f"{winner}.joblib")
        score(db, bundle["model"], out / "holdout.parquet", "holdout", config)
        report["winner"] = winner
        report["holdout"] = evaluate(
            db, "holdout", [bundle["threshold"]], config["unique_owner"]
        )[0]
        report["routes"] = (
            db.sql("""select route,count(*) pairs,sum(label) hits from
          (select unnest(string_split(routes,',')) route,label from features where part='holdout')
          group by route order by route""")
            .df()
            .to_dict("records")
        )
        db.execute(
            """create temp table mistakes as
        with predicted as (select sid,cid,score from ranked where score>=? and (winner=1 or not ?)),
        actual as (select sid,cid from truth join totals using(sid))
        select coalesce(a.sid,p.sid) sid,coalesce(a.cid,p.cid) cid,
          case when a.sid is null then 'false_positive' when r.cid is null then 'blocked_out'
               when ? and r.winner>1 then 'lost_conflict' else 'below_threshold' end reason,
          r.score from actual a full join predicted p using(sid,cid)
          left join ranked r on r.sid=coalesce(a.sid,p.sid) and r.cid=coalesce(a.cid,p.cid)
          where a.sid is null or p.sid is null""",
            [bundle["threshold"], config["unique_owner"], config["unique_owner"]],
        )
        db.table("mistakes").write_parquet(str(out / "errors.parquet"))
        print("holdout", report["holdout"])
        joblib.dump(bundle, out / "model.joblib")
        (out / "metrics.json").write_text(json.dumps(report, indent=2))
        if config["track"]:
            import mlflow

            mlflow.set_tracking_uri(f"sqlite:///{out.absolute()}/tracking.db")
            mlflow.set_experiment("Entity resolution")
            with mlflow.start_run():
                mlflow.log_params(config | {"winner": winner})
                mlflow.log_metrics(report["holdout"])
                mlflow.log_artifact(str(out / "metrics.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/default.json")
    parser.add_argument("--predict", action="store_true")
    args = parser.parse_args()
    run(json.loads(Path(args.config).read_text()), args.predict)
