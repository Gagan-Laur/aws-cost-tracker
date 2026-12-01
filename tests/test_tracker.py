"""Tests for AWS Cost Tracker — all run offline using demo data."""
from aws_cost_tracker.demo import generate_demo_data
from aws_cost_tracker.report import console_report, to_csv, to_html, to_json
from aws_cost_tracker.tracker import CostTracker, DailyCost


def test_demo_data_has_30_days():
    days = generate_demo_data(30)
    assert len(days) == 30
    assert all(d.total > 0 for d in days)
    assert days[0].by_service  # services are grouped


def test_summary_totals_match_daily_sum():
    days = generate_demo_data(14)
    summary = CostTracker(days=14, monthly_budget_usd=100).summarize(days)
    assert abs(summary.total - sum(d.total for d in days)) < 0.01
    assert abs(summary.average_daily - summary.total / 14) < 0.01
    assert summary.top_services
    assert summary.top_services[0].share_pct > 0


def test_budget_alert_fires_when_projected_exceeds_budget():
    days = [DailyCost(date="2026-12-01", total=5.0, by_service={"Amazon EC2": 5.0})]
    summary = CostTracker(days=1, monthly_budget_usd=10).summarize(days)
    assert any("Budget alert" in a for a in summary.alerts)


def test_spike_alert_fires():
    days = [DailyCost(date=f"2026-11-{i:02d}", total=1.0, by_service={"Amazon S3": 1.0}) for i in range(1, 10)]
    days.append(DailyCost(date="2026-11-10", total=10.0, by_service={"Amazon S3": 10.0}))
    summary = CostTracker(days=10, monthly_budget_usd=1000).summarize(days)
    assert any("spike" in a.lower() for a in summary.alerts)


def test_empty_data_is_handled():
    summary = CostTracker().summarize([])
    assert summary.total == 0.0
    assert summary.peak_day is None
    assert summary.alerts


def test_reports_contain_totals():
    summary = CostTracker(days=7, monthly_budget_usd=100).summarize(generate_demo_data(7))
    assert f"${summary.total:.2f}" in console_report(summary)
    assert "date,total_usd" in to_csv(summary)
    assert str(summary.total) in to_json(summary)
    assert "<html" in to_html(summary).lower()
    assert "Amazon Elastic Compute Cloud" in to_html(summary)


def test_invalid_days_rejected():
    try:
        CostTracker(days=0)
    except ValueError:
        pass
    else:
        raise AssertionError("days=0 should raise ValueError")
