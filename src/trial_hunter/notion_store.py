from __future__ import annotations

from datetime import datetime, timezone

from notion_client import Client

from trial_hunter.models import RunRecord, ScoredTrial, TrialChange


def create_notion_client(token: str) -> Client:
    return Client(auth=token)


# ---------------------------------------------------------------------------
# Setup: create the three databases under a parent page
# ---------------------------------------------------------------------------

def setup_databases(client: Client, parent_page_id: str) -> dict[str, str]:
    """Create Trial Results, Run History, and Change Log databases. Returns DB IDs."""
    trials_db = client.databases.create(
        parent={"type": "page_id", "page_id": parent_page_id},
        title=[{"type": "text", "text": {"content": "Trial Results"}}],
        properties={
            "Title": {"title": {}},
            "NCT ID": {"rich_text": {}},
            "Status": {
                "select": {
                    "options": [
                        {"name": "RECRUITING", "color": "green"},
                        {"name": "NOT_YET_RECRUITING", "color": "yellow"},
                    ]
                }
            },
            "Phase": {
                "multi_select": {
                    "options": [
                        {"name": "EARLY_PHASE1", "color": "gray"},
                        {"name": "PHASE1", "color": "blue"},
                        {"name": "PHASE2", "color": "purple"},
                        {"name": "PHASE3", "color": "orange"},
                        {"name": "PHASE4", "color": "red"},
                    ]
                }
            },
            "Tier": {
                "select": {
                    "options": [
                        {"name": "actionable_now", "color": "green"},
                        {"name": "relevant_soon", "color": "yellow"},
                        {"name": "watch_later", "color": "blue"},
                    ]
                }
            },
            "Composite Score": {"number": {"format": "number"}},
            "Overall Relevance": {"number": {"format": "number"}},
            "Why Relevant": {"rich_text": {}},
            "Key Unknowns": {"rich_text": {}},
            "Suggested Action": {"rich_text": {}},
            "Sponsor": {"rich_text": {}},
            "Locations": {"rich_text": {}},
            "CT.gov Link": {"url": {}},
            "Last Scored": {"date": {}},
            "Run ID": {"rich_text": {}},
        },
    )

    runs_db = client.databases.create(
        parent={"type": "page_id", "page_id": parent_page_id},
        title=[{"type": "text", "text": {"content": "Run History"}}],
        properties={
            "Run ID": {"title": {}},
            "Run At": {"date": {}},
            "Candidates Found": {"number": {"format": "number"}},
            "After Filter": {"number": {"format": "number"}},
            "Top Trial Count": {"number": {"format": "number"}},
            "Changes Summary": {"rich_text": {}},
        },
    )

    changes_db = client.databases.create(
        parent={"type": "page_id", "page_id": parent_page_id},
        title=[{"type": "text", "text": {"content": "Change Log"}}],
        properties={
            "Change": {"title": {}},
            "NCT ID": {"rich_text": {}},
            "Change Type": {
                "select": {
                    "options": [
                        {"name": "new", "color": "green"},
                        {"name": "upgraded", "color": "blue"},
                        {"name": "downgraded", "color": "orange"},
                        {"name": "removed", "color": "red"},
                        {"name": "status_changed", "color": "purple"},
                    ]
                }
            },
            "Run ID": {"rich_text": {}},
            "Date": {"date": {}},
        },
    )

    return {
        "trials": trials_db["id"],
        "runs": runs_db["id"],
        "changes": changes_db["id"],
    }


# ---------------------------------------------------------------------------
# Write operations
# ---------------------------------------------------------------------------

def _rich_text(text: str) -> list[dict]:
    # Notion API limits rich_text content to 2000 chars
    return [{"type": "text", "text": {"content": text[:2000]}}]


def save_trial(
    client: Client, db_id: str, trial: ScoredTrial, run_id: str
) -> None:
    """Create a page in the Trial Results database for a scored trial."""
    locations_str = ", ".join(
        f"{loc.facility or '?'} ({loc.city}, {loc.state})"
        for loc in trial.trial.locations[:5]
    )
    client.pages.create(
        parent={"database_id": db_id},
        properties={
            "Title": {"title": _rich_text(trial.trial.brief_title)},
            "NCT ID": {"rich_text": _rich_text(trial.trial.nct_id)},
            "Status": {"select": {"name": trial.trial.status}},
            "Phase": {
                "multi_select": [{"name": p} for p in trial.trial.phases]
            },
            "Tier": {"select": {"name": trial.tier.value}},
            "Composite Score": {"number": trial.composite_score},
            "Overall Relevance": {"number": trial.assessment.overall_relevance},
            "Why Relevant": {
                "rich_text": _rich_text(trial.assessment.why_relevant)
            },
            "Key Unknowns": {
                "rich_text": _rich_text(
                    "; ".join(trial.assessment.key_unknowns)
                )
            },
            "Suggested Action": {
                "rich_text": _rich_text(trial.assessment.suggested_action)
            },
            "Sponsor": {
                "rich_text": _rich_text(trial.trial.lead_sponsor or "Unknown")
            },
            "Locations": {"rich_text": _rich_text(locations_str)},
            "CT.gov Link": {"url": trial.trial.url},
            "Last Scored": {
                "date": {"start": trial.scored_at.isoformat()}
            },
            "Run ID": {"rich_text": _rich_text(run_id)},
        },
    )


def save_run(
    client: Client,
    runs_db_id: str,
    changes_db_id: str,
    trials_db_id: str,
    run: RunRecord,
) -> None:
    """Persist a complete run to Notion."""
    # Save run history
    changes_summary = "; ".join(c.detail for c in run.changes) or "No changes"
    client.pages.create(
        parent={"database_id": runs_db_id},
        properties={
            "Run ID": {"title": _rich_text(run.run_id)},
            "Run At": {"date": {"start": run.run_at.isoformat()}},
            "Candidates Found": {"number": run.candidates_found},
            "After Filter": {"number": run.candidates_after_filter},
            "Top Trial Count": {"number": len(run.top_trials)},
            "Changes Summary": {"rich_text": _rich_text(changes_summary)},
        },
    )

    # Save each top trial
    for trial in run.top_trials:
        save_trial(client, trials_db_id, trial, run.run_id)

    # Save change log entries
    for change in run.changes:
        client.pages.create(
            parent={"database_id": changes_db_id},
            properties={
                "Change": {"title": _rich_text(change.detail)},
                "NCT ID": {"rich_text": _rich_text(change.nct_id)},
                "Change Type": {"select": {"name": change.change_type}},
                "Run ID": {"rich_text": _rich_text(run.run_id)},
                "Date": {"date": {"start": run.run_at.isoformat()}},
            },
        )


# ---------------------------------------------------------------------------
# Read operations
# ---------------------------------------------------------------------------

def load_latest_run(
    client: Client, runs_db_id: str, trials_db_id: str
) -> RunRecord | None:
    """Load the most recent run record from Notion."""
    # Query run history sorted by Run At descending
    results = client.data_sources.query(
        data_source_id=runs_db_id,
        sorts=[{"property": "Run At", "direction": "descending"}],
        page_size=1,
    )

    if not results["results"]:
        return None

    run_page = results["results"][0]
    props = run_page["properties"]

    run_id = _extract_title(props.get("Run ID", {}))
    run_at_str = props.get("Run At", {}).get("date", {}).get("start", "")
    run_at = datetime.fromisoformat(run_at_str) if run_at_str else datetime.now(timezone.utc)

    # Load the top trials for this run
    trial_results = client.data_sources.query(
        data_source_id=trials_db_id,
        filter={"property": "Run ID", "rich_text": {"equals": run_id}},
    )

    top_trials = [_page_to_scored_trial(p) for p in trial_results["results"]]

    return RunRecord(
        run_id=run_id,
        run_at=run_at,
        query_terms=[],
        candidates_found=_extract_number(props.get("Candidates Found", {})),
        candidates_after_filter=_extract_number(props.get("After Filter", {})),
        top_trials=top_trials,
        changes=[],
    )


def _extract_title(prop: dict) -> str:
    title_arr = prop.get("title", [])
    return title_arr[0]["plain_text"] if title_arr else ""


def _extract_rich_text(prop: dict) -> str:
    rt_arr = prop.get("rich_text", [])
    return rt_arr[0]["plain_text"] if rt_arr else ""


def _extract_number(prop: dict) -> int:
    return int(prop.get("number", 0) or 0)


def _page_to_scored_trial(page: dict) -> ScoredTrial:
    """Reconstruct a ScoredTrial from a Notion page. Minimal reconstruction for diff purposes."""
    from trial_hunter.models import (
        CandidateTrial,
        RelevanceAssessment,
        Tier,
    )

    props = page["properties"]
    nct_id = _extract_rich_text(props.get("NCT ID", {}))
    title = _extract_title(props.get("Title", {}))
    status_sel = props.get("Status", {}).get("select")
    status = status_sel["name"] if status_sel else ""
    phases = [s["name"] for s in props.get("Phase", {}).get("multi_select", [])]
    tier_sel = props.get("Tier", {}).get("select")
    tier_val = tier_sel["name"] if tier_sel else "watch_later"
    composite = props.get("Composite Score", {}).get("number", 0) or 0
    overall = props.get("Overall Relevance", {}).get("number", 0) or 0
    why_relevant = _extract_rich_text(props.get("Why Relevant", {}))
    key_unknowns = _extract_rich_text(props.get("Key Unknowns", {}))
    suggested_action = _extract_rich_text(props.get("Suggested Action", {}))
    scored_at_str = props.get("Last Scored", {}).get("date", {}).get("start", "")
    scored_at = datetime.fromisoformat(scored_at_str) if scored_at_str else datetime.now(timezone.utc)

    trial = CandidateTrial(
        nct_id=nct_id,
        brief_title=title,
        status=status,
        phases=phases,
        url=f"https://clinicaltrials.gov/study/{nct_id}",
    )

    assessment = RelevanceAssessment(
        disease_relevance=0,
        disease_reasoning="",
        biomarker_relevance=0,
        biomarker_reasoning="",
        eligibility_fit=0,
        eligibility_reasoning="",
        timing_relevance=0,
        timing_reasoning="",
        practical_access=0,
        practical_reasoning="",
        overall_relevance=overall,
        key_unknowns=key_unknowns.split("; ") if key_unknowns else [],
        why_relevant=why_relevant,
        suggested_action=suggested_action,
    )

    return ScoredTrial(
        trial=trial,
        assessment=assessment,
        composite_score=composite,
        tier=Tier(tier_val),
        scored_at=scored_at,
    )
