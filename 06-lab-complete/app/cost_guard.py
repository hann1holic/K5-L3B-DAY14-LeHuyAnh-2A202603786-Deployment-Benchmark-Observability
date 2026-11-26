from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException

from .config import settings
from .redis_client import r

# Store integers in Redis in units of $0.00000001 to avoid rounding on increments.
USD_PER_UNIT = Decimal("0.00000001")
INPUT_UNITS_PER_TOKEN = 15
OUTPUT_UNITS_PER_TOKEN = 60


def budget_windows(now: datetime) -> tuple:
    tomorrow = now.date() + timedelta(days=1)
    next_month = (now.date().replace(day=28) + timedelta(days=4)).replace(day=1)
    day_end = datetime.combine(tomorrow, datetime.min.time(), tzinfo=timezone.utc)
    month_end = datetime.combine(next_month, datetime.min.time(), tzinfo=timezone.utc)
    return (
        (f"day14:cost:day:{now:%Y-%m-%d}", settings.daily_budget_usd, day_end),
        (f"day14:cost:month:{now:%Y-%m}", settings.monthly_budget_usd, month_end),
    )


def check_budget(now: datetime) -> None:
    windows = budget_windows(now)
    totals = r.mget([key for key, _, _ in windows])
    for total, (_, limit, _) in zip(totals, windows):
        if Decimal(total or "0") * USD_PER_UNIT >= limit:
            raise HTTPException(status_code=402, detail="LLM budget exhausted")


def record_cost(input_tokens: int, output_tokens: int, now: datetime) -> float:
    cost = input_tokens * INPUT_UNITS_PER_TOKEN + output_tokens * OUTPUT_UNITS_PER_TOKEN
    with r.pipeline(transaction=True) as pipe:
        for key, _, end in budget_windows(now):
            pipe.incrby(key, cost)
            pipe.expireat(key, end)
        pipe.execute()
    return float(cost * USD_PER_UNIT)
