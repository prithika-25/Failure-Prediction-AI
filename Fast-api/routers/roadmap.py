from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from models import (
    FeasibilityAssessment,
    Project,
    ProjectRoadmap,
    RiskAssessment,
    RiskMitigation,
    SuccessPrediction,
    SwotAnalysis,
)
from roadmap_service import generate_improvement_roadmap
from risk_service import RISK_CATEGORIES
from schemas import RoadmapPhaseProgressUpdate

router = APIRouter(tags=["Project roadmap"])


def _latest(db: Session, model, project_id: int):
    return (
        db.query(model)
        .filter(model.project_id == project_id)
        .order_by(model.id.desc())
        .first()
    )


def _get_project(db: Session, project_id: int):
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _build_roadmap(db: Session, project_id: int):
    project = _get_project(db, project_id)
    prediction = _latest(db, SuccessPrediction, project_id)
    swot = _latest(db, SwotAnalysis, project_id)
    feasibility = _latest(db, FeasibilityAssessment, project_id)
    if prediction is None:
        raise HTTPException(status_code=409, detail="Generate a risk assessment before the roadmap.")
    if swot is None:
        raise HTTPException(status_code=409, detail="Generate a SWOT analysis before the roadmap.")
    if feasibility is None or feasibility.success_prediction_id != prediction.id:
        raise HTTPException(status_code=409, detail="Generate feasibility for the latest risk assessment before the roadmap.")

    latest_rows = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.project_id == project_id)
        .order_by(RiskAssessment.id.desc())
        .limit(len(RISK_CATEGORIES))
        .all()
    )
    by_category = {row.risk_category: row for row in latest_rows}
    if set(by_category) != set(RISK_CATEGORIES):
        raise HTTPException(status_code=409, detail="The latest risk assessment is incomplete.")
    risk_rows = [by_category[category] for category in RISK_CATEGORIES]

    high_risk_ids = [row.id for row in risk_rows if row.priority_level.lower() == "high"]
    mitigation_rows = []
    if high_risk_ids:
        mitigation_rows = (
            db.query(RiskMitigation)
            .filter(
                RiskMitigation.project_id == project_id,
                RiskMitigation.risk_assessment_id.in_(high_risk_ids),
            )
            .order_by(RiskMitigation.id.asc())
            .all()
        )
        if not mitigation_rows:
            raise HTTPException(status_code=409, detail="Generate mitigation strategies before the roadmap.")

    return generate_improvement_roadmap(
        project,
        risk_rows,
        prediction,
        swot,
        feasibility,
        mitigation_rows,
    )


@router.post("/projects/{project_id}/roadmap", status_code=201)
def create_project_roadmap(project_id: int, db: Session = Depends(get_db)):
    try:
        roadmap = _build_roadmap(db, project_id)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Roadmap generation failed: {exc}") from exc

    roadmap["phases"] = [
        {"status": "Not started", "owner": "", "due_date": None, **phase}
        for phase in roadmap["phases"]
    ]
    record = ProjectRoadmap(project_id=project_id, roadmap=roadmap)
    try:
        db.add(record)
        db.commit()
        db.refresh(record)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not save the project roadmap.") from exc

    return {"id": record.id, "project_id": project_id, "generated_at": record.created_at, **record.roadmap}


@router.get("/projects/{project_id}/roadmap")
def get_project_roadmap(project_id: int, db: Session = Depends(get_db)):
    _get_project(db, project_id)
    record = (
        db.query(ProjectRoadmap)
        .filter(ProjectRoadmap.project_id == project_id)
        .order_by(ProjectRoadmap.id.desc())
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="No improvement roadmap has been generated yet.")
    return {"id": record.id, "project_id": project_id, "generated_at": record.created_at, **record.roadmap}


@router.put("/projects/{project_id}/roadmap/phases/{phase_number}/progress")
def update_roadmap_phase_progress(
    project_id: int,
    phase_number: int,
    progress: RoadmapPhaseProgressUpdate,
    db: Session = Depends(get_db),
):
    _get_project(db, project_id)
    record = (
        db.query(ProjectRoadmap)
        .filter(ProjectRoadmap.project_id == project_id)
        .order_by(ProjectRoadmap.id.desc())
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Generate a roadmap before updating phase progress.")

    updated_roadmap = dict(record.roadmap)
    phases = [dict(phase) for phase in updated_roadmap.get("phases", [])]
    phase = next((item for item in phases if item.get("phase_number") == phase_number), None)
    if phase is None:
        raise HTTPException(status_code=404, detail="Roadmap phase not found.")

    phase.update(progress.model_dump(mode="json"))
    updated_roadmap["phases"] = phases
    updated_roadmap["updated_at"] = datetime.now(timezone.utc).isoformat()
    record.roadmap = updated_roadmap
    try:
        db.commit()
        db.refresh(record)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not save roadmap phase progress.") from exc
    return {
        "project_id": project_id,
        "roadmap_id": record.id,
        "phase": phase,
        "updated_at": updated_roadmap["updated_at"],
    }
