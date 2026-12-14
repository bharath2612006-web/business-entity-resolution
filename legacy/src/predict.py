import joblib
import pandas as pd
from .config import WORK_DIR, MODEL_DIR
from .features import FEATURES

def main():
    df = pd.read_csv(WORK_DIR / "test_features.tsv", sep="\t")
    model = joblib.load(MODEL_DIR / "matcher.joblib")
    df["match_probability"] = model.predict_proba(df[FEATURES])[:,1]
    df.to_csv(WORK_DIR / "test_predictions.tsv", sep="\t", index=False)
    print(f"saved {len(df):,} predictions")

if __name__ == "__main__":
    main()
