# AWS Cost Tracker (Python)

Track your daily AWS spend by service, get a projected monthly total, and
receive budget alerts — before the bill surprises you.

Built with **Python + boto3 + AWS Cost Explorer**. No servers, no database,
no extra AWS cost: it only reads Cost Explorer data.

> **Author:** Gagan Laur — Aspiring Cloud Engineer | AWS Certified | Java & GitHub | GLA University

## What it does

- Fetches daily cost from **AWS Cost Explorer**, grouped by service
  (`UnblendedCost`, daily granularity)
- Shows total, average daily spend, **projected monthly spend**, and peak day
- Lists the **top 5 services** by spend, with their share of the total
- Alerts you when:
  - projected monthly spend exceeds your budget, or
  - a single day costs more than **2× your daily average** (a spike), or
  - one service is **70%+ of total spend**
- Exports a report as **HTML, CSV, or JSON**
- Includes a **demo mode** (`--demo`) with realistic sample data, so you can
  try it without any AWS credentials

## Quick start

```bash
git clone https://github.com/Gagan-Laur/aws-cost-tracker.git
cd aws-cost-tracker
pip install -r requirements.txt

# Try it without AWS credentials:
python main.py --demo

# Save an HTML report:
python main.py --demo --output report.html

# Real AWS data (last 30 days, $25 monthly budget):
python main.py --days 30 --budget 25
```

## Real AWS setup

1. Configure credentials: `aws configure` (or set `AWS_ACCESS_KEY_ID` /
   `AWS_SECRET_ACCESS_KEY`).
2. The IAM user/role needs these permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": ["ce:GetCostAndUsage", "ce:GetCostForecast"],
    "Resource": "*"
  }]
}
```

3. Cost Explorer must be enabled in the account (it is free to enable;
   the API itself is part of the free tier for most accounts).

Environment variables work too:

```bash
export AWS_COST_BUDGET_USD=25
export AWS_COST_DAYS=30
export AWS_REGION=us-east-1
python main.py
```

## Example output

```
AWS Cost Tracker
========================================
Total (30 days):      $38.42
Average daily:           $1.28
Projected monthly:       $39.68
Peak day:                2026-11-17 ($3.84)

Top services:
  - Amazon Elastic Compute Cloud - Compute: $16.14 (42.0%)
  - Amazon Simple Storage Service: $6.92 (18.0%)
  - Amazon Relational Database Service: $6.15 (16.0%)

Alerts:
  ! Budget alert: projected monthly spend $39.68 exceeds your $10.00 budget.
  ! Cost spike: 2026-11-17 cost $3.84 — more than 2x your daily average ($1.28).
```

## Project structure

```
main.py                     # CLI entry point
aws_cost_tracker/
  tracker.py                # Cost Explorer fetch + summary + alerts
  report.py                 # console / CSV / JSON / HTML reports
  demo.py                   # realistic sample data (no AWS needed)
  config.py                 # CLI args + environment variables
tests/
  test_tracker.py           # offline tests (pytest)
.github/workflows/ci.yml    # CI: run tests on every push
```

## Tests

```bash
pip install pytest
python -m pytest -q
```

## How it works

```
AWS Cost Explorer API
        │  get_cost_and_usage (DAILY, GROUP BY SERVICE)
        ▼
CostTracker.fetch_from_aws()  →  list[DailyCost]
        │
        ▼
CostTracker.summarize()       →  total, average, projection,
                                 top services, alerts
        │
        ▼
report.py                     →  console / HTML / CSV / JSON
```

## Ideas to extend

- Send alerts to email / Slack when the budget is crossed
- Store history in DynamoDB and compare month-over-month
- Add a Lambda + EventBridge schedule to run it daily

## License

MIT — see [LICENSE](LICENSE).
