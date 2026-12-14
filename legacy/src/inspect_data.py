from .config import data_file
from .io_utils import read_tsv, validate_schema

FILES = [
    "train_source1_cleaned.tsv",
    "train_source2_cleaned.tsv",
    "train_source3_cleaned.tsv",
    "test_source1_cleaned.tsv",
    "test_source2_cleaned.tsv",
    "test_source3_cleaned.tsv",
]

for f in FILES:
    df = read_tsv(data_file(f))
    validate_schema(df, f)
    print(f"{f}: rows={len(df):,}, columns={list(df.columns)}")
    print(df.head(2).to_string(index=False))
    print("-" * 80)
