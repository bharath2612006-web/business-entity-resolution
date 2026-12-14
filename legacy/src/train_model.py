import json
import joblib
import pandas as pd
from xgboost import XGBClassifier
from .config import data_file, WORK_DIR, MODEL_DIR
from .features import FEATURES

def load_labels():
    gt = pd.read_csv(data_file("train_ground_truth.tsv"), sep="\t", dtype=str, keep_default_na=False)
    pairs = []
    for r in gt.itertuples(index=False):
        s1 = r.source1_entity_id
        ids = [x for x in str(r.matched_entity_ids).split(",") if x]
        for x in ids:
            pairs.append((s1, x))
    return set(pairs)

def main():
    df = pd.read_csv(WORK_DIR / "train_features.tsv", sep="\t")
    positives = load_labels()
    df["label"] = [
        int((a, b) in positives)
        for a, b in zip(df.source1_entity_id, df.candidate_entity_id)
    ]

    # Downsample only the huge negative class. Keep all positives.
    pos = df[df.label == 1]
    neg = df[df.label == 0]
    if len(neg) > max(10 * len(pos), 200_000):
        neg = neg.sample(max(10 * len(pos), 200_000), random_state=42)
    train = pd.concat([pos, neg]).sample(frac=1, random_state=42)

    X, y = train[FEATURES], train.label
    model = XGBClassifier(
        n_estimators=900,
        max_depth=8,
        learning_rate=0.035,
        subsample=0.85,
        colsample_bytree=0.85,
        min_child_weight=3,
        reg_lambda=2.0,
        objective="binary:logistic",
        eval_metric="logloss",
        tree_method="hist",
        n_jobs=-1,
        random_state=42,
    )
    model.fit(X, y)
    joblib.dump(model, MODEL_DIR / "matcher.joblib")
    with open(MODEL_DIR / "features.json", "w") as f:
        json.dump(FEATURES, f)
    print(f"positives={len(pos):,}, negatives_used={len(neg):,}")
    print("saved models/matcher.joblib")

if __name__ == "__main__":
    main()
