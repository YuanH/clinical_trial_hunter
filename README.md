# Clinical Trial Hunter

Searches ClinicalTrials.gov for relevant clinical trials, scores them using AI, and persists ranked results to Notion with Discord notifications. Built for leiomyosarcoma but configurable for any diagnosis via `config/patient.yaml`.

## Setup

```bash
uv venv --python 3.14
source .venv/bin/activate
uv pip install -e "."
cp .env.example .env
# Fill in API keys in .env
```

## Usage

```bash
trial-hunter run              # Full pipeline: search → score → Notion → Discord
trial-hunter run --dry-run    # Search and score only, no persistence
trial-hunter status           # Show latest top trials from Notion
trial-hunter setup-notion     # Create Notion databases (first-time setup)
```

## Configuration

**Patient profile** — edit `config/patient.yaml` to set diagnosis, molecular findings, location preferences, and institution preferences.

**`.env` keys:**

| Key | Description |
|-----|-------------|
| `SCORER_MODEL` | AI model string, e.g. `anthropic:claude-sonnet-4-6` or `openai:gpt-4o` |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | API key matching the scorer model |
| `NOTION_TOKEN` | Notion integration token |
| `NOTION_PARENT_PAGE_ID` | Page ID to create databases under (first-time setup) |
| `NOTION_TRIALS_DB_ID` | Output of `setup-notion` |
| `NOTION_RUNS_DB_ID` | Output of `setup-notion` |
| `NOTION_CHANGES_DB_ID` | Output of `setup-notion` |
| `DISCORD_WEBHOOK_URL` | Discord webhook for run notifications (optional) |

## How It Works

1. Generates search queries from the patient's diagnosis and molecular markers
2. Fetches candidates from the ClinicalTrials.gov API v2
3. Filters out irrelevant and pediatric-only trials
4. Scores each trial with an AI agent across 5 dimensions (disease relevance, biomarker match, eligibility fit, timing, practical access)
5. Applies deterministic bonuses for location, institution, phase, and recruiting status
6. Assigns tiers: **actionable_now** (≥70), **relevant_soon** (≥50), **watch_later** (<50)
7. Diffs against the previous run and saves results to Notion + Discord
