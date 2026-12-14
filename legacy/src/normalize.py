import re
import unicodedata

def norm_text(s: str) -> str:
    s = "" if s is None else str(s)
    s = unicodedata.normalize("NFKC", s).lower().strip()
    s = re.sub(r"\s+", " ", s)
    return s

def compact(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", norm_text(s))

def tokens(s: str):
    return [x for x in norm_text(s).split() if x]

def name_keys(name: str):
    n = norm_text(name)
    ts = tokens(n)
    compacted = compact(n)
    return {
        "name_exact": n,
        "name_compact": compacted,
        "name_first": ts[0] if ts else "",
        "name_first2": " ".join(ts[:2]),
        "name_prefix6": compacted[:6],
    }

def address_keys(address: str):
    n = norm_text(address)
    ts = tokens(n)
    compacted = compact(n)
    # A few conservative keys. Do not over-normalize addresses.
    return {
        "addr_exact": n,
        "addr_compact": compacted,
        "addr_first2": " ".join(ts[:2]),
        "addr_prefix8": compacted[:8],
    }
