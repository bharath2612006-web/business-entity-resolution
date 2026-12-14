import duckdb

con = duckdb.connect()
con.execute("PRAGMA threads=2")
con.execute("PRAGMA memory_limit='3GB'")
con.execute("PRAGMA preserve_insertion_order=false")
con.execute("PRAGMA temp_directory='work/duckdb_tmp'")

print("Building Source2/3 lookup table...")

con.execute("""
CREATE OR REPLACE TABLE test_lookup AS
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

print("Lookup table created.")

print("Building indexes...")

con.execute("""
CREATE INDEX idx_test_name
ON test_lookup(country, name_key)
""")

con.execute("""
CREATE INDEX idx_test_addr
ON test_lookup(country, addr_key)
""")

print("Indexes created.")

print("Building Source1 keys...")

con.execute("""
CREATE OR REPLACE TABLE test_source1_keys AS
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

print("Source1 keys created.")

con.close()
print("DONE")
