import pandas as pd
from sklearn.metrics import precision_score, recall_score
from .config import WORK_DIR, data_file
from .features import FEATURES
import joblib

def f05(p, r):
    return 0.0 if (p == 0 and r == 0) else 1.25*p*r/(0.25*p+r)

def main():
    df = pd.read_csv(WORK_DIR / "train_features.tsv", sep="\t")
    gt = pd.read_csv(data_file("train_ground_truth.tsv"), sep="\t", dtype=str, keep_default_na=False)
    positives = set()
    for r in gt.itertuples(index=False):
        for x in str(r.matched_entity_ids).split(","):
            if x:
                positives.add((r.source1_entity_id, x))
    y = [int((a,b) in positives) for a,b in zip(df.source1_entity_id, df.candidate_entity_id)]
    model = joblib.load("models/matcher.joblib")
    prob = model.predict_proba(df[FEATURES])[:,1]
    threshold = float(open("models/threshold.txt").read())
    pred = (prob >= threshold).astype(int)
    p = precision_score(y,pred,zero_division=0)
    r = recall_score(y,pred,zero_division=0)
    print({"precision":p,"recall":r,"F0.5":f05(p,r),"threshold":threshold})

if __name__ == "__main__":
    main()
