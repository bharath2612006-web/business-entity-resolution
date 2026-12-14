import duckdb
import pandas as pd
import xgboost as xgb
import joblib
import json

con = duckdb.connect()
con.execute("PRAGMA threads=2")
con.execute("PRAGMA memory_limit='3GB'")
con.execute("PRAGMA temp_directory='work/duckdb_tmp'")

print("Loading labels...")

con.execute("""
CREATE TEMP TABLE ground_truth AS
SELECT
    source1_entity_id,
    unnest(string_split(matched_entity_ids, ',')) AS candidate_entity_id
FROM read_csv(
    'data/train_ground_truth.tsv',
    delim='\t',
    header=true
)
WHERE matched_entity_ids <> ''
""")

print("Creating labels...")

con.execute("""
COPY (
    SELECT
        f.*,
        CASE
            WHEN g.source1_entity_id IS NOT NULL THEN 1
            ELSE 0
        END AS label
    FROM read_csv(
        'work/train_features.tsv',
        delim='\t',
        header=true
    ) f
    LEFT JOIN ground_truth g
      ON f.source1_entity_id = g.source1_entity_id
     AND f.candidate_entity_id = g.candidate_entity_id
)
TO 'work/train_labeled.tsv'
WITH (
    FORMAT CSV,
    DELIMITER '\t',
    HEADER
)
""")

print("Loading labeled data...")

features = [
    "name_edit_distance",
    "address_edit_distance",
    "name_exact",
    "address_exact",
    "country_match",
    "name_len_diff",
    "address_len_diff"
]

df = pd.read_csv(
    "work/train_labeled.tsv",
    sep="\t",
    usecols=features + ["label"]
)

print(f"Training rows: {len(df):,}")
print(f"Positive pairs: {df.label.sum():,}")
print(f"Negative pairs: {(df.label == 0).sum():,}")

pos = df[df.label == 1]
neg = df[df.label == 0]

max_neg = min(len(neg), max(len(pos) * 10, 200_000))

if len(neg) > max_neg:
    neg = neg.sample(max_neg, random_state=42)

train = pd.concat([pos, neg]).sample(frac=1, random_state=42)

X = train[features]
y = train["label"]

print(f"Final training rows: {len(train):,}")

model = xgb.XGBClassifier(
    n_estimators=600,
    max_depth=7,
    learning_rate=0.05,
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
