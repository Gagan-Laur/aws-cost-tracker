#!/usr/bin/env python3
"""AWS Cost Tracker — CLI entry point.

Usage:
    python main.py --demo                        # no AWS credentials needed
    python main.py --days 30 --budget 25        # real AWS Cost Explorer data
    python main.py --demo --output report.html   # save an HTML report
    python main.py --demo --output report.csv    # or CSV / JSON by extension
"""
from __future__ import annotations

import argparse
import sys

from aws_cost_tracker.config import Settings, from_env
from aws_cost_tracker.demo import generate_demo_data
from aws_cost_tracker.report import console_report, to_csv, to_html, to_json
from aws_cost_tracker.tracker import CostTracker


def parse_args(argv: list[str] | None = None) -> Settings:
    env = from_env()
    parser = argparse.ArgumentParser(description="Track daily AWS spend by service.")
    parser.add_argument("--days", type=int, default=env.days, help="Days to look back (default: 30)")
    parser.add_argument("--budget", type=float, default=env.monthly_budget_usd,
                        dest="monthly_budget_usd", help="Monthly budget in USD (default: 10)")
    parser.add_argument("--region", default=env.region, help="AWS region (default: us-east-1)")
    parser.add_argument("--profile", default=env.profile, help="AWS CLI profile name")
    parser.add_argument("--demo", action="store_true", default=env.demo,
                        help="Use sample data instead of AWS (no credentials needed)")
    parser.add_argument("--output", default=env.output,
                        help="Save report to a file (.html, .csv or .json)")
    args = parser.parse_args(argv)
    return Settings(
        days=args.days, monthly_budget_usd=args.monthly_budget_usd,
        region=args.region, profile=args.profile, demo=args.demo, output=args.output,
    )


def main(argv: list[str] | None = None) -> int:
    settings = parse_args(argv)
    try:
        tracker = CostTracker(
            days=settings.days, monthly_budget_usd=settings.monthly_budget_usd,
            region=settings.region, profile=settings.profile,
        )
        days = generate_demo_data(settings.days) if settings.demo else tracker.fetch_from_aws()
        summary = tracker.summarize(days)
    except (ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(console_report(summary))

    if settings.output:
        text = (
            to_html(summary) if settings.output.endswith(".html")
            else to_csv(summary) if settings.output.endswith(".csv")
            else to_json(summary)
        )
        with open(settings.output, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"\nReport saved to {settings.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
