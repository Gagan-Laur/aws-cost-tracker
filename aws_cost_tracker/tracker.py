"""
Core logic for AWS Cost Tracker.

Uses the AWS Cost Explorer API (boto3) to fetch daily spend grouped by
service. All AWS calls are isolated in ``fetch_from_aws`` so the rest of
the code — summaries, alerts, reports — can be tested without credentials
using :mod:`aws_cost_tracker.demo`.
"""
from __future__ import annotations

import calendar
import datetime as dt
from dataclasses import dataclass, field


@dataclass
class DailyCost:
    date: str  # YYYY-MM-DD
    total: float
    by_service: dict[str, float] = field(default_factory=dict)


@dataclass
class ServiceCost:
    service: str
    total: float
    share_pct: float = 0.0


@dataclass
class CostSummary:
    days: list[DailyCost]
    total: float
    average_daily: float
    projected_monthly: float
    top_services: list[ServiceCost]
    peak_day: DailyCost | None
    alerts: list[str]

    def to_dict(self) -> dict:
        return {
            "total": round(self.total, 2),
            "average_daily": round(self.average_daily, 2),
            "projected_monthly": round(self.projected_monthly, 2),
            "peak_day": (
                {"date": self.peak_day.date, "total": round(self.peak_day.total, 2)}
                if self.peak_day
                else None
            ),
            "top_services": [
                {
                    "service": s.service,
                    "total": round(s.total, 2),
                    "share_pct": round(s.share_pct, 1),
                }
                for s in self.top_services
            ],
            "alerts": self.alerts,
            "daily": [
                {
                    "date": d.date,
                    "total": round(d.total, 2),
                    "by_service": {k: round(v, 2) for k, v in d.by_service.items()},
                }
                for d in self.days
            ],
        }


class CostTracker:
    """Fetch AWS costs and turn them into a summary with budget alerts."""

    def __init__(
        self,
        days: int = 30,
        monthly_budget_usd: float = 10.0,
        region: str = "us-east-1",
        profile: str | None = None,
    ) -> None:
        if days < 1 or days > 365:
            raise ValueError("days must be between 1 and 365")
        if monthly_budget_usd <= 0:
            raise ValueError("monthly_budget_usd must be positive")
        self.days = days
        self.monthly_budget_usd = monthly_budget_usd
        self.region = region
        self.profile = profile

    # -- AWS -------------------------------------------------------------
    def fetch_from_aws(self) -> list[DailyCost]:
        """Fetch daily cost by service from Cost Explorer.

        Raises a friendly RuntimeError when credentials are missing, the
        Cost Explorer API is not enabled, or access is denied — instead of
        leaking a raw boto3 traceback to the user.
        """
        try:
            import boto3
            from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "boto3 is not installed. Run: pip install -r requirements.txt"
            ) from exc

        end = dt.date.today()
        start = end - dt.timedelta(days=self.days)
        try:
            session = boto3.Session(profile_name=self.profile, region_name=self.region)
            client = session.client("ce")
            response = client.get_cost_and_usage(
                TimePeriod={"Start": start.isoformat(), "End": end.isoformat()},
                Granularity="DAILY",
                Metrics=["UnblendedCost"],
                GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
            )
        except NoCredentialsError as exc:
            raise RuntimeError(
                "No AWS credentials found. Run `aws configure`, set "
                "AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY, or use --demo."
            ) from exc
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in {"AccessDeniedException", "UnauthorizedException"}:
                raise RuntimeError(
                    "Cost Explorer access denied. The IAM user/role needs "
                    "ce:GetCostAndUsage (and ce:GetCostForecast for forecasts)."
                ) from exc
            raise RuntimeError(f"AWS Cost Explorer error ({code}): {exc}") from exc
        except BotoCoreError as exc:
            raise RuntimeError(f"Could not reach AWS: {exc}") from exc

        return self._parse_response(response)

    @staticmethod
    def _parse_response(response: dict) -> list[DailyCost]:
        days: list[DailyCost] = []
        for period in response.get("ResultsByTime", []):
            start = period["TimePeriod"]["Start"]
            by_service: dict[str, float] = {}
            for group in period.get("Groups", []):
                service = group["Keys"][0]
                amount = float(group["Metrics"]["UnblendedCost"]["Amount"])
                if amount:
                    by_service[service] = round(amount, 4)
            days.append(
                DailyCost(date=start, total=round(sum(by_service.values()), 4), by_service=by_service)
            )
        return days

    def fetch_forecast(self) -> float | None:
        """Best-effort next-month forecast. Returns None if unavailable."""
        try:
            import boto3
            from botocore.exceptions import BotoCoreError, ClientError
        except ImportError:
            return None
        end = dt.date.today()
        start = end + dt.timedelta(days=1)
        forecast_end = dt.date(end.year, end.month, 1) + dt.timedelta(days=32)
        forecast_end = forecast_end.replace(day=1)
        try:
            session = boto3.Session(profile_name=self.profile, region_name=self.region)
            client = session.client("ce")
            response = client.get_cost_forecast(
                TimePeriod={"Start": start.isoformat(), "End": forecast_end.isoformat()},
                Metric="UNBLENDED_COST",
                Granularity="MONTHLY",
            )
            return round(float(response["Total"]["Amount"]), 2)
        except (BotoCoreError, ClientError, KeyError, ValueError):
            return None

    # -- Summary / alerts -------------------------------------------------
    def summarize(self, days: list[DailyCost]) -> CostSummary:
        if not days:
            return CostSummary(
                days=[], total=0.0, average_daily=0.0, projected_monthly=0.0,
                top_services=[], peak_day=None, alerts=["No cost data found for this period."],
            )

        total = sum(d.total for d in days)
        average_daily = total / len(days)

        today = dt.date.today()
        days_in_month = calendar.monthrange(today.year, today.month)[1]
        projected_monthly = average_daily * days_in_month

        by_service: dict[str, float] = {}
        for day in days:
            for service, amount in day.by_service.items():
                by_service[service] = by_service.get(service, 0.0) + amount
        top_services = [
            ServiceCost(service=s, total=round(a, 2), share_pct=round(a / total * 100, 1) if total else 0.0)
            for s, a in sorted(by_service.items(), key=lambda kv: kv[1], reverse=True)[:5]
        ]

        peak_day = max(days, key=lambda d: d.total)

        alerts: list[str] = []
        if projected_monthly > self.monthly_budget_usd:
            alerts.append(
                f"Budget alert: projected monthly spend ${projected_monthly:.2f} "
                f"exceeds your ${self.monthly_budget_usd:.2f} budget."
            )
        if peak_day.total > average_daily * 2 and average_daily > 0:
            alerts.append(
                f"Cost spike: {peak_day.date} cost ${peak_day.total:.2f} — "
                f"more than 2x your daily average (${average_daily:.2f})."
            )
        if top_services and top_services[0].share_pct >= 70:
            alerts.append(
                f"Concentration: {top_services[0].service} is "
                f"{top_services[0].share_pct:.0f}% of your total spend."
            )
        if not alerts:
            alerts.append(
                f"On track: projected monthly spend ${projected_monthly:.2f} "
                f"is within your ${self.monthly_budget_usd:.2f} budget."
            )
        return CostSummary(
            days=days, total=round(total, 2), average_daily=round(average_daily, 2),
            projected_monthly=round(projected_monthly, 2), top_services=top_services,
            peak_day=peak_day, alerts=alerts,
        )
