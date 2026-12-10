from sqlalchemy import (
    Column, Integer, String,
    Text, Float, ForeignKey,
    JSON, DateTime
)
from sqlalchemy.sql import func

from database import Base


class Project(Base):

    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)

    project_name = Column(String(200), nullable=False)

    project_type = Column(String(100))

    industry = Column(String(150))

    business_model = Column(String(100))

    target_market = Column(Text)

    budget = Column(Float)

    description = Column(Text)

    objectives = Column(Text)

    competitors = Column(Text)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )


class MarketAnalysis(Base):

    __tablename__ = "market_analysis"

    id = Column(Integer, primary_key=True, index=True)

    project_id = Column(
        Integer,
        ForeignKey("projects.id")
    )

    market_overview = Column(Text)

    target_customers = Column(Text)

    market_opportunities = Column(JSON)

    market_challenges = Column(JSON)

    competitors = Column(JSON)

    industry_trends = Column(JSON)

    sources = Column(JSON)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )



class Startup(Base):
    __tablename__ = "startups"

    id = Column(Integer, primary_key=True, index=True)

    startup_name = Column(String(200), nullable=False)

    industry = Column(String(100))

    business_model = Column(String(100))

    target_market = Column(Text)

    budget = Column(Float)

    description = Column(Text)

    objectives = Column(Text)

    competitors = Column(Text)

    resources = Column(Text)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )


class SwotAnalysis(Base):
    __tablename__ = "swot_analysis"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"))
    strengths = Column(JSON)
    weaknesses = Column(JSON)
    opportunities = Column(JSON)
    threats = Column(JSON)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    recommendation_text = Column(Text, nullable=False)
    expected_benefit = Column(Text)
    priority = Column(String(20), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class RiskMitigation(Base):
    __tablename__ = "risk_mitigations"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    risk_assessment_id = Column(Integer, ForeignKey("risk_assessments.id"), nullable=False, index=True)
    risk_category = Column(String(30), nullable=False)
    risk_score = Column(Integer, nullable=False)
    priority_level = Column(String(20), nullable=False)
    risk_description = Column(Text, nullable=False)
    mitigation_strategy = Column(Text, nullable=False)
    expected_impact = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ProjectAgentAnalysis(Base):
    __tablename__ = "project_agent_analyses"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    analysis = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class FinancialPlan(Base):
    __tablename__ = "financial_plans"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    financial_plan = Column(JSON, nullable=False)
    budget_allocation = Column(JSON, nullable=False)
    cost_reduction_suggestions = Column(JSON, nullable=False)
    funding_suggestions = Column(JSON, nullable=False)
    revenue_generation_ideas = Column(JSON, nullable=False)
    project_expansion_opportunities = Column(JSON, nullable=False)
    growth_recommendations = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    risk_category = Column(String(30), nullable=False)
    risk_score = Column(Integer, nullable=False)
    risk_description = Column(Text, nullable=False)
    priority_level = Column(String(20), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class SuccessPrediction(Base):
    __tablename__ = "success_predictions"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"))
    overall_risk_score = Column(Integer)
    risk_level = Column(String(20))
    success_probability = Column(Integer)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class FeasibilityAssessment(Base):
    __tablename__ = "feasibility_assessments"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"))
    success_prediction_id = Column(Integer, ForeignKey("success_predictions.id"))
    feasibility_score = Column(Float)
    feasibility_level = Column(String(20))
    explanation = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class EarlyWarningAssessment(Base):
    __tablename__ = "early_warning_assessments"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"))
    risk_score = Column(Float)
    risk_level = Column(String(20))
    features = Column(JSON)
    top_factors = Column(JSON)
    explanation = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ProjectRoadmap(Base):
    __tablename__ = "project_roadmaps"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    roadmap = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class WhatIfAnalysis(Base):
    __tablename__ = "what_if_analyses"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    scenario_name = Column(String(100), nullable=False)
    inputs = Column(JSON, nullable=False)
    results = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ComprehensiveReport(Base):
    __tablename__ = "comprehensive_reports"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    report_data = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
