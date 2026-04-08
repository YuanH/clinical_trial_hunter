from __future__ import annotations

from trial_hunter.models import ScoredTrial, TrialChange


def compute_changes(
    current: list[ScoredTrial],
    previous: list[ScoredTrial] | None,
) -> list[TrialChange]:
    if previous is None:
        return [
            TrialChange(
                nct_id=t.trial.nct_id,
                change_type="new",
                detail=f"New: {t.trial.brief_title}",
            )
            for t in current
        ]

    prev_map = {t.trial.nct_id: t for t in previous}
    curr_map = {t.trial.nct_id: t for t in current}
    changes: list[TrialChange] = []

    tier_rank = {"actionable_now": 0, "relevant_soon": 1, "watch_later": 2}

    for nct_id, trial in curr_map.items():
        if nct_id not in prev_map:
            changes.append(
                TrialChange(
                    nct_id=nct_id,
                    change_type="new",
                    detail=f"New: {trial.trial.brief_title}",
                )
            )
        else:
            prev_trial = prev_map[nct_id]
            curr_rank = tier_rank[trial.tier.value]
            prev_rank = tier_rank[prev_trial.tier.value]
            if curr_rank < prev_rank:
                changes.append(
                    TrialChange(
                        nct_id=nct_id,
                        change_type="upgraded",
                        detail=f"Upgraded from {prev_trial.tier.value} to {trial.tier.value}: {trial.trial.brief_title}",
                    )
                )
            elif curr_rank > prev_rank:
                changes.append(
                    TrialChange(
                        nct_id=nct_id,
                        change_type="downgraded",
                        detail=f"Downgraded from {prev_trial.tier.value} to {trial.tier.value}: {trial.trial.brief_title}",
                    )
                )
            if trial.trial.status != prev_trial.trial.status:
                changes.append(
                    TrialChange(
                        nct_id=nct_id,
                        change_type="status_changed",
                        detail=f"Status changed from {prev_trial.trial.status} to {trial.trial.status}: {trial.trial.brief_title}",
                    )
                )

    for nct_id, prev_trial in prev_map.items():
        if nct_id not in curr_map:
            changes.append(
                TrialChange(
                    nct_id=nct_id,
                    change_type="removed",
                    detail=f"Removed: {prev_trial.trial.brief_title}",
                )
            )

    return changes
