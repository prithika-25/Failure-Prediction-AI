import time
import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base
from models import EarlyWarningAssessment, Project, RiskAssessment, SuccessPrediction
from routers.report import (
    create_comprehensive_report,
    get_latest_comprehensive_report,
)
from routers.what_if import create_what_if_analysis, get_latest_what_if_analysis
from risk_service import RISK_CATEGORIES
from schemas import WhatIfAnalysisRequest
from what_if_service import WhatIfAnalysisError, calculate_what_if


def _categories(scores=None):
    values = scores or [60, 50, 40, 50, 50]
    return [
        {
            "category": category,
            "score": score,
            "description": f"{category} risk summary.",
        }
        for category, score in zip(RISK_CATEGORIES, values)
    ]


class WhatIfAndReportTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        self.project = Project(
            project_name="Sample project",
            project_type="Startup",
            industry="Technology",
            budget=50000,
            description="A sample project.",
            objectives="Validate demand.",
        )
        self.db.add(self.project)
        self.db.flush()
        for item in _categories():
            self.db.add(RiskAssessment(
                project_id=self.project.id,
                risk_category=item["category"],
                risk_score=item["score"],
                risk_description=item["description"],
                priority_level="Medium",
            ))
        self.db.add(SuccessPrediction(
            project_id=self.project.id,
            overall_risk_score=50,
            risk_level="Medium",
            success_probability=50,
        ))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_what_if_calculates_and_persists_scenario_comparison(self):
        request = WhatIfAnalysisRequest(
            scenario_name="Hire experienced team",
            scenario_budget=75000,
            baseline_team_experience=50,
            scenario_team_experience=75,
            baseline_market_validation=50,
            scenario_market_validation=80,
            baseline_competition_pressure=50,
            scenario_competition_pressure=40,
        )

        result = create_what_if_analysis(self.project.id, request, self.db)

        self.assertEqual(result["baseline_overall_risk_score"], 50)
        self.assertEqual(result["scenario_overall_risk_score"], 45)
        self.assertEqual(result["overall_score_change"], -5)
        self.assertEqual(result["inputs"]["baseline_budget"], 50000)
        self.assertEqual(len(result["category_comparison"]), 5)
        self.assertEqual(
            get_latest_what_if_analysis(self.project.id, self.db)["analysis_id"],
            result["analysis_id"],
        )

    def test_what_if_caps_adjustments_and_rejects_incomplete_categories(self):
        inputs = {
            "scenario_budget": 1_000_000,
            "baseline_team_experience": 0,
            "scenario_team_experience": 100,
            "baseline_market_validation": 0,
            "scenario_market_validation": 100,
            "baseline_competition_pressure": 0,
            "scenario_competition_pressure": 100,
        }
        result = calculate_what_if(_categories([95] * 5), inputs, 1000)
        self.assertTrue(all(0 <= item["scenario_score"] <= 100 for item in result["category_comparison"]))
        self.assertEqual(result["category_comparison"][0]["change"], -20)

        with self.assertRaises(WhatIfAnalysisError):
            calculate_what_if(_categories()[:-1], inputs, 50000)

    def test_what_if_shows_risk_increases_when_conditions_worsen(self):
        inputs = {
            "scenario_budget": 25000,
            "baseline_team_experience": 50,
            "scenario_team_experience": 0,
            "baseline_market_validation": 50,
            "scenario_market_validation": 0,
            "baseline_competition_pressure": 50,
            "scenario_competition_pressure": 100,
        }
        result = calculate_what_if(_categories([50] * 5), inputs, 50000)

        self.assertEqual(result["scenario_overall_risk_score"], 58)
        self.assertEqual(result["overall_score_change"], 8)
        self.assertEqual(result["impact"], "Risk increased")

    def test_what_if_requires_a_complete_saved_risk_assessment(self):
        self.db.query(RiskAssessment).filter(
            RiskAssessment.project_id == self.project.id
        ).delete()
        self.db.commit()

        with self.assertRaises(HTTPException) as error:
            create_what_if_analysis(
                self.project.id,
                WhatIfAnalysisRequest(scenario_budget=40000),
                self.db,
            )

        self.assertEqual(error.exception.status_code, 409)

    def test_report_contains_milestone_sections_and_is_saved_under_five_seconds(self):
        started = time.perf_counter()
        report = create_comprehensive_report(self.project.id, self.db)
        elapsed = time.perf_counter() - started

        self.assertLess(elapsed, 5)
        self.assertEqual(report["project"]["project_name"], "Sample project")
        self.assertEqual(report["milestone_2"]["risk_assessment"]["overall_risk_score"], 50)
        self.assertIsNone(report["milestone_4"]["what_if_analysis"])
        self.assertIsNone(report["milestone_4"]["early_warning"])
        self.assertEqual(
            report["milestone_4"]["early_warning_status"],
            "No early warning assessment generated yet.",
        )
        self.assertFalse(report["data_availability"]["early_warning"])
        self.assertIn("market_analysis", report["data_availability"])
        self.assertIn("generated_at", report)
        self.assertEqual(
            get_latest_comprehensive_report(self.project.id, self.db)["report_id"],
            report["report_id"],
        )

    def test_report_includes_latest_saved_what_if_result(self):
        request = WhatIfAnalysisRequest(
            scenario_name="Lower budget",
            scenario_budget=25000,
        )
        create_what_if_analysis(self.project.id, request, self.db)

        report = create_comprehensive_report(self.project.id, self.db)

        what_if = report["milestone_4"]["what_if_analysis"]
        self.assertEqual(what_if["scenario_name"], "Lower budget")
        self.assertTrue(report["data_availability"]["what_if_analysis"])

    def test_report_includes_latest_saved_early_warning_result(self):
        self.db.add(EarlyWarningAssessment(
            project_id=self.project.id,
            risk_score=52.5,
            risk_level="High",
            features={"budget_adequacy": 2.6, "regulatory_complexity": 3.0},
            top_factors=[{"factor": "budget_adequacy", "label": "Budget adequacy", "current_rating": 2.6, "possible_reduction": 12.0}],
            explanation="High risk (score 52.5 out of 100).",
        ))
        self.db.commit()

        report = create_comprehensive_report(self.project.id, self.db)

        early_warning = report["milestone_4"]["early_warning"]
        self.assertIsNotNone(early_warning)
        self.assertEqual(early_warning["risk_score"], 52.5)
        self.assertEqual(early_warning["risk_level"], "High")
        self.assertEqual(report["milestone_4"]["early_warning_status"], "Available")
        self.assertTrue(report["data_availability"]["early_warning"])
        self.assertTrue(any("52.5/100" in line for line in report["executive_summary"]))


if __name__ == "__main__":
    unittest.main()
