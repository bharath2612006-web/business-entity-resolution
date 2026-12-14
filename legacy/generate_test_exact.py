import duckdb

DB = "work/test_lookup.duckdb"

con = duckdb.connect(DB)
con.execute("PRAGMA threads=2")
con.execute("PRAGMA memory_limit='3GB'")
con.execute("PRAGMA preserve_insertion_order=false")
con.execute("PRAGMA temp_directory='work/duckdb_tmp'")

print("Creating persistent Source2/3 lookup...")

con.execute("""
CREATE TABLE IF NOT EXISTS test_lookup AS
SELECT
    entity_id,
    country,
    regexp_replace(lower(business_name), '[^a-z0-9]', '', 'g') AS name_key,
    regexp_replace(lower(business_address), '[^a-z0-9]', '', 'g') AS addr_key
FROM (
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
)
""")

print("Creating persistent Source1 keys...")

con.execute("""
CREATE TABLE IF NOT EXISTS test_source1_keys AS
SELECT
    entity_id,
    country,
    regexp_replace(lower(business_name), '[^a-z0-9]', '', 'g') AS name_key,
    regexp_replace(lower(business_address), '[^a-z0-9]', '', 'g') AS addr_key
FROM read_csv(
    'data/test_source1.tsv',
    delim='\t',
    header=true
)
""")

print("Generating name candidates...")

con.execute("""
COPY (
    SELECT DISTINCT
        a.entity_id AS source1_entity_id,
        b.entity_id AS candidate_entity_id
    FROM test_source1_keys a
    JOIN test_lookup b
      ON a.country = b.country
     AND a.name_key <> ''
     AND a.name_key = b.name_key
)
TO 'work/test_candidate_name.tsv'
WITH (FORMAT CSV, DELIMITER '\t', HEADER)
""")

print("Name candidates done.")

print("Generating address candidates...")

con.execute("""
COPY (
    SELECT DISTINCT
        a.entity_id AS source1_entity_id,
        b.entity_id AS candidate_entity_id
    FROM test_source1_keys a
    JOIN test_lookup b
      ON a.country = b.country
     AND a.addr_key <> ''
     AND a.addr_key = b.addr_key
)
TO 'work/test_candidate_addr.tsv'
WITH (FORMAT CSV, DELIMITER '\t', HEADER)
""")

print("Address candidates done.")

print("Combining candidates...")

con.execute("""
COPY (
    SELECT DISTINCT
        source1_entity_id,
        candidate_entity_id
    FROM (
        SELECT * FROM read_csv(
            'work/test_candidate_name.tsv',
            delim='\t',
            header=true
        )
        UNION ALL
        SELECT * FROM read_csv(
            'work/test_candidate_addr.tsv',
            delim='\t',
            header=true
        )
    )
)
TO 'work/test_candidate_exact.tsv'
WITH (FORMAT CSV, DELIMITER '\t', HEADER)
""")

count = con.execute("""
SELECT COUNT(*)
FROM read_csv(
    'work/test_candidate_exact.tsv',
    delim='\t',
    header=true
)
""").fetchone()[0]

print(f"Final exact candidates: {count:,}")

con.close()
