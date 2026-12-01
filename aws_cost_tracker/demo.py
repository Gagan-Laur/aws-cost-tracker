"""Realistic sample data so the tracker runs without AWS credentials.

``python main.py --demo`` uses this. It is also used by the test suite.
"""
from __future__ import annotations

import datetime as dt
import random

from .tracker import DailyCost

_SERVICES = {
    "Amazon Elastic Compute Cloud - Compute": 0.42,
    "Amazon Simple Storage Service": 0.18,
    "Amazon Relational Database Service": 0.16,
    "AWS Lambda": 0.09,
    "Amazon CloudFront": 0.07,
    "Amazon DynamoDB": 0.05,
    "Amazon CloudWatch": 0.03,
}


def generate_demo_data(days: int = 30, seed: int = 42) -> list[DailyCost]:
    rng = random.Random(seed)
    end = dt.date.today()
    result: list[DailyCost] = []
    for i in range(days, 0, -1):
        date = end - dt.timedelta(days=i)
        # Weekday traffic is higher; one spike day in the middle.
        base = 1.6 if date.weekday() < 5 else 0.9
        if i == days // 2:
            base *= 2.4  # a realistic one-off spike
        by_service: dict[str, float] = {}
        for service, share in _SERVICES.items():
            by_service[service] = round(base * share * rng.uniform(0.85, 1.15), 4)
        result.append(
            DailyCost(date=date.isoformat(), total=round(sum(by_service.values()), 4), by_service=by_service)
        )
    return result
