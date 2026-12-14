import joblib
import pandas as pd
from sklearn.metrics import precision_score, recall_score
from .config import WORK_DIR, MODEL_DIR
from .features import FEATURES

def f05(p, r):
    if p == 0 and r == 0:
        return 0.0
    return 1.25 * p * r / (0.25 * p + r)

def main():
    df = pd.read_csv(WORK_DIR / "train_features.tsv", sep="\t")
    gt = pd.read_csv(
        __import__("src.config", fromlist=["data_file"]).data_file("train_ground_truth.tsv"),
        sep="\t", dtype=str, keep_default_na=False
    )
    positives = set()
    for r in gt.itertuples(index=False):
        for x in str(r.matched_entity_ids).split(","):
            if x:
                positives.add((r.source1_entity_id, x))

    y = [int((a,b) in positives) for a,b in zip(df.source1_entity_id, df.candidate_entity_id)]
    model = joblib.load(MODEL_DIR / "matcher.joblib")
    prob = model.predict_proba(df[FEATURES])[:,1]

    best = None
    for t in [x/100 for x in range(50, 100)]:
        pred = (prob >= t).astype(int)
        p = precision_score(y, pred, zero_division=0)
        r = recall_score(y, pred, zero_division=0)
        score = f05(p, r)
        row = (score, t, p, r)
        if best is None or row[0] > best[0]:
            best = row

    print(f"best_pairwise_F0.5={best[0]:.6f} threshold={best[1]:.2f} precision={best[2]:.6f} recall={best[3]:.6f}")
    with open(MODEL_DIR / "threshold.txt", "w") as f:
        f.write(str(best[1]))

if __name__ == "__main__":
    main()
