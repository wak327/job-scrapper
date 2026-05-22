from __future__ import annotations

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from models.scraper.db import JobRecord
from models.scraper.job import Job


FUZZY_TITLE_THRESHOLD = 88


def exact_duplicate_exists(job: Job, session: Session) -> bool:
    return session.get(JobRecord, job.id) is not None


def is_duplicate(job: Job, session: Session) -> bool:
    if exact_duplicate_exists(job, session):
        return True

    existing_jobs = session.scalars(
        select(JobRecord).where(JobRecord.company == job.company)
    ).all()

    return any(
        fuzz.token_sort_ratio(job.title, existing.title) >= FUZZY_TITLE_THRESHOLD
        for existing in existing_jobs
    )
