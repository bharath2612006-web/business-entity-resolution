import duckdb
import pandas as pd
import xgboost as xgb
import joblib
import json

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

print("Sampling training data...")

# Keep 500k positive + 1M negative examples.
# This is much faster while still giving the model plenty of examples.
query = f"""
SELECT {",".join(features)}, label
FROM read_csv(
    'work/train_labeled.tsv',
    delim='\\t',
    header=true
)
WHERE label = 1
USING SAMPLE reservoir(500000 ROWS) REPEATABLE(42)

UNION ALL

SELECT {",".join(features)}, label
FROM read_csv(
    'work/train_labeled.tsv',
    delim='\\t',
    header=true
)
WHERE label = 0
USING SAMPLE reservoir(1000000 ROWS) REPEATABLE(42)
"""

df = con.execute(query).fetchdf()

print(f"Training rows: {len(df):,}")
print(f"Positive: {(df.label == 1).sum():,}")
print(f"Negative: {(df.label == 0).sum():,}")

X = df[features]
y = df["label"]

model = xgb.XGBClassifier(
    n_estimators=300,
    max_depth=6,
    learning_rate=0.08,
    subsample=0.85,
    colsample_bytree=0.9,
    min_child_weight=3,
    reg_lambda=2.0,
    objective="binary:logistic",
    eval_metric="logloss",
    tree_method="hist",
    n_jobs=2,
    random_state=42
)

print("Training XGBoost...")

model.fit(X, y)

joblib.dump(model, "models/matcher_safe.joblib")

with open("models/features_safe.json", "w") as f:
    json.dump(features, f)

print("Model saved: models/matcher_safe.joblib")

con.close()
