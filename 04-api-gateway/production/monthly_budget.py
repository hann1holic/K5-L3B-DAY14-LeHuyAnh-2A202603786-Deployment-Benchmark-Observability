import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_CEILING

from redis import Redis

BUDGET_UNITS = 10_000_000
UNITS_PER_USD = 1_000_000

RESERVE = """
local spent = tonumber(redis.call('GET', KEYS[1]) or '0')
local estimate = tonumber(ARGV[1])
if spent + estimate > tonumber(ARGV[2]) then
    return 0
end
redis.call('INCRBY', KEYS[1], estimate)
redis.call('EXPIREAT', KEYS[1], ARGV[3])
return 1
"""


class MonthlyCostGuard:
    def __init__(self, redis: Redis):
        self.reserve = redis.register_script(RESERVE)

    def check_budget(self, user_id: str, estimated_cost: float) -> bool:
        """Reserve a user's estimated request cost within their $10 UTC monthly budget."""
        amount = Decimal(str(estimated_cost))
        if not amount.is_finite() or amount < 0:
            raise ValueError("Estimated cost must be finite and non-negative")
        units = int((amount * UNITS_PER_USD).to_integral_value(rounding=ROUND_CEILING))
        if units > BUDGET_UNITS:
            return False

        now = datetime.now(timezone.utc)
        next_month = (now.replace(day=28) + timedelta(days=4)).replace(
            day=1, hour=0, minute=0, second=0, microsecond=0,
        )
        key = f"day14:gateway:budget:{now:%Y-%m}:{user_id}"
        return bool(self.reserve(keys=[key], args=[units, BUDGET_UNITS, int(next_month.timestamp())]))


redis_url = os.getenv("REDIS_URL")
monthly_cost_guard = (
    MonthlyCostGuard(Redis.from_url(redis_url, socket_timeout=1, socket_connect_timeout=1))
    if redis_url else None
)
