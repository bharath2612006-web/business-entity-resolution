"""Loopback-only review workspace. No business records leave this process."""

import csv
import io
import json
import os
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path
from typing import Literal

import duckdb
import joblib
import pandas as pd
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .matching import FEATURES, baseline, block, compare, comparisons, keys, prepare

app = FastAPI(title="Pairwise", version="1.0", docs_url=None, redoc_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
STORE = Path(os.getenv("PAIRWISE_HOME", "work/review"))
STORE.mkdir(parents=True, exist_ok=True)


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.method != "GET" and request.headers.get("x-pairwise") != "1":
        return JSONResponse({"detail": "Missing local request header"}, 403)
    if int(request.headers.get("content-length", 0)) > 8_000_000:
        return JSONResponse({"detail": "Upload exceeds 8 MB"}, 413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'"
    )
    return response


def parse(data):
    try:
        text = data.decode("utf-8-sig")
        reader = csv.DictReader(
            io.StringIO(text),
            delimiter="\t" if "\t" in text.partition("\n")[0] else ",",
        )
        fields = ["entity_id", "business_name", "business_address", "country"]
        if not set(fields).issubset(reader.fieldnames or []):
            raise ValueError("Expected columns: " + ", ".join(fields))
        rows = []
        for row in reader:
            vals = [(row[k] or "").strip() for k in fields]
            if (
                not vals[0]
                or not vals[3]
                or not any(vals[1:3])
                or max(map(len, vals)) > 300
                or any(x in vals[0] for x in ",\n\r\t")
            ):
                raise ValueError(
                    f"Invalid ID, country, name/address or field length at line {reader.line_num}"
                )
            rows.append(vals)
            if len(rows) > 3000:
                raise ValueError(
                    "Use the batch pipeline for more than 3,000 rows per file."
                )
        if not rows:
            raise ValueError("Each file needs at least one record")
        return rows
    except (ValueError, csv.Error) as exc:
        raise HTTPException(422, str(exc)) from exc


def make_dataset(groups, name, demo=False, benchmark=False):
    items = {}
    normalized = []
    for i, group in enumerate(groups):
        for uid, n, a, c in group:
            if uid in items:
                raise HTTPException(
                    422, f"Duplicate ID {uid}. IDs must be unique across files."
                )
            items[uid] = dict(id=uid, name=n, address=a, country=c, source=i + 1)
            normalized.append((uid, i == 0, c.casefold(), "review", *keys(n, a)))
    with duckdb.connect(config={"threads": 2}) as db:
        frame = pd.DataFrame(
            normalized, columns=["id", "ref", "c", "part", "n", "a", "z", "h", "s"]
        )
        db.register("normalized", frame)
        prepare(db)
        block(db, 120, "keys" if demo and not benchmark else "tfidf", 5)
        comparisons(db)
        if db.sql("select count(*) from pairs").fetchone()[0] > 25000:
            raise HTTPException(
                422, "More than 25,000 candidate pairs. Use the batch pipeline."
            )
        rows = db.sql("select * from comparisons order by sid,cid").fetchall()
    signals = [compare(*r[4:]) for r in rows]
    model_path = Path(
        "work/benchmark/model.joblib" if benchmark else "work/production/model.joblib"
    )
    scores = [baseline(x) for x in signals]
    threshold = 93
    model_name = "Weighted similarity"
    contributions = {}
    if model_path.is_file() and (not demo or benchmark) and rows:
        bundle = joblib.load(model_path)
        model = bundle["model"]
        model_name = bundle["name"]
        threshold = round(bundle["threshold"] * 100, 1)
        X = pd.DataFrame(signals, columns=FEATURES)
        scores = (model.predict_proba(X)[:, 1] * 100).round(2).tolist()
        if model_name == "xgboost":
            from xgboost import DMatrix

            contributions = dict(
                enumerate(
                    model.get_booster().predict(DMatrix(X), pred_contribs=True).tolist()
                )
            )
        elif model_name == "lightgbm":
            contributions = dict(
                enumerate(model.predict(X, pred_contrib=True).tolist())
            )
        elif model_name == "catboost":
            from catboost import Pool

            contributions = dict(
                enumerate(
                    model.get_feature_importance(Pool(X), type="ShapValues").tolist()
                )
            )
    pairs = []
    for i, (r, s, v) in enumerate(zip(rows, scores, signals)):
        shap = sorted(
            zip(FEATURES, contributions.get(i, [])), key=lambda x: -abs(x[1])
        )[:5]
        pairs.append(
            dict(
                a=r[0],
                b=r[1],
                routes=r[3],
                score=s,
                signals=v[:10],
                shap=shap,
                decision="",
            )
        )
    return dict(
        name=name,
        demo=demo,
        model=("Synthetic " + model_name if benchmark else model_name),
        threshold=threshold,
        items=items,
        pairs=pairs,
        version=0,
    )


def connect():
    db = sqlite3.connect(STORE / "workspace.db")
    db.execute("create table if not exists datasets (id text primary key, value text)")
    if not db.execute("select 1 from datasets where id='sample'").fetchone():
        sample = make_dataset(
            [parse(Path(f"examples/source{i}.csv").read_bytes()) for i in (1, 2, 3)],
            "Sample businesses",
            True,
        )
        db.execute(
            "insert or ignore into datasets values ('sample',?)", [json.dumps(sample)]
        )
        db.commit()
    return db


def get(db, uid):
    row = db.execute("select value from datasets where id=?", [uid]).fetchone()
    if not row:
        raise HTTPException(404, "Dataset not found")
    return json.loads(row[0])


def resolve(data):
    pairs = data["pairs"]
    owners = {}
    for i, p in enumerate(pairs):
        p["status"] = "Rejected"
        if p["decision"] == "Rejected":
            continue
        if p["decision"] == "Matched" or (
            not p["decision"] and p["score"] >= data["threshold"]
        ):
            rank = (p["decision"] == "Matched", p["score"], -i)
            owners[p["b"]] = max(owners.get(p["b"], (rank, i)), (rank, i))
        if p["decision"] or p["score"] >= min(70, data["threshold"] * 0.8):
            p["status"] = "Needs review"
    for _, i in owners.values():
        pairs[i]["status"] = "Matched"
    return data


@app.get("/api/datasets")
def datasets():
    with closing(connect()) as db, db:
        return [
            dict(id=k, name=n, count=c)
            for k, n, c in db.execute("""select id,json_extract(value,'$.name'),
          json_array_length(value,'$.pairs') from datasets order by rowid desc""")
        ]


@app.get("/api/datasets/{uid}")
def dataset(uid: str):
    with closing(connect()) as db, db:
        return resolve(get(db, uid))


@app.post("/api/datasets")
def upload(files: list[UploadFile] = File(...)):
    if not 2 <= len(files) <= 3:
        raise HTTPException(422, "Provide a reference and one or two candidate files")
    if sum(f.size or 0 for f in files) > 8_000_000:
        raise HTTPException(413, "Upload exceeds 8 MB")
    groups = [parse(f.file.read(8_000_001)) for f in files]
    name = Path(files[0].filename or "Imported").stem[:60]
    data = make_dataset(groups, name)
    uid = uuid.uuid4().hex
    with closing(connect()) as db, db:
        db.execute("insert into datasets values (?,?)", [uid, json.dumps(data)])
    return {"id": uid}


class Update(BaseModel):
    version: int
    indices: list[int] = Field(default_factory=list)
    decision: Literal["Matched", "Rejected", "Needs review", ""] = ""
    threshold: float | None = Field(default=None, ge=0, le=100)


@app.patch("/api/datasets/{uid}")
def update(uid: str, change: Update):
    with closing(connect()) as db, db:
        db.execute("begin immediate")
        data = get(db, uid)
        if data["version"] != change.version:
            raise HTTPException(409, "Dataset changed. Refresh this page.")
        if change.threshold is not None:
            data["threshold"] = change.threshold
        pairs = data["pairs"]
        seen = set()
        for i in change.indices:
            if not 0 <= i < len(pairs):
                raise HTTPException(422, "Invalid pair")
            pair = pairs[i]
            if change.decision == "Matched":
                if pair["b"] in seen:
                    raise HTTPException(
                        409, "Choose just one owner for each candidate."
                    )
                seen.add(pair["b"])
            pair["decision"] = change.decision
        selected = set(change.indices)
        for index, p in enumerate(pairs):
            if p["b"] in seen and p["decision"] == "Matched" and index not in selected:
                p["decision"] = "Needs review"
        data["version"] += 1
        db.execute("update datasets set value=? where id=?", [json.dumps(data), uid])
        return resolve(data)


@app.get("/api/datasets/{uid}/export")
def export(
    uid: str, kind: Literal["consolidated", "pairs", "matches"] = "consolidated"
):
    data = dataset(uid)
    output = io.StringIO()
    writer = csv.writer(output, delimiter="\t" if kind == "matches" else ",")

    def write(values):
        writer.writerow(
            [
                "'" + v
                if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                else v
                for v in values
            ]
        )

    if kind == "pairs":
        write(["reference", "candidate", "score", "status", "decision", "routes"])
        for p in data["pairs"]:
            write([p[k] for k in ["a", "b", "score", "status", "decision", "routes"]])
    else:
        groups = {}
        linked = set()
        for p in data["pairs"]:
            if p["status"] == "Matched":
                groups.setdefault(p["a"], []).append(p["b"])
                linked.add(p["b"])
        write(
            ["source1_entity_id", "matched_entity_ids"]
            if kind == "matches"
            else [
                "entity_id",
                "business_name",
                "business_address",
                "country",
                "matched_entity_ids",
            ]
        )
        for k, v in data["items"].items():
            ids = ",".join(sorted(groups.get(k, [])))
            if kind == "matches":
                if v["source"] == 1:
                    write([k, ids])
            elif k not in linked:
                write([k, v["name"], v["address"], v["country"], ids])
    filename = kind + (".tsv" if kind == "matches" else ".csv")
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/plain",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def register_benchmark():
    groups = [
        parse(Path(f"work/fixture/test_source{i}.tsv").read_bytes()) for i in (1, 2, 3)
    ]
    data = make_dataset(groups, "Synthetic model demo", True, True)
    with closing(connect()) as db, db:
        db.execute(
            "insert or ignore into datasets values ('benchmark',?)", [json.dumps(data)]
        )


@app.get("/api/analytics")
def analytics():
    return {
        k: json.loads(Path(p).read_text())
        for k, p in [
            ("audit", "reports/audit.json"),
            (
                "benchmark",
                "work/benchmark/metrics.json"
                if Path("work/benchmark/metrics.json").exists()
                else "reports/synthetic.json",
            ),
            ("production", "work/production/metrics.json"),
        ]
        if Path(p).is_file()
    }


app.mount("/", StaticFiles(directory="web", html=True), name="web")
