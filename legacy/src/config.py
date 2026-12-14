import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
WORK_DIR = Path(os.getenv("WORK_DIR", "work"))
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "output"))
MODEL_DIR = Path("models")

for d in (WORK_DIR, OUTPUT_DIR, MODEL_DIR):
    d.mkdir(parents=True, exist_ok=True)

def data_file(name: str) -> Path:
    p = DATA_DIR / name
    if not p.exists():
        raise FileNotFoundError(f"Missing data file: {p}")
    return p
