# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Clinical Trial Hunter — a CLI tool that searches ClinicalTrials.gov for relevant clinical trials (focused on leiomyosarcoma), scores them using AI (Claude via pydantic_ai), and persists ranked results to Notion with Discord notifications.

## Repo Structure

This directory is a git worktree. The bare repo is at `../clinical_trial_hunter.git`. Other worktrees (branches) appear as sibling directories (e.g. `../master/`).

## Setup & Development

```bash
uv venv --python 3.14
source .venv/bin/activate
uv pip install -e "."
```

Copy `.env.example` to `.env` and fill in API keys. **All CLI commands and scripts that load settings must be run from this directory** — `pydantic-settings` resolves `env_file: ".env"` relative to CWD.

## CLI Commands

```bash
trial-hunter run              # Full pipeline: search → score → Notion → Discord
trial-hunter run --dry-run    # Search and score only, skip Notion/Discord
trial-hunter status           # Show latest top trials from Notion
trial-hunter setup-notion     # Create Notion databases, outputs DB IDs for .env
```

## Architecture

The app runs an 11-step pipeline (`pipeline.py`) orchestrated as a single async function:

1. **Patient profile** loaded from `config/patient.yaml` via pydantic model (`PatientProfile`)
2. **Query generation** — deterministic expansion from diagnosis + molecular markers (`ctgov.py:build_queries`)
3. **ClinicalTrials.gov API v2** fetch + normalization into `CandidateTrial` models (`ctgov.py:search_trials`, `_normalize_study`)
4. **Pre-filter** — keyword-based sarcoma relevance check, drops pediatric-only trials (`pipeline.py:_pre_filter`)
5. **AI scoring** — pydantic_ai `Agent` with `PatientProfile` as deps, returns structured `RelevanceAssessment` per trial (`scorer.py`). Agent is lazily initialized to avoid requiring API key at import time.
6. **Deterministic adjustments** — location/institution/phase/status bonuses on top of AI score (`pipeline.py:_compute_composite_score`). Base: `overall_relevance * 10`, capped at 100.
7. **Tier assignment** — ≥70 actionable_now, ≥50 relevant_soon, <50 watch_later (`pipeline.py:_assign_tier`)
8. **Diff** — compares current top trials against previous Notion run (`diff.py:compute_changes`)
9. **Notion persistence** — writes to 3 databases: Trial Results, Run History, Change Log (`notion_store.py:save_run`)
10. **Discord webhook** — sends embed with ranked trials and changes (`discord_notify.py`)

### Key Design Decisions

- **Scorer agent is lazily created** (`scorer.py:_get_agent`) so imports don't fail without an API key set
- **`SCORER_MODEL` in `.env`** controls which AI model is used (e.g. `anthropic:claude-sonnet-4-6`, `openai:gpt-4o`). The env var must be set; pydantic-settings won't fall back to the field default if the `.env` file exists but omits the key.
- **Patient profile lives in YAML** (`config/patient.yaml`) — it changes rarely and is version-controllable
- **Trials scored sequentially**, not batched — structured output requires one agent call per trial
- **All data models in one file** (`models.py`) — `PatientProfile`, `CandidateTrial`, `RelevanceAssessment`, `ScoredTrial`, `RunRecord`, `TrialChange`, `Tier`
- **`cli.py` calls `load_dotenv()`** at import time, before Settings is instantiated — this is why env vars are available when using the CLI but not when importing modules directly in a script (use `Settings()` with CWD set correctly instead)
- **Notion read path** (`load_latest_run`) uses `client.data_sources.query`, not `client.databases.query` — these are different API surfaces in the `notion-client` SDK

### External Dependencies

- **ClinicalTrials.gov API v2**: `https://clinicaltrials.gov/api/v2/studies` — no auth, ~50 req/min rate limit
- **Anthropic / OpenAI**: via pydantic_ai — model string in `SCORER_MODEL` determines which provider is used
- **Notion API**: via `notion-client` SDK — requires integration token with access to the parent page
- **Discord**: webhook POST via httpx — no bot token needed
