import re
import numpy as np
import pandas as pd
from rapidfuzz import fuzz

def jaccard(a, b):
    A, B = set(str(a).split()), set(str(b).split())
    if not A and not B:
        return 1.0
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)

def numeric_tokens(s):
    return set(re.findall(r"\d+", str(s)))

def pair_features(a, b):
    an, bn = str(a.business_name), str(b.business_name)
    aa, ba = str(a.business_address), str(b.business_address)
    ac, bc = str(a.country), str(b.country)

    return {
        "name_ratio": fuzz.ratio(an, bn) / 100,
        "name_partial": fuzz.partial_ratio(an, bn) / 100,
        "name_token_sort": fuzz.token_sort_ratio(an, bn) / 100,
        "name_token_set": fuzz.token_set_ratio(an, bn) / 100,
        "name_jaccard": jaccard(an, bn),
        "address_ratio": fuzz.ratio(aa, ba) / 100,
        "address_partial": fuzz.partial_ratio(aa, ba) / 100,
        "address_token_sort": fuzz.token_sort_ratio(aa, ba) / 100,
        "address_token_set": fuzz.token_set_ratio(aa, ba) / 100,
        "address_jaccard": jaccard(aa, ba),
        "country_match": float(ac == bc),
        "numeric_token_overlap": float(bool(numeric_tokens(aa) & numeric_tokens(ba))),
        "name_len_diff": abs(len(an) - len(bn)),
        "address_len_diff": abs(len(aa) - len(ba)),
    }

FEATURES = [
    "name_ratio","name_partial","name_token_sort","name_token_set","name_jaccard",
    "address_ratio","address_partial","address_token_sort","address_token_set",
    "address_jaccard","country_match","numeric_token_overlap",
    "name_len_diff","address_len_diff"
]
