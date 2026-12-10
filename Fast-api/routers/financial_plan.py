"""Generate and retrieve persisted financial planning and expansion recommendations."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from models import FinancialPlan, MarketAnalysis, Project
from schemas import FinancialPlanResponse
from services.financial_plan_service import FinancialPlanError, generate_financial_plan

router = APIRouter(tags=["Financial Plan"])


def _get_project(db: Session, project_id: int) -> Project:
    if project_id <= 0:
        raise HTTPException(status_code=404, detail="Project not found")
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _get_latest_market_analysis(db: Session, project_id: int):
    return (
        db.query(MarketAnalysis)
        .filter(MarketAnalysis.project_id == project_id)
        .order_by(MarketAnalysis.id.desc())
        .first()
    )


def _format_response(project_id: int, plan_data: dict) -> dict:
    return {
        "project_id": project_id,
        "financial_plan": plan_data["financial_plan"],
        "budget_allocation": plan_data["budget_allocation"],
        "cost_reduction_suggestions": plan_data["cost_reduction_suggestions"],
        "funding_suggestions": plan_data["funding_suggestions"],
        "revenue_generation_ideas": plan_data["revenue_generation_ideas"],
        "project_expansion_opportunities": plan_data["project_expansion_opportunities"],
        "growth_recommendations": plan_data["growth_recommendations"],
    }


@router.post(
    "/projects/{project_id}/financial-plan",
    status_code=201,
    response_model=FinancialPlanResponse,
)
def create_financial_plan(project_id: int, db: Session = Depends(get_db)):
    project = _get_project(db, project_id)
    market = _get_latest_market_analysis(db, project_id)

    try:
        plan = generate_financial_plan(project, market)
    except FinancialPlanError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Financial plan generation failed due to an unexpected service error.",
        ) from exc

    record = FinancialPlan(
        project_id=project_id,
        financial_plan=plan["financial_plan"],
        budget_allocation=plan["budget_allocation"],
        cost_reduction_suggestions=plan["cost_reduction_suggestions"],
        funding_suggestions=plan["funding_suggestions"],
        revenue_generation_ideas=plan["revenue_generation_ideas"],
        project_expansion_opportunities=plan["project_expansion_opportunities"],
        growth_recommendations=plan["growth_recommendations"],
    )

    try:
        db.add(record)
        db.commit()
        db.refresh(record)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save the financial plan.",
        ) from exc

    return _format_response(project_id, plan)


@router.get(
    "/projects/{project_id}/financial-plan",
    response_model=FinancialPlanResponse,
)
def get_latest_financial_plan(project_id: int, db: Session = Depends(get_db)):
    _get_project(db, project_id)

    record = (
        db.query(FinancialPlan)
        .filter(FinancialPlan.project_id == project_id)
        .order_by(FinancialPlan.created_at.desc(), FinancialPlan.id.desc())
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="No financial plan found")

    return {
        "project_id": project_id,
        "financial_plan": record.financial_plan,
        "budget_allocation": record.budget_allocation,
        "cost_reduction_suggestions": record.cost_reduction_suggestions,
        "funding_suggestions": record.funding_suggestions,
        "revenue_generation_ideas": record.revenue_generation_ideas,
        "project_expansion_opportunities": record.project_expansion_opportunities,
        "growth_recommendations": record.growth_recommendations,
    }
