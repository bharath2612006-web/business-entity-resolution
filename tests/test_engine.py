import unittest

import duckdb

from src.api import make_dataset
from src.matching import baseline, clean, compare, keys
from src.metrics import evaluate


class Matching(unittest.TestCase):
    def test_languages(self):
        self.assertEqual(clean("Maison Lumière"), "maison lumiere")
        self.assertTrue(clean("東京"))
        self.assertEqual(clean("Star Pvt Ltd", True), "star")
        self.assertEqual(keys("ABC", "23 Oak Rd 560001")[2:4], ("560001", "23"))

    def test_missing(self):
        self.assertEqual(baseline(compare("", "", "", "", "", "", "", "", 1)), 0)
        self.assertLess(
            baseline(
                compare("star", "12 lane", "", "12", "star", "13 lane", "", "13", 1)
            ),
            90,
        )

    def test_country(self):
        d = make_dataset(
            [
                [["a", "Étoile", "5 Rue", "France"]],
                [["b", "Etoile", "5 rue", "FRANCE"], ["c", "Etoile", "5 rue", "US"]],
            ],
            "test",
            True,
        )
        self.assertEqual([p["b"] for p in d["pairs"]], ["b"])

    def test_no_pairs(self):
        data = make_dataset(
            [[["a", "Echo", "", "US"]], [["b", "Echo", "", "India"]]], "test"
        )
        self.assertFalse(data["pairs"])


class Scoring(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect()
        self.db.execute("""create table records as select id,true as ref,'holdout' as part
           from (values ('A'),('B'),('C')) t(id);
           create table truth as from (values ('A','1'),('A','2'),('A','3'),('B','4')) t(sid,cid);
           create table scores as select *, 'holdout' as part from (values
             ('A','1',0.8,1),('A','2',0.1,1),('B','1',0.6,0)) t(sid,cid,score,label)""")

    def tearDown(self):
        self.db.close()

    def test_all_truth_and_singletons(self):
        r = evaluate(self.db, "holdout", [0.5])[0]
        self.assertAlmostEqual(r["macro_f05"], (1.25 / 1.75 + 0 + 1) / 3)
        self.assertEqual(r["blocking_recall"], 0.5)
        self.assertEqual(r["recall"], 0.25)
        self.assertEqual(r["missed"], 3)

    def test_false_merge_on_singleton(self):
        self.db.execute("insert into scores values ('C','9',.95,0,'holdout')")
        r = evaluate(self.db, "holdout", [0.5])[0]
        self.assertAlmostEqual(r["macro_f05"], 1.25 / 1.75 / 3)

    def test_conflict_toggle(self):
        self.assertEqual(
            evaluate(self.db, "holdout", [0.5], False)[0]["false_positives"], 1
        )
        self.assertEqual(
            evaluate(self.db, "holdout", [0.5], True)[0]["false_positives"], 0
        )
