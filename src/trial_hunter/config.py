from __future__ import annotations

from pathlib import Path

import yaml
from pydantic_settings import BaseSettings

from trial_hunter.models import PatientProfile


class Settings(BaseSettings):
    scorer_model: str = "anthropic:claude-sonnet-4-6"
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    notion_token: str = ""
    notion_parent_page_id: str = ""
    notion_trials_db_id: str = ""
    notion_runs_db_id: str = ""
    notion_changes_db_id: str = ""
    discord_webhook_url: str = ""
    patient_config_path: str = "config/patient.yaml"
    max_candidates_to_score: int = 30
    top_n: int = 5

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


def load_patient_profile(path: str | Path) -> PatientProfile:
    path = Path(path)
    with open(path) as f:
        data = yaml.safe_load(f)
    return PatientProfile.model_validate(data)
