import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from agent_service import (
    AgentAnalysisError,
    CalculationError,
    calculate_expression,
    run_project_agents,
)


class AgentServiceTests(unittest.TestCase):
    def test_calculate_expression_returns_expected_values(self):
        self.assertEqual(calculate_expression("10000 * 12"), 120000)
        self.assertEqual(calculate_expression("50000 / 1000"), 50)

    def test_calculate_expression_rejects_python_code(self):
        with self.assertRaises(CalculationError):
            calculate_expression("__import__('os').system('echo unsafe')")

    def test_run_project_agents_sequences_static_analysis(self):
        project = SimpleNamespace(
            project_name="FreshCart",
            project_type="Startup",
            industry="FoodTech",
            business_model="Subscription",
            target_market="Families in Hyderabad",
            budget=35000,
            description="Online ordering for local grocery stores.",
            objectives="Partner with 10 stores and reach 500 monthly orders.",
            competitors="BigBasket, Blinkit, Zepto",
        )
        prompts = []

        def fake_invoke_chat(model, system_prompt, prompt):
            prompts.append(prompt)
            return ["research findings", "math explanation", "static review"][len(prompts) - 1]

        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "", "GEMINI_API_KEY": "test-key"}), patch(
            "agent_service._get_model", return_value=object()
        ), patch("agent_service.web_research", return_value="Title: Local source\nURL: https://example.org"), patch(
            "agent_service._invoke_chat", side_effect=fake_invoke_chat
        ):
            result = run_project_agents(
                project=project,
                market=None,
                risk_assessment=None,
                calculations=["10000 * 12", "50000 / 1000"],
                code_sample="def missed_visit_rate(booked, missed): return missed / booked",
            )

        self.assertEqual(result["research"], "research findings")
        self.assertEqual(result["math"]["calculations"], [
            {"expression": "10000 * 12", "result": 120000},
            {"expression": "50000 / 1000", "result": 50},
        ])
        self.assertEqual(result["math"]["analysis"], "math explanation")
        self.assertEqual(result["code_analysis"], "static review")
        self.assertIn("10000 * 12", prompts[1])
        self.assertIn("missed_visit_rate", prompts[2])
        self.assertEqual(result["coordination_context"]["orchestrator"], "LangGraph")

    def test_run_project_agents_rejects_invalid_calculation_before_model_call(self):
        project = SimpleNamespace(
            project_name="FreshCart",
            project_type="Startup",
            industry="FoodTech",
            business_model="Subscription",
            target_market="Hyderabad",
            budget=35000,
            description="Local grocery ordering.",
            objectives="Reach 500 monthly orders.",
            competitors="Other delivery services",
        )
        with patch("agent_service._get_model") as get_model:
            with self.assertRaises(CalculationError):
                run_project_agents(project, None, None, ["open('secret.txt')"], "print('review only')")
        get_model.assert_not_called()


if __name__ == "__main__":
    unittest.main()
