from __future__ import annotations

import asyncio
import sys

from dotenv import load_dotenv

load_dotenv()

import typer

from trial_hunter.config import Settings
from trial_hunter.models import Tier

app = typer.Typer(help="Clinical Trial Hunter — find and rank relevant trials")


TIER_EMOJI = {
    Tier.ACTIONABLE_NOW: "\U0001f7e2",
    Tier.RELEVANT_SOON: "\U0001f7e1",
    Tier.WATCH_LATER: "\U0001f535",
}


@app.command()
def run(dry_run: bool = typer.Option(False, "--dry-run", help="Skip Notion/Discord, print results only")) -> None:
    """Execute the full trial hunting pipeline."""
    asyncio.run(_run_async(dry_run))


async def _run_async(dry_run: bool) -> None:
    from trial_hunter.pipeline import run_pipeline

    settings = Settings()

    # Load previous run from Notion if not dry-run
    previous_run = None
    if not dry_run and settings.notion_trials_db_id:
        from trial_hunter.notion_store import create_notion_client, load_latest_run

        notion = create_notion_client(settings.notion_token)
        try:
            previous_run = load_latest_run(
                notion, settings.notion_runs_db_id, settings.notion_trials_db_id
            )
        except Exception:
            typer.echo("Could not load previous run from Notion (first run?). Continuing...")
            previous_run = None

    typer.echo("Running trial hunter pipeline...")
    try:
        record = await run_pipeline(settings, previous_run)
    except Exception as e:
        typer.echo(f"Pipeline failed: {e}", err=True)
        if not dry_run and settings.discord_webhook_url:
            from trial_hunter.discord_notify import send_error_notification
            await send_error_notification(settings.discord_webhook_url, e)
        raise typer.Exit(1)

    # Print results
    typer.echo(
        f"\nFound {record.candidates_found} candidates, "
        f"{record.candidates_after_filter} after filter, "
        f"top {len(record.top_trials)} scored.\n"
    )

    for i, t in enumerate(record.top_trials, 1):
        emoji = TIER_EMOJI[t.tier]
        locations_str = "; ".join(
            f"{loc.facility or '?'} ({loc.city}, {loc.state})"
            for loc in t.trial.locations[:5]
        ) or "Not listed"
        typer.echo(
            f"{emoji} {i}. [{t.trial.nct_id}] {t.trial.brief_title[:70]}\n"
            f"   Score: {t.composite_score:.0f} | Tier: {t.tier.value} | "
            f"Phase: {', '.join(t.trial.phases) or 'N/A'}\n"
            f"   Link: {t.trial.url}\n"
            f"   Locations: {locations_str}\n"
            f"   Why: {t.assessment.why_relevant}\n"
            f"   Action: {t.assessment.suggested_action}\n"
        )

    if record.changes:
        typer.echo("Changes since last run:")
        for c in record.changes:
            typer.echo(f"  [{c.change_type}] {c.detail}")
    typer.echo("")

    if dry_run:
        typer.echo("Dry run — skipping Notion and Discord.")
        return

    # Step 10: Persist to Notion
    if settings.notion_trials_db_id:
        from trial_hunter.notion_store import create_notion_client, save_run

        typer.echo("Saving to Notion...")
        notion = create_notion_client(settings.notion_token)
        save_run(
            notion,
            settings.notion_runs_db_id,
            settings.notion_changes_db_id,
            settings.notion_trials_db_id,
            record,
        )
        typer.echo("Saved.")
    else:
        typer.echo("Notion DB IDs not configured — skipping persistence.")

    # Step 11: Discord notification
    if settings.discord_webhook_url:
        from trial_hunter.discord_notify import send_run_notification

        typer.echo("Sending Discord notification...")
        await send_run_notification(settings.discord_webhook_url, record)
        typer.echo("Sent.")
    else:
        typer.echo("Discord webhook not configured — skipping notification.")


@app.command()
def status() -> None:
    """Show the current top trials from the latest Notion run."""
    settings = Settings()
    if not settings.notion_trials_db_id:
        typer.echo("Notion DB IDs not configured. Run 'trial-hunter setup-notion' first.")
        raise typer.Exit(1)

    from trial_hunter.notion_store import create_notion_client, load_latest_run

    notion = create_notion_client(settings.notion_token)
    latest = load_latest_run(notion, settings.notion_runs_db_id, settings.notion_trials_db_id)

    if not latest:
        typer.echo("No previous runs found.")
        return

    typer.echo(f"Latest run: {latest.run_id} at {latest.run_at.isoformat()}")
    typer.echo(
        f"Candidates: {latest.candidates_found} found, "
        f"{latest.candidates_after_filter} after filter\n"
    )

    for i, t in enumerate(latest.top_trials, 1):
        emoji = TIER_EMOJI.get(t.tier, "")
        typer.echo(
            f"{emoji} {i}. [{t.trial.nct_id}] {t.trial.brief_title[:70]}\n"
            f"   Score: {t.composite_score:.0f} | Tier: {t.tier.value}\n"
            f"   Link: {t.trial.url}\n"
            f"   Why: {t.assessment.why_relevant}\n"
        )


@app.command(name="setup-notion")
def setup_notion() -> None:
    """Create the three Notion databases under the configured parent page."""
    settings = Settings()
    if not settings.notion_parent_page_id:
        typer.echo("Set NOTION_PARENT_PAGE_ID in .env first.")
        raise typer.Exit(1)

    from trial_hunter.notion_store import create_notion_client, setup_databases

    notion = create_notion_client(settings.notion_token)
    db_ids = setup_databases(notion, settings.notion_parent_page_id)

    typer.echo("Notion databases created. Add these to your .env:\n")
    typer.echo(f'NOTION_TRIALS_DB_ID="{db_ids["trials"]}"')
    typer.echo(f'NOTION_RUNS_DB_ID="{db_ids["runs"]}"')
    typer.echo(f'NOTION_CHANGES_DB_ID="{db_ids["changes"]}"')


if __name__ == "__main__":
    app()
