from __future__ import annotations

from pydantic_ai import Agent, RunContext

from trial_hunter.models import CandidateTrial, PatientProfile, RelevanceAssessment

SYSTEM_INSTRUCTIONS = (
    "You are a clinical trial relevance assessor for oncology.\n\n"
    "Given a patient profile and a clinical trial, assess relevance across "
    "five dimensions on a 1-10 scale. Be conservative: do not inflate scores "
    "for speculative matches.\n\n"
    "Never claim confirmed eligibility. Flag uncertainties explicitly.\n\n"
    "Scoring guide:\n"
    "- disease_relevance: How well does the trial's target condition match "
    "the patient's diagnosis and histology?\n"
    "- biomarker_relevance: Do the trial's biomarker requirements align with "
    "the patient's molecular findings? Score 5 (neutral) if the trial has "
    "no biomarker requirements.\n"
    "- eligibility_fit: Based on available criteria, how likely is the patient "
    "to meet eligibility? Account for age, ECOG, prior treatments, disease status.\n"
    "- timing_relevance: Is this trial appropriate given the patient's current "
    "treatment line and disease trajectory?\n"
    "- practical_access: Are trial locations accessible given the patient's "
    "geography preferences?\n\n"
    "overall_relevance should be your holistic judgment, not a simple average."
)

_agent: Agent[PatientProfile, RelevanceAssessment] | None = None
_agent_model: str | None = None


def _get_agent(model: str) -> Agent[PatientProfile, RelevanceAssessment]:
    global _agent, _agent_model
    if _agent is not None and _agent_model == model:
        return _agent

    agent = Agent(
        model,
        deps_type=PatientProfile,
        output_type=RelevanceAssessment,
        instructions=SYSTEM_INSTRUCTIONS,
        defer_model_check=True,
    )

    @agent.system_prompt
    def add_patient_context(ctx: RunContext[PatientProfile]) -> str:
        p = ctx.deps
        return (
            f"\nPatient context:\n"
            f"- Diagnosis: {p.diagnosis}, {p.histology}\n"
            f"- Primary site: {p.primary_site}\n"
            f"- Disease status: {p.disease_status}\n"
            f"- Metastases: {', '.join(p.metastasis_sites)}\n"
            f"- Molecular: {', '.join(p.molecular_findings)}\n"
            f"- MSI: {p.msi_status}, TMB: {p.tmb}\n"
            f"- Prior treatments: {', '.join(p.prior_treatments)}\n"
            f"- Current treatment: {p.current_treatment or 'None'}\n"
            f"- ECOG: {p.ecog_performance_status}\n"
            f"- Age: {p.age}\n"
            f"- Preferred locations: {', '.join(p.preferred_locations)}\n"
            f"- Max travel: {p.max_travel_miles} miles\n"
            f"- Preferred institutions: {', '.join(p.institution_preferences)}\n"
        )

    _agent = agent
    _agent_model = model
    return _agent


def _format_trial_prompt(trial: CandidateTrial) -> str:
    interventions_str = ", ".join(
        f"{i.name} ({i.type})" for i in trial.interventions
    )
    locations_str = ", ".join(
        f"{loc.facility or '?'}, {loc.city}, {loc.state}"
        for loc in trial.locations[:10]
    )
    return (
        f"Assess this trial for the patient:\n\n"
        f"**Trial:** {trial.brief_title} ({trial.nct_id})\n"
        f"**Phase:** {', '.join(trial.phases) or 'Not specified'}\n"
        f"**Status:** {trial.status}\n"
        f"**Conditions:** {', '.join(trial.conditions)}\n"
        f"**Interventions:** {interventions_str or 'Not specified'}\n"
        f"**Eligibility Criteria:**\n{trial.eligibility_criteria or 'Not available'}\n"
        f"**Locations:** {locations_str or 'Not listed'}\n"
        f"**Sponsor:** {trial.lead_sponsor or 'Unknown'}\n"
        f"**Enrollment:** {trial.enrollment or 'Unknown'}\n"
        f"**Link:** {trial.url}"
    )


async def score_trial(
    patient: PatientProfile, trial: CandidateTrial, model: str = "anthropic:claude-sonnet-4-6"
) -> RelevanceAssessment:
    agent = _get_agent(model)
    prompt = _format_trial_prompt(trial)
    result = await agent.run(prompt, deps=patient)
    return result.output
