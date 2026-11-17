from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Project, SwotAnalysis, Recommendation
from recommendations_service import generate_recommendations

router = APIRouter(tags=["Recommendations"])


@router.post("/projects/{project_id}/recommendations")
def create_recommendations(project_id: int, db: Session = Depends(get_db)):

    project = db.query(Project).filter(Project.id == project_id).first()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Recommendations are built from the latest SWOT, so it must exist first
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
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Recommendation generation failed: {str(e)}")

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

    return {
        "message": "Recommendations generated",
        "project_id": project_id,
        "recommendations": items,
    }


@router.get("/projects/{project_id}/recommendations")
def get_recommendations(project_id: int, db: Session = Depends(get_db)):

    return (
        db.query(Recommendation)
        .filter(Recommendation.project_id == project_id)
        .order_by(Recommendation.id)
        .all()
    )