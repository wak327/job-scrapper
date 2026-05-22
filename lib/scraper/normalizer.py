from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256

from lib.util.date_parser import parse_relative_date
from models.scraper.job import Job, RawJob


def _clean(value: str | None) -> str:
    return " ".join((value or "").strip().lower().split())


def normalize(raw: RawJob) -> Job:
    title = _clean(raw.title)
    company = _clean(raw.company)
    location = _clean(raw.location)
    job_id = sha256(f"{title}|{company}|{location}".encode()).hexdigest()

    return Job(
        id=job_id,
        source=raw.source,
        title=title,
        company=company,
        location=location,
        url=(raw.url or "").strip(),
        salary=(raw.salary or None),
        description=(raw.description or None),
        posted_at=parse_relative_date(raw.posted_at_raw),
        scraped_at=datetime.now(timezone.utc),
        is_duplicate=False,
    )
