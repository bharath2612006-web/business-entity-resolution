"""Shared normalization, candidate indexing and pair comparison."""

import re
import unicodedata

from rapidfuzz import fuzz

ALIASES = dict(
    rd="road",
    st="street",
    ave="avenue",
    blvd="boulevard",
    ste="suite",
    bangalore="bengaluru",
    pvt="private",
    ltd="limited",
    ln="lane",
    dr="drive",
    co="company",
    shree="sri",
    corp="corporation",
)
LEGAL = {"inc", "llc", "private", "limited", "plc", "company", "corporation", "llp"}


def clean(value, name=False):
    raw = unicodedata.normalize("NFKD", (value or "").casefold().replace("&", " and "))
    words = re.findall(
        r"[^\W_]+", "".join(x for x in raw if not unicodedata.combining(x))
    )
    words = [ALIASES.get(w, w) for w in words]
    if name:
        while len(words) > 1 and words[-1] in LEGAL:
            words.pop()
    return " ".join(words)


def keys(name, address):
    n, a = clean(name, True), clean(address)
    nums = re.findall(r"\b\d+\b", a)
    postal = next((x for x in reversed(nums) if 5 <= len(x) <= 6), "")
    house = next((x for x in nums if x != postal), "")
    compact = n.replace(" ", "")
    sound = compact[:1] + re.sub("[aeiouyh ]", "", compact[1:])[:5]
    return n, a, postal, house, sound


def compare(n, a, z, h, m, b, p, k, frequency):
    def ratios(x, y):
        if not x or not y:
            return (0.0,) * 4
        return (
            fuzz.ratio(x, y) / 100,
            fuzz.token_sort_ratio(x, y) / 100,
            fuzz.token_set_ratio(x, y) / 100,
            float(x == y),
        )

    def agree(x, y):
        return 0 if not x or not y else 1 if x == y else -1

    return (
        *ratios(n, m),
        *ratios(a, b),
        agree(z, p),
        agree(h, k),
        int(not n or not m),
        int(not a or not b),
        1 / max(1, frequency),
        abs(len(n) - len(m)),
        abs(len(a) - len(b)),
    )


FEATURES = [
    f"{x}_{y}" for x in ("name", "address") for y in ("ratio", "sort", "set", "exact")
] + [
    "postal",
    "house",
    "missing_name",
    "missing_address",
    "rarity",
    "name_gap",
    "address_gap",
]


def baseline(values):
    """Conservative interactive score, explicitly not a probability."""
    n, ns, nt, _, a, ads, at, _, postal, house, mn, ma, rare, *_ = values
    name = 0.45 * n + 0.35 * ns + 0.2 * nt
    address = 0.45 * a + 0.35 * ads + 0.2 * at
    score = 0.57 * name + 0.43 * address - 0.15 * (postal < 0) - 0.13 * (house < 0)
    if ma or mn:
        score = max(name, address) * 0.76
    return round(max(0, score - 0.06 * (1 - rare) * (address < 0.95)) * 100, 1)


def extra_pairs(db, mode, count):
    """Small-corpus retrieval. Fit independently per country and partition."""
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.neighbors import NearestNeighbors

    for country, part, size in db.sql(
        "select c, part, count(*) from records group by all"
    ).fetchall():
        if size > 30000:
            raise ValueError(
                "Vector retrieval is limited to 30k rows per country and fold. Use keys for large datasets."
            )
        rows = db.execute(
            "select id, ref, n || ' ' || a from records where c=? and part=? and (n!='' or a!='') order by ref,id",
            [country, part],
        ).fetchall()
        cut = sum(not r[1] for r in rows)
        if not cut or cut == len(rows):
            continue
        vec = TfidfVectorizer(
            analyzer="char_wb", ngram_range=(2, 4), max_features=60000
        )
        x = vec.fit_transform([r[2] for r in rows])
        if mode == "embedding" and min(x.shape) > 3:
            x = TruncatedSVD(min(64, min(x.shape) - 1), random_state=42).fit_transform(
                x
            )
        index = NearestNeighbors(metric="cosine", n_neighbors=min(count, cut)).fit(
            x[:cut]
        )
        for start in range(cut, len(rows), 256):
            distances, neighbors = index.kneighbors(x[start : start + 256])
            yield from (
                (rows[start + i][0], rows[j][0], mode)
                for i, group in enumerate(neighbors)
                for j, d in zip(group, distances[i])
                if d < 0.85
            )


def block(db, limit=120, mode="keys", neighbors=5):
    # Name and address equality, postal prefix, phonetic and house-number blocks.
    db.execute(
        """
    create or replace temp table idx as
    with exploded as (
      select id,ref,c,part,unnest([
        'name:'||replace(n,' ',''), 'address:'||replace(a,' ',''),
        'zip:'||if(z!='' and n!='',z||left(n,2),''),
        'sound:'||s, 'house:'||if(h!='' and n!='',h||left(n,3),''),
        'local:'||if(h!='' and a!='',h||left(regexp_replace(a,'[0-9 ]','','g'),6),'')
      ]) as token from records
    )
    select * from exploded where right(token,1)!=':'
    qualify count(*) over(partition by part,c,token)<=?
    """,
        [limit],
    )
    db.execute("""create or replace temp table raw_pairs as
      select x.id as sid,y.id as cid,split_part(x.token,':',1) as route
      from idx x join idx y using(part,c,token) where x.ref and not y.ref""")
    db.execute("drop table idx")
    if mode != "keys":
        import pandas as pd

        extra = pd.DataFrame(
            extra_pairs(db, mode, neighbors), columns=["sid", "cid", "route"]
        )
        if len(extra):
            db.execute("insert into raw_pairs select * from extra")
    db.execute("""create or replace temp table pairs as
      select sid,cid,string_agg(distinct route,',' order by route) routes
      from raw_pairs group by sid,cid""")
    db.execute("drop table raw_pairs")


def prepare(db):
    db.execute("""create or replace temp table records as
    select *, count(*) over(partition by part,c,n) freq from normalized""")


def comparisons(db):
    db.execute("""create or replace temp view comparisons as
      select sid,cid,x.part,routes,x.n,x.a,x.z,x.h,y.n m,y.a b,y.z p,y.h k,x.freq
      from pairs join records x on x.id=sid join records y on y.id=cid""")
