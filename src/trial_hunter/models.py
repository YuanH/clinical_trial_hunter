from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel


class PatientProfile(BaseModel):
    name: str
    age: int
    diagnosis: str
    histology: str
    primary_site: str
    disease_status: str
    metastasis_sites: list[str] = []
    molecular_findings: list[str] = []
    msi_status: str = ""
    tmb: str = ""
    prior_treatments: list[str] = []
    current_treatment: str | None = None
    ecog_performance_status: int = 0
    preferred_locations: list[str] = []
    max_travel_miles: int = 100
    institution_preferences: list[str] = []


class TrialLocation(BaseModel):
    facility: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None


class TrialIntervention(BaseModel):
    type: str
    name: str
    description: str | None = None


class CandidateTrial(BaseModel):
    nct_id: str
    brief_title: str
    official_title: str | None = None
    status: str
    phases: list[str] = []
    conditions: list[str] = []
    interventions: list[TrialIntervention] = []
    eligibility_criteria: str | None = None
    min_age: str | None = None
    max_age: str | None = None
    sex: str | None = None
    locations: list[TrialLocation] = []
    lead_sponsor: str | None = None
    study_type: str | None = None
    enrollment: int | None = None
    start_date: str | None = None
    primary_completion_date: str | None = None
    url: str = ""


class RelevanceAssessment(BaseModel):
    disease_relevance: int
    disease_reasoning: str
    biomarker_relevance: int
    biomarker_reasoning: str
    eligibility_fit: int
    eligibility_reasoning: str
    timing_relevance: int
    timing_reasoning: str
    practical_access: int
    practical_reasoning: str
    overall_relevance: int
    key_unknowns: list[str]
    why_relevant: str
    suggested_action: str


class Tier(str, Enum):
    ACTIONABLE_NOW = "actionable_now"
    RELEVANT_SOON = "relevant_soon"
    WATCH_LATER = "watch_later"


class ScoredTrial(BaseModel):
    trial: CandidateTrial
    assessment: RelevanceAssessment
    composite_score: float
    tier: Tier
    scored_at: datetime


class TrialChange(BaseModel):
    nct_id: str
    change_type: str  # "new" | "upgraded" | "downgraded" | "removed" | "status_changed"
    detail: str


class RunRecord(BaseModel):
    run_id: str
    run_at: datetime
    query_terms: list[str]
    candidates_found: int
    candidates_after_filter: int
    top_trials: list[ScoredTrial]
    changes: list[TrialChange]
