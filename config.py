from __future__ import annotations

import os

from dotenv import load_dotenv


load_dotenv()

SEARCHES = [
    {"keyword": "software engineer", "location": "Remote"},
    {"keyword": "backend developer", "location": "New York"},
]

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///jobs.db")
SCHEDULE_INTERVAL_HOURS = int(os.getenv("SCHEDULE_INTERVAL_HOURS", "6"))
