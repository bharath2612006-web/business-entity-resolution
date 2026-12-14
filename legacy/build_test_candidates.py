import duckdb
from pathlib import Path

con = duckdb.connect()
con.execute("PRAGMA threads=2")
con.execute("PRAGMA memory_limit='3GB'")
con.execute("PRAGMA preserve_insertion_order=false")
con.execute("PRAGMA temp_directory='work/duckdb_tmp'")

print("Building exact test candidates...")

# Exact normalized/compact name OR address, same country
con.execute("""
COPY (
    SELECT DISTINCT
        a.entity_id AS source1_entity_id,
        b.entity_id AS candidate_entity_id

    FROM read_csv(
        'data/test_source1.tsv',
        delim='\t',
        header=true
    ) a

    JOIN (
        SELECT * FROM read_csv(
            'data/test_source2.tsv',
            delim='\t',
            header=true
        )
        UNION ALL
        SELECT * FROM read_csv(
            'data/test_source3.tsv',
            delim='\t',
            header=true
        )
    ) b
      ON a.country = b.country
     AND (
        regexp_replace(
            lower(a.business_name),
            '[^a-z0-9]', '', 'g'
        ) =
        regexp_replace(
            lower(b.business_name),
            '[^a-z0-9]', '', 'g'
        )

        OR

        regexp_replace(
            lower(a.business_address),
            '[^a-z0-9]', '', 'g'
        ) =
        regexp_replace(
            lower(b.business_address),
            '[^a-z0-9]', '', 'g'
        )
     )
)
TO 'work/test_candidate_exact.tsv'
WITH (
    FORMAT CSV,
    DELIMITER '\t',
    HEADER
)
""")

print("Exact test candidates created.")

con.close()
