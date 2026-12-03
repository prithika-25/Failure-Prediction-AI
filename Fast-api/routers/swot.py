from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Project, MarketAnalysis, SwotAnalysis
from swot_service import generate_swot

router = APIRouter(tags=["SWOT"])


def require_project(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("/projects/{project_id}/swot", status_code=201)
def create_swot(project_id: int, db: Session = Depends(get_db)):

    project = require_project(db, project_id)

    # Use the latest market analysis if one exists (SWOT also works without it)
    market = (
        db.query(MarketAnalysis)
        .filter(MarketAnalysis.project_id == project_id)
        .order_by(MarketAnalysis.id.desc())
        .first()
    )

    try:
        swot = generate_swot(project, market)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"SWOT generation failed: {str(e)}")

    record = SwotAnalysis(
        project_id=project_id,
        strengths=swot["strengths"],
        weaknesses=swot["weaknesses"],
        opportunities=swot["opportunities"],
        threats=swot["threats"],
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "id": record.id,
        "project_id": record.project_id,
        "strengths": record.strengths,
        "weaknesses": record.weaknesses,
        "opportunities": record.opportunities,
        "threats": record.threats,
        "created_at": record.created_at,
    }


@router.get("/projects/{project_id}/swot")
def get_latest_swot(project_id: int, db: Session = Depends(get_db)):

    require_project(db, project_id)

    result = (
        db.query(SwotAnalysis)
        .filter(SwotAnalysis.project_id == project_id)
        .order_by(SwotAnalysis.created_at.desc(), SwotAnalysis.id.desc())
        .first()
    )

    if not result:
        raise HTTPException(status_code=404, detail="No SWOT analysis found")

    return {
        "id": result.id,
        "project_id": result.project_id,
        "strengths": result.strengths,
        "weaknesses": result.weaknesses,
        "opportunities": result.opportunities,
        "threats": result.threats,
        "created_at": result.created_at,
    }