from __future__ import annotations

import httpx

from trial_hunter.models import CandidateTrial, TrialIntervention, TrialLocation

BASE_URL = "https://clinicaltrials.gov/api/v2"


async def search_trials(queries: list[dict[str, str]]) -> list[CandidateTrial]:
    """Execute multiple queries against ClinicalTrials.gov, deduplicate by NCT ID."""
    seen_ids: set[str] = set()
    results: list[CandidateTrial] = []

    async with httpx.AsyncClient(timeout=30.0) as client:
        for query_params in queries:
            params = {**query_params, "pageSize": "100"}
            while True:
                resp = await client.get(f"{BASE_URL}/studies", params=params)
                resp.raise_for_status()
                data = resp.json()
                for study in data.get("studies", []):
                    trial = _normalize_study(study)
                    if trial.nct_id not in seen_ids:
                        seen_ids.add(trial.nct_id)
                        results.append(trial)
                next_token = data.get("nextPageToken")
                if not next_token:
                    break
                params["pageToken"] = next_token

    return results


def _normalize_study(study: dict) -> CandidateTrial:
    """Map ClinicalTrials.gov API v2 JSON into a CandidateTrial."""
    proto = study.get("protocolSection", {})
    ident = proto.get("identificationModule", {})
    status_mod = proto.get("statusModule", {})
    design = proto.get("designModule", {})
    conditions_mod = proto.get("conditionsModule", {})
    arms = proto.get("armsInterventionsModule", {})
    elig = proto.get("eligibilityModule", {})
    contacts = proto.get("contactsLocationsModule", {})
    sponsor_mod = proto.get("sponsorCollaboratorsModule", {})

    nct_id = ident.get("nctId", "")

    interventions = [
        TrialIntervention(
            type=i.get("type", ""),
            name=i.get("name", ""),
            description=i.get("description"),
        )
        for i in arms.get("interventions", [])
    ]

    locations = [
        TrialLocation(
            facility=loc.get("facility"),
            city=loc.get("city"),
            state=loc.get("state"),
            country=loc.get("country"),
        )
        for loc in contacts.get("locations", [])
    ]

    lead_sponsor = sponsor_mod.get("leadSponsor", {}).get("name")

    return CandidateTrial(
        nct_id=nct_id,
        brief_title=ident.get("briefTitle", ""),
        official_title=ident.get("officialTitle"),
        status=status_mod.get("overallStatus", ""),
        phases=design.get("phases", []),
        conditions=conditions_mod.get("conditions", []),
        interventions=interventions,
        eligibility_criteria=elig.get("eligibilityCriteria"),
        min_age=elig.get("minimumAge"),
        max_age=elig.get("maximumAge"),
        sex=elig.get("sex"),
        locations=locations,
        lead_sponsor=lead_sponsor,
        study_type=design.get("studyType"),
        enrollment=proto.get("designModule", {})
        .get("enrollmentInfo", {})
        .get("count"),
        start_date=status_mod.get("startDateStruct", {}).get("date"),
        primary_completion_date=status_mod.get(
            "primaryCompletionDateStruct", {}
        ).get("date"),
        url=f"https://clinicaltrials.gov/study/{nct_id}",
    )


def build_queries(
    diagnosis: str, molecular_findings: list[str]
) -> list[dict[str, str]]:
    """Generate a bundle of search queries from the patient profile."""
    status_filter = "RECRUITING|NOT_YET_RECRUITING"

    queries: list[dict[str, str]] = [
        {
            "query.cond": diagnosis.lower(),
            "filter.overallStatus": status_filter,
        },
        {
            "query.cond": "soft tissue sarcoma",
            "filter.overallStatus": status_filter,
        },
    ]

    for marker in molecular_findings:
        queries.append(
            {
                "query.cond": diagnosis.lower(),
                "query.term": marker,
                "filter.overallStatus": status_filter,
            }
        )

    return queries
