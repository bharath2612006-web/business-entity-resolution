from pathlib import Path
import pandas as pd
from .config import data_file, WORK_DIR, OUTPUT_DIR

def main():
    s1 = pd.read_csv(data_file("test_source1_cleaned.tsv"), sep="\t", dtype=str, keep_default_na=False)
    pred = pd.read_csv(WORK_DIR / "test_predictions.tsv", sep="\t")
    threshold = float(Path("models/threshold.txt").read_text().strip())

    pred = pred[pred.match_probability >= threshold]

    grouped = (
        pred.groupby("source1_entity_id")["candidate_entity_id"]
        .apply(lambda x: ",".join(dict.fromkeys(x.astype(str))))
        .to_dict()
    )

    rows = []
    for sid in s1.entity_id:
        rows.append({
            "source1_entity_id": sid,
            "matched_entity_ids": grouped.get(sid, "")
        })

    out = pd.DataFrame(rows)
    out.to_csv(OUTPUT_DIR / "matching_results.tsv", sep="\t", index=False)

    # Candidate file must contain every candidate considered by the matcher.
    candidates = (
        pd.read_csv(WORK_DIR / "test_candidate_pairs.tsv", sep="\t")
        .groupby("source1_entity_id")["candidate_entity_id"]
        .apply(lambda x: ",".join(dict.fromkeys(x.astype(str))))
        .to_dict()
    )
    cand_rows = [{
        "source1_entity_id": sid,
        "candidate_entity_ids": candidates.get(sid, "")
    } for sid in s1.entity_id]
    pd.DataFrame(cand_rows).to_csv(OUTPUT_DIR / "candidate_pairs.tsv", sep="\t", index=False)

    print(f"threshold={threshold}")
    print(f"saved {OUTPUT_DIR / 'matching_results.tsv'}")
    print(f"saved {OUTPUT_DIR / 'candidate_pairs.tsv'}")

if __name__ == "__main__":
    main()
