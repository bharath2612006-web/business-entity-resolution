import pandas as pd
import joblib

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

print("Loading test features...")

df = pd.read_csv(
    "work/test_features.tsv",
    sep="\t",
    usecols=[
        "source1_entity_id",
        "candidate_entity_id"
    ] + features
)

print(f"Candidate pairs: {len(df):,}")

print("Scoring...")

df["score"] = model.predict_proba(df[features])[:, 1]

threshold = 0.20

matches = df[df.score >= threshold].copy()

print(f"Matches at threshold {threshold}: {len(matches):,}")

matches[
    ["source1_entity_id", "candidate_entity_id", "score"]
].to_csv(
    "work/test_predictions.tsv",
    sep="\t",
    index=False
)

print("Saved: work/test_predictions.tsv")
