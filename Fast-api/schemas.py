from datetime import date
from pydantic import BaseModel, Field
from typing import Annotated, List, Literal, Optional



class ProjectCreate(BaseModel):

    project_name: str

    project_type: str

    industry: str

    business_model: Optional[str] = None

    target_market: Optional[str] = None

    budget: Optional[float] = Field(default=0.0, ge=0.0)

    description: str

    objectives: str

    competitors: Optional[str] = None


class StartupCreate(BaseModel):
    startup_name: str
    industry: Optional[str] = None
    business_model: Optional[str] = None
    target_market: Optional[str] = None
    budget: Optional[float] = Field(default=0.0, ge=0.0)
    description: Optional[str] = None
    objectives: Optional[str] = None
    competitors: Optional[str] = None
    resources: Optional[str] = None


class AgentAnalysisRequest(BaseModel):
    code_sample: str = Field(min_length=1, max_length=20000)
    calculations: list[Annotated[str, Field(min_length=1, max_length=160)]] = Field(
        min_length=1,
        max_length=10,
    )


class RoadmapPhaseProgressUpdate(BaseModel):
    status: Literal["Not started", "In progress", "Complete"]
    owner: str = Field(default="", max_length=120)
    due_date: Optional[date] = None


class WhatIfAnalysisRequest(BaseModel):
    scenario_name: str = Field(default="What-if scenario", min_length=1, max_length=100)
    scenario_budget: float = Field(ge=0, le=1_000_000_000_000)
    baseline_team_experience: int = Field(default=50, ge=0, le=100)
    scenario_team_experience: int = Field(default=50, ge=0, le=100)
    baseline_market_validation: int = Field(default=50, ge=0, le=100)
    scenario_market_validation: int = Field(default=50, ge=0, le=100)
    baseline_competition_pressure: int = Field(default=50, ge=0, le=100)
    scenario_competition_pressure: int = Field(default=50, ge=0, le=100)


class BudgetAllocationItem(BaseModel):
    category: str
    percentage: float = Field(..., ge=0.0, le=100.0)
    estimated_amount: Optional[float] = Field(default=None, ge=0.0)
    rationale: str


class FinancialPlanOverview(BaseModel):
    overview: str
    suggestions: List[str]
    business_strategy_plan: List[str] = Field(default_factory=list)


class GrowthRecommendations(BaseModel):
    user_acquisition: List[str]
    target_market_expansion: List[str]
    feature_improvements: List[str]
    growth_potential_ideas: List[str]


class FinancialPlanResponse(BaseModel):
    project_id: int
    financial_plan: FinancialPlanOverview
    budget_allocation: List[BudgetAllocationItem]
    cost_reduction_suggestions: List[str]
    funding_suggestions: List[str]
    revenue_generation_ideas: List[str]
    project_expansion_opportunities: List[str]
    growth_recommendations: GrowthRecommendations

class AgentChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=20000)


class AgentChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=20000)
    history: list[AgentChatTurn] = Field(default_factory=list, max_length=10)