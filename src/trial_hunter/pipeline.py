from __future__ import annotations

import uuid
from datetime import datetime, timezone

from trial_hunter.config import Settings, load_patient_profile
from trial_hunter.ctgov import build_queries, search_trials
from trial_hunter.diff import compute_changes
from trial_hunter.models import (
    CandidateTrial,
    PatientProfile,
    RunRecord,
    ScoredTrial,
    Tier,
)
from trial_hunter.scorer import score_trial

SARCOMA_KEYWORDS = [
    "sarcoma",
    "leiomyosarcoma",
    "lms",
    "soft tissue",
    "mesenchymal",
]


def _pre_filter(
    trials: list[CandidateTrial], patient: PatientProfile
) -> list[CandidateTrial]:
    """Drop obviously irrelevant trials."""
    filtered: list[CandidateTrial] = []
    for trial in trials:
        conditions_lower = " ".join(trial.conditions).lower()
        title_lower = trial.brief_title.lower()
        combined = conditions_lower + " " + title_lower

        # Must have at least one sarcoma-related keyword
        if not any(kw in combined for kw in SARCOMA_KEYWORDS):
            continue

        # Drop pediatric-only trials
        if trial.max_age:
            try:
                max_age_num = int("".join(c for c in trial.max_age if c.isdigit()))
                if max_age_num < 18:
                    continue
            except ValueError:
                pass

        filtered.append(trial)
    return filtered


def _compute_composite_score(
    assessment_score: int,
    trial: CandidateTrial,
    patient: PatientProfile,
) -> float:
    """Apply deterministic scoring adjustments on top of the AI score."""
    score = assessment_score * 10.0  # base 0-100

    # Location match bonus
    if patient.preferred_locations:
        patient_locs = {loc.lower() for loc in patient.preferred_locations}
        for loc in trial.locations:
            loc_str = f"{loc.city}, {loc.state}".lower()
            if any(pl in loc_str for pl in patient_locs):
                score += 5
                break

    # Preferred institution bonus
    if patient.institution_preferences:
        prefs = {p.lower() for p in patient.institution_preferences}
        for loc in trial.locations:
            if loc.facility and any(p in loc.facility.lower() for p in prefs):
                score += 3
                break

    # Recruiting status bonus
    if trial.status == "RECRUITING":
        score += 2

    # Phase bonus
    if any(p in trial.phases for p in ["PHASE2", "PHASE3"]):
        score += 2

    return min(score, 100.0)


def _assign_tier(score: float) -> Tier:
    if score >= 70:
        return Tier.ACTIONABLE_NOW
    elif score >= 50:
        return Tier.RELEVANT_SOON
    return Tier.WATCH_LATER


async def run_pipeline(
    settings: Settings,
    previous_run: RunRecord | None = None,
) -> RunRecord:
    """Execute the full trial hunting pipeline."""
    # Step 1: Load patient profile
    patient = load_patient_profile(settings.patient_config_path)

    # Step 2: Generate search queries
    queries = build_queries(patient.diagnosis, patient.molecular_findings)
    query_terms = [q.get("query.cond", "") for q in queries]

    # Step 3-4: Pull and normalize candidates
    candidates = await search_trials(queries)
    candidates_found = len(candidates)

    # Step 5: Pre-filter
    filtered = _pre_filter(candidates, patient)
    candidates_after_filter = len(filtered)

    # Cap the number of trials to score
    to_score = filtered[: settings.max_candidates_to_score]

    # Step 6-8: AI scoring, deterministic adjustments, rank and tier
    scored: list[ScoredTrial] = []
    now = datetime.now(timezone.utc)

    for trial in to_score:
        assessment = await score_trial(patient, trial, model=settings.scorer_model)
        composite = _compute_composite_score(
            assessment.overall_relevance, trial, patient
        )
        tier = _assign_tier(composite)
        scored.append(
            ScoredTrial(
                trial=trial,
                assessment=assessment,
                composite_score=composite,
                tier=tier,
                scored_at=now,
            )
        )

    # Sort by composite score descending, keep top N
    scored.sort(key=lambda s: s.composite_score, reverse=True)
    top_trials = scored[: settings.top_n]

    # Step 9: Compare with prior
    previous_top = previous_run.top_trials if previous_run else None
    changes = compute_changes(top_trials, previous_top)

    # Build run record
    run_record = RunRecord(
        run_id=str(uuid.uuid4()),
        run_at=now,
        query_terms=query_terms,
        candidates_found=candidates_found,
        candidates_after_filter=candidates_after_filter,
        top_trials=top_trials,
        changes=changes,
    )

    return run_record
