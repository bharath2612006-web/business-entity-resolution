from pathlib import Path
import pandas as pd
from collections import defaultdict
from .config import data_file, WORK_DIR
from .io_utils import read_tsv
from .normalize import name_keys, address_keys

def prepare(df):
    rows = []
    for r in df.itertuples(index=False):
        nk = name_keys(r.business_name)
        ak = address_keys(r.business_address)
        rows.append({
            "entity_id": r.entity_id,
            "business_name": r.business_name,
            "business_address": r.business_address,
            "country": r.country,
            **nk, **ak
        })
    return pd.DataFrame(rows)

def build_index(df):
    # Multiple inverted indexes. Candidate union is used to preserve recall.
    fields = [
        "country",
        "name_compact",
        "name_first",
        "name_first2",
        "name_prefix6",
        "addr_compact",
        "addr_prefix8",
    ]
    indexes = {}
    for f in fields:
        d = defaultdict(list)
        for i, v in enumerate(df[f].astype(str)):
            if v:
                d[(df.at[i, "country"], v)].append(i)
        indexes[f] = d
    return indexes

def generate_candidates(s1, s23):
    indexes = build_index(s23)
    fields = list(indexes)
    out = []
    for i, r in s1.iterrows():
        seen = set()
        for f in fields:
            v = r[f]
            if not v:
                continue
            for j in indexes[f].get((r["country"], v), []):
                seen.add(j)
        for j in seen:
            out.append((r["entity_id"], s23.at[j, "entity_id"]))
    return pd.DataFrame(out, columns=["source1_entity_id", "candidate_entity_id"]).drop_duplicates()

def main(split="train"):
    s1 = prepare(read_tsv(data_file(f"{split}_source1.tsv")))
    s2 = prepare(read_tsv(data_file(f"{split}_source2.tsv")))
    s3 = prepare(read_tsv(data_file(f"{split}_source3.tsv")))
    s23 = pd.concat([s2, s3], ignore_index=True)
    cand = generate_candidates(s1, s23)
    out = WORK_DIR / f"{split}_candidate_pairs.tsv"
    cand.to_csv(out, sep="\t", index=False)
    print(f"{split}: {len(s1):,} S1 rows -> {len(cand):,} candidate pairs")
    print(f"saved {out}")

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--split", choices=["train", "test"], required=True)
    args = p.parse_args()
    main(args.split)
