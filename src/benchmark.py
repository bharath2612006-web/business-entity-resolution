"""Generate a repeatable synthetic challenge fixture, unrelated to real records."""

import csv
import random
from pathlib import Path


def generate():
    root = Path("work/fixture")
    root.mkdir(parents=True, exist_ok=True)
    rng = random.Random(87)
    for split, size in [("train", 1600), ("test", 300)]:
        rows = [[] for _ in range(4)]
        for i in range(size):
            country = rng.choice(
                ["US", "India"] + (["France"] if split == "test" else [])
            )
            name = (
                rng.choice(
                    "Amber Atlas Bloom Canal Drift Echo Elm Fern Flora Glen Grove Indigo Jade Kite Oak Pike Pine Red River South Star Stone Sun Valley West".split()
                )
                + " "
                + rng.choice(
                    "Books Labs Café Hotel Foods Motors Medical Paper Works Market Retail Studio".split()
                )
            )
            street = rng.choice(
                "Lake Park Mill Hill Oak Central West Station South".split()
            )
            address = (
                f"{rng.randrange(1, 70)} {street} Road {rng.randrange(10000, 10030)}"
            )
            sid = f"S1-{i}"
            rows[1].append([sid, name, address, country])
            matches = []
            for j in range(rng.randrange(4)):
                source = rng.choice([2, 3])
                cid = f"S{source}-{i * 4 + j}"
                matches.append(cid)
                nm = rng.choice(
                    [
                        name,
                        name + " Ltd",
                        name[1:],
                        name.replace(" ", "a "),
                        name.split()[0],
                        name[::-1],
                    ]
                )
                addr = rng.choice(
                    [
                        address,
                        address.replace("Road", "Rd"),
                        address[:-6],
                        "",
                        address[2:],
                        address.replace(street, "Center"),
                    ]
                )
                rows[source].append([cid, nm, addr, country])
            rows[0].append([sid, ",".join(matches)])
        for i, group in enumerate(rows):
            if split == "test" and not i:
                continue
            label = f"source{i}" if i else "ground_truth"
            with (root / f"{split}_{label}.tsv").open("w") as f:
                writer = csv.writer(f, delimiter="\t", lineterminator="\n")
                writer.writerow(
                    ["entity_id", "business_name", "business_address", "country"]
                    if i
                    else ["source1_entity_id", "matched_entity_ids"]
                )
                writer.writerows(group)


if __name__ == "__main__":
    generate()
