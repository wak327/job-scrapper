from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone


def parse_relative_date(raw: str | None) -> datetime | None:
    if not raw:
        return None

    value = raw.strip().lower()
    now = datetime.now(timezone.utc)

    if value in {"just posted", "today", "now"}:
        return now

    if value in {"yesterday", "1 day ago"}:
        return now - timedelta(days=1)

    match = re.search(r"(\d+)\s+(minute|hour|day|week|month|year)s?\s+ago", value)
    if not match:
        return None

    amount = int(match.group(1))
    unit = match.group(2)
    if unit == "minute":
        return now - timedelta(minutes=amount)
    if unit == "hour":
        return now - timedelta(hours=amount)
    if unit == "day":
        return now - timedelta(days=amount)
    if unit == "week":
        return now - timedelta(weeks=amount)
    if unit == "month":
        return now - timedelta(days=amount * 30)
    if unit == "year":
        return now - timedelta(days=amount * 365)

    return None
