from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Project, SuccessPrediction, FeasibilityAssessment
from feasibility_service import calculate_feasibility

router = APIRouter(tags=["Feasibility"])


def require_project(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("/projects/{project_id}/feasibility", status_code=201)
def create_feasibility(project_id: int, db: Session = Depends(get_db)):

    require_project(db, project_id)

    # Feasibility is derived from the latest risk result, so it must exist first
    prediction = (
        db.query(SuccessPrediction)
        .filter(SuccessPrediction.project_id == project_id)
        .order_by(SuccessPrediction.created_at.desc(), SuccessPrediction.id.desc())
        .first()
    )

    if not prediction:
        raise HTTPException(
            status_code=400,
            detail="Run risk assessment before feasibility assessment"
        )

    result = calculate_feasibility(prediction.overall_risk_score, prediction.risk_level)

    item = FeasibilityAssessment(
        project_id=project_id,
        success_prediction_id=prediction.id,
        **result,
    )

    db.add(item)
    db.commit()
    db.refresh(item)

    return item


@router.get("/projects/{project_id}/feasibility")
def get_latest_feasibility(project_id: int, db: Session = Depends(get_db)):

    require_project(db, project_id)

    result = (
        db.query(FeasibilityAssessment)
        .filter(FeasibilityAssessment.project_id == project_id)
        .order_by(FeasibilityAssessment.created_at.desc(), FeasibilityAssessment.id.desc())
        .first()
    )

    if not result:
        raise HTTPException(status_code=404, detail="No feasibility assessment found")

    return result