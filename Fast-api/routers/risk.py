"""Generate and retrieve persisted project risk assessments."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from models import MarketAnalysis, Project, RiskAssessment, SuccessPrediction
from risk_service import (
    RISK_CATEGORIES,
    RiskAnalysisError,
    generate_risk_assessment,
    summarize_risk_assessment,
)

router = APIRouter(tags=["Risk assessment"])


def _get_project(db: Session, project_id: int) -> Project:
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


@router.post("/projects/{project_id}/risk-assessment", status_code=201)
def create_risk_assessment(project_id: int, db: Session = Depends(get_db)):
    project = _get_project(db, project_id)
    market = _get_latest_market_analysis(db, project_id)

    try:
        assessment = generate_risk_assessment(project, market)
    except RiskAnalysisError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    category_rows = [
        RiskAssessment(
            project_id=project_id,
            risk_category=item["category"],
            risk_score=item["score"],
            risk_description=item["description"],
            priority_level=item["priority_level"],
        )
        for item in assessment["risk_categories"]
    ]
    prediction = SuccessPrediction(
        project_id=project_id,
        overall_risk_score=assessment["overall_risk_score"],
        risk_level=assessment["risk_level"],
        success_probability=assessment["success_probability"],
    )

    try:
        db.add_all(category_rows)
        db.add(prediction)
        db.commit()
        db.refresh(prediction)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save the risk assessment.",
        ) from exc

    return {
        "project_id": project_id,
        "overall_risk_score": assessment["overall_risk_score"],
        "risk_level": assessment["risk_level"],
        "success_probability": assessment["success_probability"],
        "success_label": assessment["success_label"],
        "key_risk_factors": assessment["key_risk_factors"],
        "risk_categories": assessment["risk_categories"],
        "disclaimer": assessment["disclaimer"],
    }


@router.get("/projects/{project_id}/risk-assessment")
def get_risk_assessment(project_id: int, db: Session = Depends(get_db)):
    _get_project(db, project_id)

    prediction = (
        db.query(SuccessPrediction)
        .filter(SuccessPrediction.project_id == project_id)
        .order_by(SuccessPrediction.created_at.desc(), SuccessPrediction.id.desc())
        .first()
    )
    if prediction is None:
        raise HTTPException(status_code=404, detail="No risk assessment found")

    latest_rows = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.project_id == project_id)
        .order_by(RiskAssessment.id.desc())
        .limit(len(RISK_CATEGORIES))
        .all()
    )
    row_by_category = {row.risk_category: row for row in latest_rows}
    if set(row_by_category) != set(RISK_CATEGORIES):
        raise HTTPException(
            status_code=500,
            detail="The saved risk assessment does not contain all five categories.",
        )

    categories = [
        {
            "category": category,
            "score": row_by_category[category].risk_score,
            "description": row_by_category[category].risk_description,
        }
        for category in RISK_CATEGORIES
    ]
    summary = summarize_risk_assessment(categories)

    return {
        "project_id": project_id,
        "overall_risk_score": prediction.overall_risk_score,
        "risk_level": prediction.risk_level,
        "success_probability": prediction.success_probability,
        "success_label": (
            "Low" if prediction.success_probability < 40
            else "Medium" if prediction.success_probability < 70
            else "High"
        ),
        "key_risk_factors": summary["key_risk_factors"],
        "risk_categories": summary["risk_categories"],
        "disclaimer": summary["disclaimer"],
    }
