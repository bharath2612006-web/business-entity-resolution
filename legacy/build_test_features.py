import duckdb

con = duckdb.connect("work/test_lookup.duckdb")
con.execute("PRAGMA threads=2")
con.execute("PRAGMA memory_limit='3GB'")
con.execute("PRAGMA preserve_insertion_order=false")
con.execute("PRAGMA temp_directory='work/duckdb_tmp'")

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

    JOIN test_lookup b
      ON c.candidate_entity_id = b.entity_id
)
TO 'work/test_features.tsv'
WITH (
    FORMAT CSV,
    DELIMITER '\t',
    HEADER
)
""")

count = con.execute("""
SELECT COUNT(*)
FROM read_csv(
    'work/test_features.tsv',
    delim='\t',
    header=true
)
""").fetchone()[0]

print(f"Test feature rows: {count:,}")

con.close()
