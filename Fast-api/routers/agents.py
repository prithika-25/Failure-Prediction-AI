"""Coordinate LangChain research, math, and code analysis agents."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from agent_service import (
    AgentAnalysisError,
    CalculationError,
    chat_code,
    chat_math,
    chat_research,
    run_project_agents,
)
from database import get_db
from models import MarketAnalysis, Project, ProjectAgentAnalysis, RiskAssessment, SuccessPrediction
from risk_service import RISK_CATEGORIES, summarize_risk_assessment
from schemas import AgentAnalysisRequest, AgentChatRequest

router = APIRouter(tags=["Project agents"])


def _market_context(market):
    if market is None:
        return None
    return {
        "market_overview": market.market_overview,
        "target_customers": market.target_customers,
        "market_opportunities": market.market_opportunities,
        "market_challenges": market.market_challenges,
        "competitors": market.competitors,
        "industry_trends": market.industry_trends,
    }


def _latest_risk_context(db: Session, project_id: int):
    prediction = (
        db.query(SuccessPrediction)
        .filter(SuccessPrediction.project_id == project_id)
        .order_by(SuccessPrediction.created_at.desc(), SuccessPrediction.id.desc())
        .first()
    )
    if prediction is None:
        return None

    rows = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.project_id == project_id)
        .order_by(RiskAssessment.id.desc())
        .limit(len(RISK_CATEGORIES))
        .all()
    )
    by_category = {row.risk_category: row for row in rows}
    if set(by_category) != set(RISK_CATEGORIES):
        return None

    summary = summarize_risk_assessment([
        {
            "category": category,
            "score": by_category[category].risk_score,
            "description": by_category[category].risk_description,
        }
        for category in RISK_CATEGORIES
    ])
    return {
        "overall_risk_score": prediction.overall_risk_score,
        "risk_level": prediction.risk_level,
        "success_probability": prediction.success_probability,
        "risk_categories": summary["risk_categories"],
    }


@router.post("/projects/{project_id}/agent-analysis")
def analyze_project_with_agents(
    project_id: int,
    request: AgentAnalysisRequest,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    market = (
        db.query(MarketAnalysis)
        .filter(MarketAnalysis.project_id == project_id)
        .order_by(MarketAnalysis.id.desc())
        .first()
    )

    try:
        result = run_project_agents(
            project=project,
            market=_market_context(market),
            risk_assessment=_latest_risk_context(db, project_id),
            calculations=request.calculations,
            code_sample=request.code_sample,
        )
    except CalculationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except AgentAnalysisError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    record = ProjectAgentAnalysis(project_id=project_id, analysis=result)
    try:
        db.add(record)
        db.commit()
        db.refresh(record)
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not save agent analysis.") from exc
    return {"analysis_id": record.id, "project_id": project_id, **result}


@router.get("/projects/{project_id}/agent-analysis")
def get_latest_agent_analysis(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project.id).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    record = (
        db.query(ProjectAgentAnalysis)
        .filter(ProjectAgentAnalysis.project_id == project_id)
        .order_by(ProjectAgentAnalysis.created_at.desc(), ProjectAgentAnalysis.id.desc())
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="No agent analysis found")
    return {"analysis_id": record.id, "project_id": project_id, **record.analysis}

# --------------------------------------------------------------------------- #
# Single-agent chats (one conversation per agent, kept in the frontend session)
# --------------------------------------------------------------------------- #
def _run_chat(agent_function, project_id: int, request: AgentChatRequest, db: Session):
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    market = (
        db.query(MarketAnalysis)
        .filter(MarketAnalysis.project_id == project_id)
        .order_by(MarketAnalysis.id.desc())
        .first()
    )

    try:
        reply = agent_function(
            project,
            _market_context(market),
            _latest_risk_context(db, project_id),
            request.message,
            [turn.model_dump() for turn in request.history],
        )
    except CalculationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except AgentAnalysisError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {"project_id": project_id, "reply": reply}


@router.post("/projects/{project_id}/agents/research")
def chat_with_research_agent(project_id: int, request: AgentChatRequest, db: Session = Depends(get_db)):
    return _run_chat(chat_research, project_id, request, db)


@router.post("/projects/{project_id}/agents/math")
def chat_with_math_agent(project_id: int, request: AgentChatRequest, db: Session = Depends(get_db)):
    return _run_chat(chat_math, project_id, request, db)


@router.post("/projects/{project_id}/agents/code")
def chat_with_code_agent(project_id: int, request: AgentChatRequest, db: Session = Depends(get_db)):
    return _run_chat(chat_code, project_id, request, db)