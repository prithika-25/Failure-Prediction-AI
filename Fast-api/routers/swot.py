from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Project, MarketAnalysis, SwotAnalysis
from swot_service import generate_swot

router = APIRouter(tags=["SWOT"])


@router.post("/projects/{project_id}/swot")
def create_swot(project_id: int, db: Session = Depends(get_db)):

    project = db.query(Project).filter(Project.id == project_id).first()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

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
        "message": "SWOT analysis completed",
        "project_id": project_id,
        "swot": swot,
    }


@router.get("/projects/{project_id}/swot")
def get_swot(project_id: int, db: Session = Depends(get_db)):

    return db.query(SwotAnalysis).filter(SwotAnalysis.project_id == project_id).all()
    