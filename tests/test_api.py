import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from src import api


class Workspace(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(api, "STORE", Path(temp.name)))
        self.client = self.enterContext(
            TestClient(api.app, headers={"X-Pairwise": "1"})
        )
        self.header = "entity_id,business_name,business_address,country\n"

    def upload(self, a, b):
        return self.client.post(
            "/api/datasets",
            files=[
                ("files", ("reference.csv", self.header + a)),
                ("files", ("others.csv", self.header + b)),
            ],
        )

    def test_validation(self):
        self.assertEqual(self.upload("a,A,,India", "a,B,,India").status_code, 422)
        self.assertEqual(self.upload("a,A,,India", "b,,,India").status_code, 422)
        self.assertEqual(
            self.client.post("/api/datasets", headers={"X-Pairwise": "0"}).status_code,
            403,
        )

    def test_ownership_and_persistence(self):
        uid = self.upload(
            "a,Studio,5 Rd,India\nb,Studio,5 Road,India", "c,Studio,5 Rd,India"
        ).json()["id"]
        path = "/api/datasets/" + uid
        self.assertEqual(len(self.client.get(path).json()["pairs"]), 2)

        def change(v, indices):
            return self.client.patch(
                path, json={"version": v, "indices": indices, "decision": "Matched"}
            )

        self.assertEqual(change(0, [0, 1]).status_code, 409)
        self.assertEqual(change(0, [0]).status_code, 200)
        self.assertEqual(change(0, [1]).status_code, 409)
        self.assertEqual(change(1, [1]).status_code, 200)
        self.assertEqual(
            [p["status"] for p in self.client.get(path).json()["pairs"]],
            ["Needs review", "Matched"],
        )
        self.assertIn("b\tc", self.client.get(path + "/export?kind=matches").text)
        self.assertEqual(len(self.client.get(path + "/export").text.splitlines()), 3)
        self.assertIn("Matched", self.client.get(path + "/export?kind=pairs").text)

    def test_threshold_and_reset(self):
        path = "/api/datasets/sample"
        data = self.client.patch(path, json={"version": 0, "threshold": 100}).json()
        self.assertEqual(data["pairs"][0]["status"], "Needs review")
        data = self.client.patch(
            path, json={"version": 1, "indices": [0], "decision": "Rejected"}
        ).json()
        self.assertEqual(data["pairs"][0]["status"], "Rejected")
        data = self.client.patch(path, json={"version": 2, "indices": [0]}).json()
        self.assertEqual(data["pairs"][0]["status"], "Needs review")

    def test_export_unmatched(self):
        uid = self.upload("a,=SUM(1),,India", "b,B,,US").json()["id"]
        csv = self.client.get("/api/datasets/" + uid + "/export").text
        self.assertIn("'=SUM(1)", csv)
        self.assertIn("b,B", csv)
