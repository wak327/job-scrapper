from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class RawJob:
    """Unprocessed job data returned by a source scraper."""

    source: str
    title: str
    company: str
    location: str
    url: str
    salary: str | None = None
    posted_at_raw: str | None = None
    description: str | None = None


@dataclass(slots=True)
class Job:
    """Normalized job record ready for persistence."""

    id: str
    source: str
    title: str
    company: str
    location: str
    url: str
    salary: str | None
    description: str | None
    posted_at: datetime | None
    scraped_at: datetime
    is_duplicate: bool = False
