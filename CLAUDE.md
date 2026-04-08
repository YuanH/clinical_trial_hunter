# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Clinical Trial Hunter — a CLI tool that searches ClinicalTrials.gov for relevant clinical trials (focused on leiomyosarcoma), scores them using AI (Claude via pydantic_ai), and persists ranked results to Notion with Discord notifications.

## Setup & Development

```bash
# This is a git worktree. The bare repo is at ../clinical_trial_hunter.git
uv venv --python 3.14
source .venv/bin/activate
uv pip install -e "."
```

Copy `.env.example` to `.env` and fill in API keys before running.

## CLI Commands

```bash
trial-hunter run              # Full pipeline: search → score → Notion → Discord
trial-hunter run --dry-run    # Search and score only, skip Notion/Discord
trial-hunter status           # Show latest top trials from Notion
trial-hunter setup-notion     # Create Notion databases, outputs DB IDs for .env
```

## Architecture

The app runs an 11-step pipeline (`pipeline.py`) orchestrated as a single async function:

1. **Patient profile** loaded from `config/patient.yaml` via pydantic model
2. **Query generation** — deterministic expansion from diagnosis + molecular markers (`ctgov.py:build_queries`)
3. **ClinicalTrials.gov API v2** fetch + normalization into `CandidateTrial` models (`ctgov.py`)
4. **Pre-filter** — keyword-based sarcoma relevance check, drops pediatric-only trials (`pipeline.py:_pre_filter`)
5. **AI scoring** — pydantic_ai `Agent` with `PatientProfile` as deps, returns structured `RelevanceAssessment` per trial (`scorer.py`). Agent is lazily initialized to avoid requiring API key at import time.
6. **Deterministic adjustments** — location/institution/phase/status bonuses on top of AI score (`pipeline.py:_compute_composite_score`)
7. **Tier assignment** — ≥70 actionable_now, ≥50 relevant_soon, <50 watch_later
8. **Diff** — compares current top trials against previous Notion run (`diff.py`)
9. **Notion persistence** — writes to 3 databases: Trial Results, Run History, Change Log (`notion_store.py`)
10. **Discord webhook** — sends embed with ranked trials and changes (`discord_notify.py`)

### Key Design Decisions

- **Scorer agent is lazily created** (`scorer.py:_get_agent`) so imports don't fail without `ANTHROPIC_API_KEY`
- **Patient profile lives in YAML** (`config/patient.yaml`), not Notion — it changes rarely and is version-controllable
- **Trials scored sequentially**, not batched — structured output requires one agent call per trial
- **All data models in one file** (`models.py`) — `PatientProfile`, `CandidateTrial`, `RelevanceAssessment`, `ScoredTrial`, `RunRecord`, `TrialChange`, `Tier`
- **Settings via pydantic-settings** (`config.py`) reading from `.env`

### External Dependencies

- **ClinicalTrials.gov API v2**: `https://clinicaltrials.gov/api/v2/studies` — no auth, ~50 req/min rate limit
- **Anthropic Claude API**: via pydantic_ai with `anthropic:claude-sonnet-4-6` model
- **Notion API**: via `notion-client` SDK — requires integration token with page access
- **Discord**: webhook POST via httpx — no bot token needed
