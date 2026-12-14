import duckdb

con = duckdb.connect()
con.execute("PRAGMA threads=2")
con.execute("PRAGMA memory_limit='3GB'")
con.execute("PRAGMA preserve_insertion_order=false")
con.execute("PRAGMA temp_directory='work/duckdb_tmp'")

print("Building training features...")

con.execute("""
COPY (
    SELECT
        c.source1_entity_id,
        c.candidate_entity_id,

        -- Name similarity
        levenshtein(
            lower(trim(a.business_name)),
            lower(trim(b.business_name))
        ) AS name_edit_distance,

        -- Address similarity
        levenshtein(
            lower(trim(a.business_address)),
            lower(trim(b.business_address))
        ) AS address_edit_distance,

        -- Exact normalized name
        CAST(
            regexp_replace(lower(a.business_name), '[^a-z0-9]', '', 'g')
            =
            regexp_replace(lower(b.business_name), '[^a-z0-9]', '', 'g')
            AS INTEGER
        ) AS name_exact,

        -- Exact normalized address
        CAST(
            regexp_replace(lower(a.business_address), '[^a-z0-9]', '', 'g')
            =
            regexp_replace(lower(b.business_address), '[^a-z0-9]', '', 'g')
            AS INTEGER
        ) AS address_exact,

        -- Country
        CAST(a.country = b.country AS INTEGER) AS country_match,

        -- Name length difference
        abs(
            length(a.business_name) -
            length(b.business_name)
        ) AS name_len_diff,

        -- Address length difference
        abs(
            length(a.business_address) -
            length(b.business_address)
        ) AS address_len_diff

    FROM read_csv(
        'work/final_train_candidates.tsv',
        delim='\t',
        header=true
    ) c

    JOIN read_csv(
        'data/train_source1.tsv',
        delim='\t',
        header=true
    ) a
      ON c.source1_entity_id = a.entity_id

    JOIN (
        SELECT * FROM read_csv(
            'data/train_source2.tsv',
            delim='\t',
            header=true
        )

        UNION ALL

        SELECT * FROM read_csv(
            'data/train_source3.tsv',
            delim='\t',
            header=true
        )
    ) b
      ON c.candidate_entity_id = b.entity_id
)
TO 'work/train_features.tsv'
WITH (
    FORMAT CSV,
    DELIMITER '\t',
    HEADER
)
""")

print("Training features created.")

con.close()
