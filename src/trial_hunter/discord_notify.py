from __future__ import annotations

import traceback

import httpx

from trial_hunter.models import RunRecord, Tier

TIER_EMOJI = {
    Tier.ACTIONABLE_NOW: "\U0001f7e2",  # green circle
    Tier.RELEVANT_SOON: "\U0001f7e1",   # yellow circle
    Tier.WATCH_LATER: "\U0001f535",      # blue circle
}

TIER_LABELS = {
    Tier.ACTIONABLE_NOW: "ACTIONABLE NOW",
    Tier.RELEVANT_SOON: "RELEVANT SOON",
    Tier.WATCH_LATER: "WATCH LATER",
}


def _build_embed(run: RunRecord) -> dict:
    """Build a Discord embed payload from a RunRecord."""
    # Group trials by tier
    by_tier: dict[Tier, list] = {}
    for t in run.top_trials:
        by_tier.setdefault(t.tier, []).append(t)

    # Build the trials section
    lines: list[str] = []
    rank = 1
    for tier in [Tier.ACTIONABLE_NOW, Tier.RELEVANT_SOON, Tier.WATCH_LATER]:
        trials = by_tier.get(tier, [])
        if not trials:
            continue
        emoji = TIER_EMOJI[tier]
        lines.append(f"\n{emoji} **{TIER_LABELS[tier]}**")
        for t in trials:
            phase_str = "/".join(t.trial.phases) if t.trial.phases else "N/A"
            lines.append(
                f"  {rank}. [{t.trial.nct_id}]({t.trial.url}) "
                f"{phase_str} — {t.trial.brief_title[:80]} "
                f"(Score: {t.composite_score:.0f})"
            )
            rank += 1

    # Changes summary
    new_count = sum(1 for c in run.changes if c.change_type == "new")
    upgraded_count = sum(1 for c in run.changes if c.change_type == "upgraded")
    removed_count = sum(1 for c in run.changes if c.change_type == "removed")
    changes_line = f"\U0001f4cb Changes: {new_count} new, {upgraded_count} upgraded, {removed_count} removed"

    description = (
        f"\U0001f4ca Found {run.candidates_found} candidates "
        f"\u2192 {run.candidates_after_filter} after filter "
        f"\u2192 Top {len(run.top_trials)} scored\n"
        + "\n".join(lines)
        + f"\n\n{changes_line}"
    )

    return {
        "embeds": [
            {
                "title": "\U0001f52c Clinical Trial Hunter \u2014 Run Complete",
                "description": description,
                "color": 0x2ECC71,  # green
                "timestamp": run.run_at.isoformat(),
                "footer": {"text": f"Run ID: {run.run_id[:8]}"},
            }
        ]
    }


def _build_error_embed(error: Exception) -> dict:
    """Build a Discord embed for an error."""
    tb = traceback.format_exception(type(error), error, error.__traceback__)
    tb_str = "".join(tb)[-1500:]  # keep under Discord limits

    return {
        "embeds": [
            {
                "title": "\u274c Clinical Trial Hunter \u2014 Run Failed",
                "description": f"```\n{tb_str}\n```",
                "color": 0xE74C3C,  # red
            }
        ]
    }


async def send_run_notification(webhook_url: str, run: RunRecord) -> None:
    """Send a run summary to Discord."""
    payload = _build_embed(run)
    async with httpx.AsyncClient() as client:
        resp = await client.post(webhook_url, json=payload)
        resp.raise_for_status()


async def send_error_notification(webhook_url: str, error: Exception) -> None:
    """Send an error notification to Discord."""
    payload = _build_error_embed(error)
    async with httpx.AsyncClient() as client:
        resp = await client.post(webhook_url, json=payload)
        resp.raise_for_status()
