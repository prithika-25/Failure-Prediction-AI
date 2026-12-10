from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Project, RiskAssessment, EarlyWarningAssessment

from early_warning_service import generate_early_warning


router = APIRouter(
    tags=["Early Warning"]
)

RISK_CATEGORY_COUNT = 5   # one risk assessment run saves one row per category


def require_project(db: Session, project_id: int):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def get_latest_risks(db: Session, project_id: int):
    """The rows of the most recent risk assessment run."""
    return (
        db.query(RiskAssessment)
        .filter(RiskAssessment.project_id == project_id)
        .order_by(RiskAssessment.id.desc())
        .limit(RISK_CATEGORY_COUNT)
        .all()
    )


@router.post("/projects/{project_id}/early-warning", status_code=201)
def create_early_warning(project_id: int, db: Session = Depends(get_db)):

    require_project(db, project_id)
    risks = get_latest_risks(db, project_id)

    if not risks:
        raise HTTPException(status_code=400, detail="Run the risk assessment first")

    try:
        result = generate_early_warning(risks)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Early warning failed: {str(e)}")

    record = EarlyWarningAssessment(project_id=project_id, **result)

    db.add(record)
    db.commit()
    db.refresh(record)

    return record


@router.get("/projects/{project_id}/early-warning")
def get_early_warning(project_id: int, db: Session = Depends(get_db)):

    require_project(db, project_id)

    result = (
        db.query(EarlyWarningAssessment)
        .filter(EarlyWarningAssessment.project_id == project_id)
        .order_by(EarlyWarningAssessment.id.desc())
        .first()
    )

    if not result:
        raise HTTPException(status_code=404, detail="No early warning assessment found")

    return result