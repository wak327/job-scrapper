from __future__ import annotations

import argparse
import asyncio
from dataclasses import asdict

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.scraper.indeed import IndeedScraper
from app.scraper.linkedin import LinkedInScraper
from config import SCHEDULE_INTERVAL_HOURS, SEARCHES
from lib.scraper.deduplicator import exact_duplicate_exists, is_duplicate
from lib.scraper.normalizer import normalize
from lib.util.logger import logger
from models.scraper.db import JobRecord, SessionLocal, init_db
from models.scraper.job import RawJob


async def fetch_all_jobs() -> list[RawJob]:
    scrapers = [LinkedInScraper(), IndeedScraper()]
    tasks = [
        scraper.fetch(search["keyword"], search["location"])
        for search in SEARCHES
        for scraper in scrapers
    ]

    results = await asyncio.gather(*tasks, return_exceptions=True)
    jobs: list[RawJob] = []

    for result in results:
        if isinstance(result, Exception):
            logger.error("Scraper failed: {}", result)
            continue
        jobs.extend(result)

    return jobs


def persist_jobs(raw_jobs: list[RawJob], session: Session) -> tuple[int, int, int]:
    inserted = 0
    duplicates_flagged = 0
    skipped = 0
    seen_ids: set[str] = set()
    records: list[JobRecord] = []

    for raw_job in raw_jobs:
        job = normalize(raw_job)

        if job.id in seen_ids or exact_duplicate_exists(job, session):
            skipped += 1
            continue

        if is_duplicate(job, session):
            job.is_duplicate = True
            duplicates_flagged += 1

        records.append(JobRecord(**asdict(job)))
        seen_ids.add(job.id)
        inserted += 1

    try:
        session.add_all(records)
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise

    return inserted, duplicates_flagged, skipped


async def run_once() -> None:
    init_db()
    logger.info("Starting job scrape.")

    raw_jobs = await fetch_all_jobs()
    with SessionLocal() as session:
        inserted, duplicates_flagged, skipped = persist_jobs(raw_jobs, session)

    summary = (
        f"{inserted} new jobs inserted, "
        f"{duplicates_flagged} duplicates flagged, "
        f"{skipped} skipped"
    )
    logger.info(summary)
    print(summary)


def run_scheduled() -> None:
    scheduler = BlockingScheduler()
    scheduler.add_job(
        lambda: asyncio.run(run_once()),
        "interval",
        hours=SCHEDULE_INTERVAL_HOURS,
        next_run_time=None,
    )

    logger.info("Starting scheduler. Interval: {} hours.", SCHEDULE_INTERVAL_HOURS)
    asyncio.run(run_once())
    scheduler.start()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape jobs from LinkedIn and Indeed.")
    parser.add_argument(
        "--schedule",
        action="store_true",
        help="Run on the configured APScheduler interval.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if args.schedule:
        run_scheduled()
    else:
        asyncio.run(run_once())
