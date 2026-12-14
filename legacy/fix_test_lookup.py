import duckdb

con = duckdb.connect("work/test_lookup.duckdb")
con.execute("PRAGMA threads=2")
con.execute("PRAGMA memory_limit='3GB'")
con.execute("PRAGMA preserve_insertion_order=false")
con.execute("PRAGMA temp_directory='work/duckdb_tmp'")

print("Rebuilding lookup with original fields...")

con.execute("DROP TABLE IF EXISTS test_lookup_full")

con.execute("""
CREATE TABLE test_lookup_full AS
SELECT
    entity_id,
    business_name,
    business_address,
    country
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

print("Lookup ready.")

print("Building test features...")

con.execute("""
COPY (
    SELECT
        c.source1_entity_id,
        c.candidate_entity_id,

        levenshtein(
            lower(trim(a.business_name)),
            lower(trim(b.business_name))
        ) AS name_edit_distance,

        levenshtein(
            lower(trim(a.business_address)),
            lower(trim(b.business_address))
        ) AS address_edit_distance,

        CAST(
            regexp_replace(lower(a.business_name), '[^a-z0-9]', '', 'g')
            =
            regexp_replace(lower(b.business_name), '[^a-z0-9]', '', 'g')
            AS INTEGER
        ) AS name_exact,

        CAST(
            regexp_replace(lower(a.business_address), '[^a-z0-9]', '', 'g')
            =
            regexp_replace(lower(b.business_address), '[^a-z0-9]', '', 'g')
            AS INTEGER
        ) AS address_exact,

        CAST(a.country = b.country AS INTEGER) AS country_match,

        abs(length(a.business_name) - length(b.business_name))
            AS name_len_diff,

        abs(length(a.business_address) - length(b.business_address))
            AS address_len_diff

    FROM read_csv(
        'work/test_candidate_exact.tsv',
        delim='\t',
        header=true
    ) c

    JOIN read_csv(
        'data/test_source1.tsv',
        delim='\t',
        header=true
    ) a
      ON c.source1_entity_id = a.entity_id

    JOIN test_lookup_full b
      ON c.candidate_entity_id = b.entity_id
)
TO 'work/test_features.tsv'
WITH (
    FORMAT CSV,
    DELIMITER '\t',
    HEADER
)
""")

print("Test features created.")

con.close()
