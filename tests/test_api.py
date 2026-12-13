"""Integration tests for ChurnPulse AI backend & ML pipeline."""

import io
import unittest

from backend.app import app


class ChurnPulseApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = app.test_client()

    def test_frontend_index_served(self) -> None:
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"ChurnPulse", resp.data)

    def test_health_and_overview(self) -> None:
        health = self.client.get("/api/health").get_json()
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["total_records"], 7043)

        overview = self.client.get("/api/overview?threshold=70").get_json()
        self.assertEqual(overview["kpis"]["total_customers"], 7043)
        self.assertEqual(overview["cleaning_stats"]["coerced_total_charges_missing"], 11)
        self.assertEqual(len(overview["encoding_catalog"]), 16)
        self.assertIn("confusion_matrix", overview["model_metrics"])

    def test_customers_and_detail(self) -> None:
        listing = self.client.get("/api/customers?risk_tier=high&page=1&page_size=5").get_json()
        self.assertGreater(len(listing["items"]), 0)
        cid = listing["items"][0]["customerID"]

        detail = self.client.get(f"/api/customers/{cid}?threshold=70").get_json()
        self.assertEqual(detail["customer"]["customerID"], cid)
        self.assertGreater(len(detail["feature_impacts"]), 0)
        self.assertIn("actions", detail["action_plan"])

    def test_predict_and_simulate(self) -> None:
        baseline = {
            "customerID": "TEST-001",
            "Contract": "Month-to-month",
            "InternetService": "Fiber optic",
            "TechSupport": "No",
            "OnlineSecurity": "No",
            "PaymentMethod": "Electronic check",
            "tenure": 3,
            "MonthlyCharges": 95.0,
        }
        pred = self.client.post("/api/predict", json={**baseline, "threshold": 70}).get_json()
        self.assertIn("churn_percent", pred)

        sim = self.client.post(
            "/api/simulate",
            json={
                "baseline": baseline,
                "overrides": {
                    "Contract": "Two year",
                    "TechSupport": "Yes",
                    "OnlineSecurity": "Yes",
                    "tenure": 36,
                    "MonthlyCharges": 75.0,
                },
                "threshold": 70,
            },
        ).get_json()
        self.assertTrue(sim["risk_reduced"])
        self.assertLess(sim["simulated"]["churn_percent"], sim["baseline"]["churn_percent"])

    def test_batch_scoring_and_export(self) -> None:
        sample_resp = self.client.get("/api/batch-sample")
        self.assertEqual(sample_resp.status_code, 200)
        csv_text = sample_resp.data.decode("utf-8")

        batch_resp = self.client.post(
            "/api/batch-score",
            data={"file": (io.BytesIO(csv_text.encode("utf-8")), "sample.csv"), "threshold": "70"},
            content_type="multipart/form-data",
        )
        self.assertEqual(batch_resp.status_code, 200)
        batch_data = batch_resp.get_json()
        self.assertEqual(batch_data["summary"]["total_scored"], 25)

        report_resp = self.client.get("/api/export/retention-report?threshold=70")
        self.assertEqual(report_resp.status_code, 200)
        self.assertIn("RecommendedAction", report_resp.data.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
