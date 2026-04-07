from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field


class ExtractedSoWData(BaseModel):
    client_name: Optional[str] = None
    project_title: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    budget: Optional[float] = None
    currency: Optional[str] = None
    deliverables: list[str] = Field(default_factory=list)
    team_size: Optional[int] = None
    technologies: list[str] = Field(default_factory=list)
    payment_terms: Optional[str] = None
    assumptions: list[str] = Field(default_factory=list)
    out_of_scope: list[str] = Field(default_factory=list)


class EnrichedProjectData(BaseModel):
    # Fields from ExtractedSoWData
    client_name: Optional[str] = None
    project_title: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    budget: Optional[float] = None
    currency: Optional[str] = None
    deliverables: list[str] = Field(default_factory=list)
    team_size: Optional[int] = None
    technologies: list[str] = Field(default_factory=list)
    payment_terms: Optional[str] = None
    assumptions: list[str] = Field(default_factory=list)
    out_of_scope: list[str] = Field(default_factory=list)
    # Enriched fields
    client_id: Optional[str] = None
    account_manager: Optional[str] = None
    delivery_framework: Optional[str] = None
    team_composition: list[dict] = Field(default_factory=list)
    validation_errors: list[str] = Field(default_factory=list)


class AccelerateProject(BaseModel):
    project_title: Optional[str] = None
    client_id: Optional[str] = None
    project_type: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    budget: Optional[float] = None
    currency: Optional[str] = None
    delivery_framework: Optional[str] = None
    project_manager: Optional[str] = None
    location: Optional[str] = None
    team_composition: list[dict] = Field(default_factory=list)
    description: Optional[str] = None
    deliverables: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    status: str = "draft"


class SubmissionResult(BaseModel):
    project_id: str
    status: str
    created_at: str
    accelerate_url: str
