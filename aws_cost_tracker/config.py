"""Configuration: CLI args win, then environment variables, then defaults."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class Settings:
    days: int = 30
    monthly_budget_usd: float = 10.0
    region: str = "us-east-1"
    profile: str | None = None
    demo: bool = False
    output: str | None = None  # e.g. report.html / report.csv / report.json


def from_env() -> Settings:
    return Settings(
        days=int(os.getenv("AWS_COST_DAYS", "30")),
        monthly_budget_usd=float(os.getenv("AWS_COST_BUDGET_USD", "10")),
        region=os.getenv("AWS_REGION", "us-east-1"),
        profile=os.getenv("AWS_PROFILE") or None,
        demo=os.getenv("AWS_COST_DEMO", "").lower() in {"1", "true", "yes"},
    )
