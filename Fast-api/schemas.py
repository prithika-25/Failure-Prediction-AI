from pydantic import BaseModel, Field
from typing import Optional



class ProjectCreate(BaseModel):

    project_name: str

    project_type: str

    industry: str

    business_model: Optional[str] = None

    target_market: Optional[str] = None

    budget: Optional[float] = Field(default=0.0, ge=0.0)

    description: str

    objectives: str

    competitors: Optional[str] = None


class StartupCreate(BaseModel):
    startup_name: str
    industry: Optional[str] = None
    business_model: Optional[str] = None
    target_market: Optional[str] = None
    budget: Optional[float] = Field(default=0.0, ge=0.0)
    description: Optional[str] = None
    objectives: Optional[str] = None
    competitors: Optional[str] = None
    resources: Optional[str] = None