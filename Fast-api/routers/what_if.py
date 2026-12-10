"""Generate and retrieve deterministic project What-if analyses."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from models import Project, RiskAssessment, SuccessPrediction, WhatIfAnalysis
from risk_service import RISK_CATEGORIES, summarize_risk_assessment
from schemas import WhatIfAnalysisRequest
from what_if_service import WhatIfAnalysisError, calculate_what_if

router = APIRouter(tags=["What-if analysis"])


def _get_project(db: Session, project_id: int) -> Project:
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _latest_baseline(db: Session, project_id: int):
    prediction = (
        db.query(SuccessPrediction)
        .filter(SuccessPrediction.project_id == project_id)
        .order_by(SuccessPrediction.created_at.desc(), SuccessPrediction.id.desc())
        .first()
    )
    rows = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.project_id == project_id)
        .order_by(RiskAssessment.id.desc())
        .limit(len(RISK_CATEGORIES))
        .all()
    )
    by_category = {row.risk_category: row for row in rows}
    if prediction is None or set(by_category) != set(RISK_CATEGORIES):
        raise HTTPException(
            status_code=409,
            detail="Generate a complete risk assessment before running What-if analysis.",
        )

    categories = [
        {
            "category": category,
            "score": by_category[category].risk_score,
            "description": by_category[category].risk_description,
        }
        for category in RISK_CATEGORIES
    ]
    return prediction, categories


def _analysis_response(record: WhatIfAnalysis):
    return {
        "analysis_id": record.id,
        "project_id": record.project_id,
        "scenario_name": record.scenario_name,
        "inputs": record.inputs,
        **record.results,
        "created_at": record.created_at,
    }


@router.post("/projects/{project_id}/what-if", status_code=201)
def create_what_if_analysis(
    project_id: int,
    request: WhatIfAnalysisRequest,
    db: Session = Depends(get_db),
):
    project = _get_project(db, project_id)
    _, baseline_categories = _latest_baseline(db, project_id)
    inputs = request.model_dump()
    baseline_budget = max(0.0, float(project.budget or 0))

    try:
        results = calculate_what_if(
            baseline_categories,
            inputs,
            baseline_budget=baseline_budget,
        )
    except WhatIfAnalysisError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    persisted_inputs = {
        **inputs,
        "baseline_budget": baseline_budget,
    }
    record = WhatIfAnalysis(
        project_id=project_id,
        scenario_name=request.scenario_name,
        inputs=persisted_inputs,
        results=results,
    )
    try:
        db.add(record)
        db.commit()
        db.refresh(record)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save the What-if analysis.",
        ) from exc
    return _analysis_response(record)


@router.get("/projects/{project_id}/what-if")
def get_latest_what_if_analysis(
    project_id: int,
    db: Session = Depends(get_db),
):
    _get_project(db, project_id)
    record = (
        db.query(WhatIfAnalysis)
        .filter(WhatIfAnalysis.project_id == project_id)
        .order_by(WhatIfAnalysis.created_at.desc(), WhatIfAnalysis.id.desc())
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="No What-if analysis found")
    return _analysis_response(record)
