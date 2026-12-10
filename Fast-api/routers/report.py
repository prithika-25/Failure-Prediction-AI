from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import get_db
from models import (
    ComprehensiveReport,
    EarlyWarningAssessment,
    Project,
    MarketAnalysis,
    SwotAnalysis,
    Recommendation,
    RiskMitigation,
    ProjectAgentAnalysis,
    FinancialPlan,
    SuccessPrediction,
    FeasibilityAssessment,
    ProjectRoadmap,
    RiskAssessment,
    WhatIfAnalysis,
)
from risk_service import RISK_CATEGORIES, summarize_risk_assessment

router = APIRouter(tags=["Report"])


def _serialize(value):
    if value is None:
        return None
    if hasattr(value, "__table__"):
        return {
            column.name: _serialize(getattr(value, column.name))
            for column in value.__table__.columns
        }
    if isinstance(value, dict):
        return {key: _serialize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialize(item) for item in value]
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def build_comprehensive_report(project_id: int, db: Session):
    project = db.query(Project).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    market = (
        db.query(MarketAnalysis)
        .filter(MarketAnalysis.project_id == project_id)
        .order_by(MarketAnalysis.id.desc())
        .first()
    )
    swot = (
        db.query(SwotAnalysis)
        .filter(SwotAnalysis.project_id == project_id)
        .order_by(SwotAnalysis.id.desc())
        .first()
    )
    recommendations = (
        db.query(Recommendation)
        .filter(Recommendation.project_id == project_id)
        .order_by(Recommendation.id.desc())
        .all()
    )
    priority_order = {"High": 0, "Medium": 1, "Low": 2}
    recommendations.sort(key=lambda row: priority_order.get(row.priority, 3))

    mitigations = (
        db.query(RiskMitigation)
        .filter(RiskMitigation.project_id == project_id)
        .order_by(RiskMitigation.created_at.desc(), RiskMitigation.id.desc())
        .all()
    )
    agent = (
        db.query(ProjectAgentAnalysis)
        .filter(ProjectAgentAnalysis.project_id == project_id)
        .order_by(ProjectAgentAnalysis.created_at.desc(), ProjectAgentAnalysis.id.desc())
        .first()
    )
    risk_summary = (
        db.query(SuccessPrediction)
        .filter(SuccessPrediction.project_id == project_id)
        .order_by(SuccessPrediction.created_at.desc(), SuccessPrediction.id.desc())
        .first()
    )
    risk_rows = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.project_id == project_id)
        .order_by(RiskAssessment.id.desc())
        .limit(len(RISK_CATEGORIES))
        .all()
    )
    risk_by_category = {row.risk_category: row for row in risk_rows}
    risk_assessment = None
    if risk_summary and set(risk_by_category) == set(RISK_CATEGORIES):
        validated = summarize_risk_assessment([
            {
                "category": category,
                "score": risk_by_category[category].risk_score,
                "description": risk_by_category[category].risk_description,
            }
            for category in RISK_CATEGORIES
        ])
        risk_assessment = {
            "overall_risk_score": risk_summary.overall_risk_score,
            "risk_level": risk_summary.risk_level,
            "success_probability": risk_summary.success_probability,
            "risk_categories": validated["risk_categories"],
            "key_risk_factors": validated["key_risk_factors"],
            "disclaimer": validated["disclaimer"],
        }

    feasibility = (
        db.query(FeasibilityAssessment)
        .filter(FeasibilityAssessment.project_id == project_id)
        .order_by(FeasibilityAssessment.created_at.desc(), FeasibilityAssessment.id.desc())
        .first()
    )
    financial_plan = (
        db.query(FinancialPlan)
        .filter(FinancialPlan.project_id == project_id)
        .order_by(FinancialPlan.created_at.desc(), FinancialPlan.id.desc())
        .first()
    )
    roadmap = (
        db.query(ProjectRoadmap)
        .filter(ProjectRoadmap.project_id == project_id)
        .order_by(ProjectRoadmap.created_at.desc(), ProjectRoadmap.id.desc())
        .first()
    )
    what_if = (
        db.query(WhatIfAnalysis)
        .filter(WhatIfAnalysis.project_id == project_id)
        .order_by(WhatIfAnalysis.created_at.desc(), WhatIfAnalysis.id.desc())
        .first()
    )
    early_warning = (
        db.query(EarlyWarningAssessment)
        .filter(EarlyWarningAssessment.project_id == project_id)
        .order_by(EarlyWarningAssessment.created_at.desc(), EarlyWarningAssessment.id.desc())
        .first()
    )

    sections = {
        "project": project,
        "market_analysis": market,
        "swot": swot,
        "risk_assessment": risk_assessment,
        "feasibility": feasibility,
        "recommendations": recommendations,
        "mitigations": mitigations,
        "financial_plan": financial_plan,
        "agent_analysis": agent,
        "roadmap": roadmap,
        "early_warning": early_warning,
        "what_if_analysis": what_if,
    }
    availability = {
        key: value is not None and value != []
        for key, value in sections.items()
    }

    executive_summary = [
        f"Assessment report for {project.project_name}.",
    ]
    if risk_assessment:
        executive_summary.append(
            f"Current overall risk is {risk_assessment['overall_risk_score']}/100 "
            f"({risk_assessment['risk_level']})."
        )
    if early_warning:
        executive_summary.append(
            f"Early warning ML risk score is {early_warning.risk_score}/100 "
            f"({early_warning.risk_level})."
        )
    if what_if:
        executive_summary.append(
            f"Latest What-if scenario '{what_if.scenario_name}' changed the score by "
            f"{what_if.results['overall_score_change']} points."
        )
    ready_count = sum(availability.values())
    executive_summary.append(
        f"{ready_count} of {len(availability)} report sections contain saved data."
    )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project_id": project_id,
        "project": _serialize(project),
        "milestone_1": {
            "market_analysis": _serialize(market),
        },
        "milestone_2": {
            "risk_assessment": _serialize(risk_assessment),
            "swot": _serialize(swot),
            "feasibility": _serialize(feasibility),
        },
        "milestone_3": {
            "recommendations": _serialize(recommendations),
            "financial_plan": _serialize(financial_plan),
            "risk_mitigations": _serialize(mitigations),
            "langchain_agent_analysis": _serialize(agent),
            "improvement_roadmap": _serialize(roadmap),
        },
        "milestone_4": {
            "what_if_analysis": _serialize(what_if),
            "early_warning": _serialize(early_warning),
            "early_warning_status": (
                "Available"
                if early_warning is not None
                else "No early warning assessment generated yet."
            ),
        },
        "data_availability": availability,
        "executive_summary": executive_summary,
        "disclaimer": (
            "This report combines saved project-module outputs. Missing modules are "
            "reported as unavailable; risk and What-if scores are heuristic indicators, "
            "not calibrated predictions."
        ),
    }


def _saved_report_response(record: ComprehensiveReport):
    return {
        "report_id": record.id,
        "project_id": record.project_id,
        **record.report_data,
    }

def _analysis_status(record, generated_at=None):
    return {
        "ready": record is not None,
        "generated_at": generated_at if generated_at is not None else getattr(record, "created_at", None),
    }


@router.get("/projects/{project_id}/report")
def get_report(project_id: int, db: Session = Depends(get_db)):

    project = db.query(Project).filter(Project.id == project_id).first()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    market = (
        db.query(MarketAnalysis)
        .filter(MarketAnalysis.project_id == project_id)
        .order_by(MarketAnalysis.id.desc())
        .first()
    )

    swot_row = (
        db.query(SwotAnalysis)
        .filter(SwotAnalysis.project_id == project_id)
        .order_by(SwotAnalysis.id.desc())
        .first()
    )
    swot = None
    if swot_row:
        swot = {
            "id": swot_row.id,
            "project_id": swot_row.project_id,
            "strengths": swot_row.strengths,
            "weaknesses": swot_row.weaknesses,
            "opportunities": swot_row.opportunities,
            "threats": swot_row.threats,
            "created_at": swot_row.created_at,
        }


    recommendations = (
        db.query(Recommendation)
        .filter(Recommendation.project_id == project_id)
        .order_by(Recommendation.id)
        .all()
    )
    priority_order = {"High": 0, "Medium": 1, "Low": 2}
    recommendations.sort(key=lambda item: priority_order.get(item.priority, 3))

    mitigations = (
        db.query(RiskMitigation)
        .filter(RiskMitigation.project_id == project_id)
        .order_by(RiskMitigation.created_at.desc(), RiskMitigation.id.desc())
        .all()
    )
    agent_record = (
        db.query(ProjectAgentAnalysis)
        .filter(ProjectAgentAnalysis.project_id == project_id)
        .order_by(ProjectAgentAnalysis.created_at.desc(), ProjectAgentAnalysis.id.desc())
        .first()
    )
    agent_analysis = (
        {"analysis_id": agent_record.id, "generated_at": agent_record.created_at, **agent_record.analysis}
        if agent_record
        else None
    )

    risk_assessment = (
        db.query(SuccessPrediction)
        .filter(SuccessPrediction.project_id == project_id)
        .order_by(SuccessPrediction.id.desc())
        .first()
    )
    feasibility = (
        db.query(FeasibilityAssessment)
        .filter(FeasibilityAssessment.project_id == project_id)
        .order_by(FeasibilityAssessment.id.desc())
        .first()
    )
    financial_plan = (
        db.query(FinancialPlan)
        .filter(FinancialPlan.project_id == project_id)
        .order_by(FinancialPlan.id.desc())
        .first()
    )
    roadmap_record = (
        db.query(ProjectRoadmap)
        .filter(ProjectRoadmap.project_id == project_id)
        .order_by(ProjectRoadmap.id.desc())
        .first()
    )
    early_warning = (
        db.query(EarlyWarningAssessment)
        .filter(EarlyWarningAssessment.project_id == project_id)
        .order_by(EarlyWarningAssessment.created_at.desc(), EarlyWarningAssessment.id.desc())
        .first()
    )
    what_if_record = (
        db.query(WhatIfAnalysis)
        .filter(WhatIfAnalysis.project_id == project_id)
        .order_by(WhatIfAnalysis.created_at.desc(), WhatIfAnalysis.id.desc())
        .first()
    )
    what_if_analysis = (
        {
            "analysis_id": what_if_record.id,
            "project_id": what_if_record.project_id,
            "scenario_name": what_if_record.scenario_name,
            "inputs": what_if_record.inputs,
            **what_if_record.results,
            "created_at": what_if_record.created_at,
        }
        if what_if_record
        else None
    )
    roadmap = (
        {
            "id": roadmap_record.id,
            "generated_at": roadmap_record.created_at,
            "updated_at": roadmap_record.roadmap.get("updated_at"),
            **roadmap_record.roadmap,
        }
        if roadmap_record
        else None
    )
    recommendation_created_at = max(
        (item.created_at for item in recommendations if item.created_at is not None),
        default=None,
    )
    analysis_status = {
        "market_analysis": _analysis_status(market),
        "risk_assessment": _analysis_status(risk_assessment),
        "feasibility": _analysis_status(feasibility),
        "swot": _analysis_status(swot_row),
        "recommendations": _analysis_status(recommendations, recommendation_created_at),
        "financial_plan": _analysis_status(financial_plan),
        "mitigation": _analysis_status(mitigations, mitigations[0].created_at if mitigations else None),
        "roadmap": _analysis_status(roadmap_record),
        "agents": _analysis_status(agent_record),
        "early_warning": _analysis_status(early_warning),
        "what_if_analysis": _analysis_status(what_if_record),
    }

    return {
        "project": project,
        "market_analysis": market,
        "swot": swot,
        "recommendations": recommendations,
        "mitigations": mitigations,
        "risk_assessment": risk_assessment,
        "feasibility": feasibility,
        "financial_plan": financial_plan,
        "roadmap": roadmap,
        "agent_analysis": agent_analysis,
        "early_warning": early_warning,
        "what_if_analysis": what_if_analysis,
        "analysis_status": analysis_status,
        "sources": {
            "project": "Submitted by the user",
            "market_analysis": "Generated by Gemini from the project details",
            "swot": "Generated by Gemini from the project and market analysis",
            "recommendations": "Generated by Gemini from the project and SWOT analysis",
            "mitigations": "Generated from high-priority risk assessment items",
            "risk_assessment": "Generated from the project details",
            "feasibility": "Calculated from the saved risk assessment",
            "financial_plan": "Generated from the project details and budget",
            "roadmap": "Generated from saved risk, SWOT, feasibility, and mitigation results",
            "agent_analysis": "Generated by the LangGraph research, math, and code agents",
            "early_warning": "Generated by the Milestone 4 ML early warning model",
            "what_if_analysis": "Calculated by the Milestone 4 What-if sensitivity model",
        },
    }


@router.post("/projects/{project_id}/comprehensive-report", status_code=201)
def create_comprehensive_report(project_id: int, db: Session = Depends(get_db)):
    report_data = build_comprehensive_report(project_id, db)
    record = ComprehensiveReport(project_id=project_id, report_data=report_data)
    try:
        db.add(record)
        db.commit()
        db.refresh(record)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save the comprehensive report.",
        ) from exc
    return _saved_report_response(record)


@router.get("/projects/{project_id}/comprehensive-report")
def get_latest_comprehensive_report(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project.id).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    record = (
        db.query(ComprehensiveReport)
        .filter(ComprehensiveReport.project_id == project_id)
        .order_by(ComprehensiveReport.created_at.desc(), ComprehensiveReport.id.desc())
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="No comprehensive report found")
    return _saved_report_response(record)
