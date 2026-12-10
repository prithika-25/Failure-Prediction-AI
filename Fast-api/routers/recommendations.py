from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Project, Recommendation, SwotAnalysis
from recommendations_service import generate_recommendations

router = APIRouter(tags=["Recommendations"])


@router.post("/projects/{project_id}/recommendations")
def create_recommendations(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    swot = (
        db.query(SwotAnalysis)
        .filter(SwotAnalysis.project_id == project_id)
        .order_by(SwotAnalysis.id.desc())
        .first()
    )
    if not swot:
        raise HTTPException(status_code=400, detail="Generate the SWOT analysis first")

    try:
        items = generate_recommendations(project, swot)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Recommendation generation failed: {exc}") from exc

    rows = [
        Recommendation(
            project_id=project_id,
            recommendation_text=item["recommendation_text"],
            expected_benefit=item["expected_benefit"],
            priority=item["priority"],
        )
        for item in items
    ]
    db.add_all(rows)
    db.commit()
    for row in rows:
        db.refresh(row)
    return {"message": "Recommendations generated", "project_id": project_id, "recommendations": rows}


@router.get("/projects/{project_id}/recommendations")
def get_recommendations(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project.id).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    return (
        db.query(Recommendation)
        .filter(Recommendation.project_id == project_id)
        .order_by(Recommendation.id)
        .all()
    )
