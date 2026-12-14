import duckdb
import pandas as pd
import joblib
import numpy as np

con = duckdb.connect()
con.execute("PRAGMA threads=2")
con.execute("PRAGMA memory_limit='3GB'")
con.execute("PRAGMA temp_directory='work/duckdb_tmp'")

features = [
    "name_edit_distance",
    "address_edit_distance",
    "name_exact",
    "address_exact",
    "country_match",
    "name_len_diff",
    "address_len_diff"
]

print("Loading model...")
model = joblib.load("models/matcher_safe.joblib")

print("Scoring candidate pairs...")

df = con.execute("""
SELECT
    source1_entity_id,
    candidate_entity_id,
    name_edit_distance,
    address_edit_distance,
    name_exact,
    address_exact,
    country_match,
    name_len_diff,
    address_len_diff,
    label
FROM read_csv(
    'work/train_labeled.tsv',
    delim='\t',
    header=true
)
""").fetchdf()

print(f"Rows loaded: {len(df):,}")

df["score"] = model.predict_proba(df[features])[:, 1]

# Keep only pairs with reasonably high scores
df = df[df.score >= 0.20]

print(f"Pairs with score >= 0.20: {len(df):,}")

# Ground-truth macro F0.5 by Source1
groups = df.groupby("source1_entity_id")

thresholds = np.arange(0.20, 0.991, 0.05)

best_threshold = None
best_f05 = -1

for threshold in thresholds:
    selected = df[df.score >= threshold]

    tp = selected[selected.label == 1].groupby(
        "source1_entity_id"
    ).size()

    pred_count = selected.groupby("source1_entity_id").size()

    actual = df[df.label == 1].groupby(
        "source1_entity_id"
    ).size()

    ids = set(actual.index)

    f_scores = []

    for sid in ids:
        t = tp.get(sid, 0)
        p = pred_count.get(sid, 0)
        a = actual.get(sid, 0)

        if p == 0 and a == 0:
            f_scores.append(1.0)
            continue

        precision = t / p if p else 0
        recall = t / a if a else 0

        if precision + recall == 0:
            f05 = 0
        else:
            f05 = 1.25 * precision * recall / (
                0.25 * precision + recall
            )

        f_scores.append(f05)

    macro_f05 = np.mean(f_scores)

    print(f"threshold={threshold:.2f}  macro_F0.5={macro_f05:.4f}")

    if macro_f05 > best_f05:
        best_f05 = macro_f05
        best_threshold = threshold

print()
print(f"Best threshold: {best_threshold:.2f}")
print(f"Best macro F0.5: {best_f05:.4f}")

con.close()
