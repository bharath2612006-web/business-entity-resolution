import pandas as pd
from .config import data_file, WORK_DIR
from .io_utils import read_tsv
from .features import pair_features, FEATURES

def load_source_rows(split):
    names = [
        f"{split}_source1.tsv",
        f"{split}_source2.tsv",
        f"{split}_source3.tsv",
    ]
    frames = [read_tsv(data_file(x)) for x in names]
    all_rows = pd.concat(frames, ignore_index=True).drop_duplicates("entity_id")
    return all_rows.set_index("entity_id")

def main(split):
    pairs = pd.read_csv(WORK_DIR / f"{split}_candidate_pairs.tsv", sep="\t", dtype=str)
    rows = load_source_rows(split)
    out = []
    for p in pairs.itertuples(index=False):
        a, b = rows.loc[p.source1_entity_id], rows.loc[p.candidate_entity_id]
        f = pair_features(a, b)
        f.update({
            "source1_entity_id": p.source1_entity_id,
            "candidate_entity_id": p.candidate_entity_id,
        })
        out.append(f)
    df = pd.DataFrame(out)
    cols = ["source1_entity_id","candidate_entity_id"] + FEATURES
    df[cols].to_csv(WORK_DIR / f"{split}_features.tsv", sep="\t", index=False)
    print(f"saved {len(df):,} rows")

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--split", choices=["train","test"], required=True)
    main(p.parse_args().split)
