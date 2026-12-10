from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from mitigation_service import generate_mitigations
from models import Project, RiskAssessment, RiskMitigation, SuccessPrediction
from risk_service import RISK_CATEGORIES

router = APIRouter(tags=["Risk Mitigation"])


def _get_project(db: Session, project_id: int) -> Project:
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _latest_high_risks(db: Session, project_id: int):
    prediction = (
        db.query(SuccessPrediction)
        .filter(SuccessPrediction.project_id == project_id)
        .order_by(SuccessPrediction.created_at.desc(), SuccessPrediction.id.desc())
        .first()
    )
    if prediction is None:
        raise HTTPException(status_code=409, detail="Generate a risk assessment before mitigation.")

    rows = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.project_id == project_id)
        .order_by(RiskAssessment.id.desc())
        .limit(len(RISK_CATEGORIES))
        .all()
    )
    latest = {row.risk_category: row for row in rows}
    if set(latest) != set(RISK_CATEGORIES):
        raise HTTPException(status_code=409, detail="The latest risk assessment is incomplete.")
    high = [row for row in latest.values() if row.priority_level.lower() == "high"]
    if not high:
        raise HTTPException(status_code=409, detail="No high-priority risks were found to mitigate.")
    return sorted(high, key=lambda row: row.risk_score, reverse=True)


@router.post("/projects/{project_id}/mitigation", status_code=201)
def create_mitigations(project_id: int, db: Session = Depends(get_db)):
    project = _get_project(db, project_id)
    risks = _latest_high_risks(db, project_id)
    try:
        suggestions = generate_mitigations(project, risks)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Mitigation generation failed: {exc}") from exc

    records = [
        RiskMitigation(
            project_id=project_id,
            risk_assessment_id=item["risk"].id,
            risk_category=item["risk"].risk_category,
            risk_score=item["risk"].risk_score,
            priority_level=item["risk"].priority_level,
            risk_description=item["risk"].risk_description,
            mitigation_strategy=item["mitigation_strategy"],
            expected_impact=item["expected_impact"],
        )
        for item in suggestions
    ]
    try:
        db.add_all(records)
        db.commit()
        for record in records:
            db.refresh(record)
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not save mitigation strategies.") from exc
    return records


@router.get("/projects/{project_id}/mitigation")
def get_mitigations(project_id: int, db: Session = Depends(get_db)):
    _get_project(db, project_id)
    return (
        db.query(RiskMitigation)
        .filter(RiskMitigation.project_id == project_id)
        .order_by(RiskMitigation.created_at.desc(), RiskMitigation.id.desc())
        .all()
    )
