import duckdb

con = duckdb.connect()
con.execute("PRAGMA threads=2")
con.execute("PRAGMA memory_limit='3GB'")
con.execute("PRAGMA preserve_insertion_order=false")
con.execute("PRAGMA temp_directory='work/duckdb_tmp'")

print("Creating output directory...")

con.execute("CREATE OR REPLACE TEMP TABLE predictions AS SELECT * FROM read_csv('work/test_predictions.tsv', delim='\t', header=true)")
con.execute("CREATE OR REPLACE TEMP TABLE candidates AS SELECT * FROM read_csv('work/test_candidate_exact.tsv', delim='\t', header=true)")
con.execute("CREATE OR REPLACE TEMP TABLE source1 AS SELECT entity_id FROM read_csv('data/test_source1.tsv', delim='\t', header=true)")

print("Creating matching_results.tsv...")

con.execute("""
COPY (
    SELECT
        s.entity_id AS source1_entity_id,
        COALESCE(
            string_agg(p.candidate_entity_id, ',' ORDER BY p.candidate_entity_id),
            ''
        ) AS matched_entity_ids
    FROM source1 s
    LEFT JOIN predictions p
      ON s.entity_id = p.source1_entity_id
    GROUP BY s.entity_id
)
TO 'output/matching_results.tsv'
WITH (FORMAT CSV, DELIMITER '\t', HEADER)
""")

print("Creating candidate_pairs.tsv...")

con.execute("""
COPY (
    SELECT DISTINCT
        source1_entity_id,
        candidate_entity_id
    FROM candidates
)
TO 'output/candidate_pairs.tsv'
WITH (FORMAT CSV, DELIMITER '\t', HEADER)
""")

rows = con.execute("""
SELECT COUNT(*)
FROM read_csv(
    'output/matching_results.tsv',
    delim='\t',
    header=true
)
""").fetchone()[0]

matches = con.execute("""
SELECT COUNT(*)
FROM read_csv(
    'output/matching_results.tsv',
    delim='\t',
    header=true
)
WHERE matched_entity_ids <> ''
""").fetchone()[0]

candidate_count = con.execute("""
SELECT COUNT(*)
FROM read_csv(
    'output/candidate_pairs.tsv',
    delim='\t',
    header=true
)
""").fetchone()[0]

print()
print(f"Source1 rows in submission: {rows:,}")
print(f"Source1 with matches: {matches:,}")
print(f"Candidate pairs: {candidate_count:,}")

con.close()
