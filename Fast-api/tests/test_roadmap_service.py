import unittest
from types import SimpleNamespace
from unittest.mock import patch

from roadmap_service import generate_improvement_roadmap


def _phase(title, number):
    return {
        "phase_number": number,
        "title": title,
        "objectives": ["Validate the plan"],
        "actions": ["Interview target customers"],
        "expected_outcomes": ["Documented customer feedback"],
        "priority": "high",
        "timeline": "Weeks 1-4",
    }


class RoadmapServiceTests(unittest.TestCase):
    def setUp(self):
        self.project = SimpleNamespace(
            project_name="FreshCart",
            project_type="Startup",
            industry="FoodTech",
            business_model="Subscription",
            budget=35000,
            target_market="Families in Hyderabad",
            description="Online ordering for local grocery stores",
            objectives="Partner with 10 stores",
        )
        self.risk_rows = [SimpleNamespace(
            risk_category="Market",
            risk_score=70,
            priority_level="High",
            risk_description="Demand needs validation",
        )]
        self.prediction = SimpleNamespace(
            overall_risk_score=60,
            risk_level="Medium",
            success_probability=40,
        )
        self.swot = SimpleNamespace(
            strengths=["Local store relationships"],
            weaknesses=["Limited budget"],
            opportunities=["Online ordering"],
            threats=["Large delivery platforms"],
        )
        self.feasibility = SimpleNamespace(
            feasibility_score=40,
            feasibility_level="Moderate",
            explanation="Pilot first",
        )
        self.mitigation_rows = [SimpleNamespace(
            risk_category="Market",
            priority_level="High",
            risk_description="Demand needs validation",
            mitigation_strategy="Run a small pilot",
            expected_impact="Reduce demand uncertainty",
        )]

    def test_generate_improvement_roadmap_validates_and_orders_phases(self):
        payload = {
            "roadmap_summary": "Validate demand, run a pilot, then expand.",
            "phases": [_phase("Validate demand", 1), _phase("Run a pilot", 2), _phase("Expand", 3)],
        }
        with patch("roadmap_service.generate_json", return_value=payload) as generate_json:
            result = generate_improvement_roadmap(
                self.project,
                self.risk_rows,
                self.prediction,
                self.swot,
                self.feasibility,
                self.mitigation_rows,
            )

        self.assertEqual(result["total_phases"], 3)
        self.assertEqual(result["phases"][0]["phase_number"], 1)
        self.assertEqual(result["phases"][0]["priority"], "High")
        self.assertEqual(result["phases"][2]["title"], "Expand")
        self.assertIn("FreshCart", generate_json.call_args.args[0])
        self.assertIn("Run a small pilot", generate_json.call_args.args[0])

    def test_generate_improvement_roadmap_rejects_invalid_phase_count(self):
        payload = {"roadmap_summary": "A plan", "phases": [_phase("Only one", 1)]}
        with patch("roadmap_service.generate_json", return_value=payload):
            with self.assertRaisesRegex(ValueError, "3 to 5 phases"):
                generate_improvement_roadmap(
                    self.project,
                    self.risk_rows,
                    self.prediction,
                    self.swot,
                    self.feasibility,
                    self.mitigation_rows,
                )


if __name__ == "__main__":
    unittest.main()
