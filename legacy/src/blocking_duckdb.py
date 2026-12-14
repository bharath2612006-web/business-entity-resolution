import duckdb
from pathlib import Path

from .config import data_file, WORK_DIR


def main(split="train"):
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    out = WORK_DIR / f"{split}_candidate_pairs.tsv"

    # Remove old output if present
    if out.exists():
        out.unlink()

    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    con.execute("PRAGMA memory_limit='4GB'")
    con.execute("PRAGMA temp_directory='work/duckdb_tmp'")

    s1 = str(data_file(f"{split}_source1.tsv"))
    s2 = str(data_file(f"{split}_source2.tsv"))
    s3 = str(data_file(f"{split}_source3.tsv"))

    # Create one persistent source table at a time.
    print("Loading Source 1...")
    con.execute(f"""
        CREATE OR REPLACE TABLE s1 AS
        SELECT
            entity_id,
            lower(trim(country)) AS country,

            lower(regexp_replace(
                trim(business_name),
                '[^a-zA-Z0-9]+', '', 'g'
            )) AS name_key,

            left(
                lower(regexp_replace(
                    trim(business_name),
                    '[^a-zA-Z0-9]+', '', 'g'
                )), 6
            ) AS name_prefix,

            lower(regexp_replace(
                trim(business_address),
                '[^a-zA-Z0-9]+', '', 'g'
            )) AS addr_key,

            left(
                lower(regexp_replace(
                    trim(business_address),
                    '[^a-zA-Z0-9]+', '', 'g'
                )), 8
            ) AS addr_prefix

        FROM read_csv_auto(
            '{s1}',
            delim='\\t',
            header=true
        )
    """)

    print("Loading Source 2 + Source 3...")
    con.execute(f"""
        CREATE OR REPLACE TABLE s23 AS

        SELECT
            entity_id,
            lower(trim(country)) AS country,

            lower(regexp_replace(
                trim(business_name),
                '[^a-zA-Z0-9]+', '', 'g'
            )) AS name_key,

            left(
                lower(regexp_replace(
                    trim(business_name),
                    '[^a-zA-Z0-9]+', '', 'g'
                )), 6
            ) AS name_prefix,

            lower(regexp_replace(
                trim(business_address),
                '[^a-zA-Z0-9]+', '', 'g'
            )) AS addr_key,

            left(
                lower(regexp_replace(
                    trim(business_address),
                    '[^a-zA-Z0-9]+', '', 'g'
                )), 8
            ) AS addr_prefix

        FROM read_csv_auto(
            '{s2}',
            delim='\\t',
            header=true
        )

        UNION ALL

        SELECT
            entity_id,
            lower(trim(country)) AS country,

            lower(regexp_replace(
                trim(business_name),
                '[^a-zA-Z0-9]+', '', 'g'
            )) AS name_key,

            left(
                lower(regexp_replace(
                    trim(business_name),
                    '[^a-zA-Z0-9]+', '', 'g'
                )), 6
            ) AS name_prefix,

            lower(regexp_replace(
                trim(business_address),
                '[^a-zA-Z0-9]+', '', 'g'
            )) AS addr_key,

            left(
                lower(regexp_replace(
                    trim(business_address),
                    '[^a-zA-Z0-9]+', '', 'g'
                )), 8
            ) AS addr_prefix

        FROM read_csv_auto(
            '{s3}',
            delim='\\t',
            header=true
        )
    """)

    print("Building compact-key indexes...")

    # These are the safest/highest precision candidates.
    con.execute("""
        CREATE INDEX idx_s23_name
        ON s23(country, name_key)
    """)

    con.execute("""
        CREATE INDEX idx_s23_addr
        ON s23(country, addr_key)
    """)

    print("Generating exact-name candidates...")

    con.execute(f"""
        COPY (
            SELECT
                a.entity_id AS source1_entity_id,
                b.entity_id AS candidate_entity_id
            FROM s1 a
            JOIN s23 b
              ON a.country = b.country
             AND a.name_key <> ''
             AND a.name_key = b.name_key
        )
        TO '{str(WORK_DIR / "cand_name.tsv")}'
        WITH (FORMAT CSV, DELIMITER '\\t', HEADER)
    """)

    print("Generating exact-address candidates...")

    con.execute(f"""
        COPY (
            SELECT
                a.entity_id AS source1_entity_id,
                b.entity_id AS candidate_entity_id
            FROM s1 a
            JOIN s23 b
              ON a.country = b.country
             AND a.addr_key <> ''
             AND a.addr_key = b.addr_key
        )
        TO '{str(WORK_DIR / "cand_addr.tsv")}'
        WITH (FORMAT CSV, DELIMITER '\\t', HEADER)
    """)

    # Prefix candidates are restricted to relatively rare blocks.
    print("Calculating prefix frequencies...")

    con.execute("""
        CREATE OR REPLACE TABLE name_freq AS
        SELECT country, name_prefix, COUNT(*) AS n
        FROM s23
        WHERE name_prefix <> ''
        GROUP BY country, name_prefix
        HAVING COUNT(*) <= 1000
    """)

    con.execute("""
        CREATE OR REPLACE TABLE addr_freq AS
        SELECT country, addr_prefix, COUNT(*) AS n
        FROM s23
        WHERE addr_prefix <> ''
        GROUP BY country, addr_prefix
        HAVING COUNT(*) <= 1000
    """)

    print("Generating rare name-prefix candidates...")

    con.execute(f"""
        COPY (
            SELECT
                a.entity_id AS source1_entity_id,
                b.entity_id AS candidate_entity_id
            FROM s1 a
            JOIN name_freq f
              ON f.country = a.country
             AND f.name_prefix = a.name_prefix
            JOIN s23 b
              ON b.country = a.country
             AND b.name_prefix = a.name_prefix
        )
        TO '{str(WORK_DIR / "cand_name_prefix.tsv")}'
        WITH (FORMAT CSV, DELIMITER '\\t', HEADER)
    """)

    print("Generating rare address-prefix candidates...")

    con.execute(f"""
        COPY (
            SELECT
                a.entity_id AS source1_entity_id,
                b.entity_id AS candidate_entity_id
            FROM s1 a
            JOIN addr_freq f
              ON f.country = a.country
             AND f.addr_prefix = a.addr_prefix
            JOIN s23 b
              ON b.country = a.country
             AND b.addr_prefix = a.addr_prefix
        )
        TO '{str(WORK_DIR / "cand_addr_prefix.tsv")}'
        WITH (FORMAT CSV, DELIMITER '\\t', HEADER)
    """)

    print("Combining and deduplicating candidates...")

    files = [
        WORK_DIR / "cand_name.tsv",
        WORK_DIR / "cand_addr.tsv",
        WORK_DIR / "cand_name_prefix.tsv",
        WORK_DIR / "cand_addr_prefix.tsv",
    ]

    paths = ",".join(
        "'" + str(p).replace("'", "''") + "'"
        for p in files
    )

    con.execute(f"""
        COPY (
            SELECT DISTINCT
                source1_entity_id,
                candidate_entity_id
            FROM read_csv_auto(
                [{paths}],
                delim='\\t',
                header=true
            )
        )
        TO '{str(out)}'
        WITH (FORMAT CSV, DELIMITER '\\t', HEADER)
    """)

    count = con.execute(f"""
        SELECT COUNT(*)
        FROM read_csv_auto(
            '{str(out)}',
            delim='\\t',
            header=true
        )
    """).fetchone()[0]

    print()
    print("=" * 60)
    print(f"{split} candidate pairs: {count:,}")
    print(f"Saved: {out}")
    print("=" * 60)

    con.close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--split",
        choices=["train", "test"],
        required=True
    )

    args = parser.parse_args()
    main(args.split)
