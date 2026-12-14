from pathlib import Path
import pandas as pd

REQUIRED = ["entity_id", "business_name", "business_address", "country"]

def read_tsv(path: Path) -> pd.DataFrame:
    # Keep strings as strings and avoid accidental numeric conversion.
    return pd.read_csv(
        path,
        sep="\t",
        dtype=str,
        keep_default_na=False,
        na_filter=False,
    )

def validate_schema(df: pd.DataFrame, name: str):
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"{name}: missing columns {missing}")
