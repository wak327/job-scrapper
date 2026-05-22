# Job Scraper

Async Python scraper for LinkedIn and Indeed job listings. Results are normalized, deduplicated, and stored in a local SQLAlchemy database.

## Setup

```bash
cd job-scraper
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

The database tables are created automatically when `main.py` runs. To initialize without scraping, run:

```bash
python -c "from models.scraper.db import init_db; init_db()"
```

## Configure Searches

Edit `config.py` to change keywords and locations:

```python
SEARCHES = [
    {"keyword": "software engineer", "location": "Remote"},
    {"keyword": "backend developer", "location": "New York"},
]
```

You can also change `SCHEDULE_INTERVAL_HOURS` in `config.py` or via the environment.

## Run

Run once:

```bash
python main.py
```

Run on the configured interval:

```bash
python main.py --schedule
```

Each run prints a summary in this form:

```text
X new jobs inserted, Y duplicates flagged, Z skipped
```

## Database

SQLite is used by default:

```python
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///jobs.db")
```

To switch to Postgres, set `DATABASE_URL` before running:

```bash
export DATABASE_URL="postgresql+psycopg://user:password@localhost:5432/jobs"
python main.py
```

Install the Postgres driver separately if you use Postgres, for example:

```bash
pip install "psycopg[binary]"
```

## Notes

LinkedIn and Indeed frequently change markup and may show bot checks, consent prompts, or sign-in walls. The scrapers log site-level failures, skip individual jobs that fail during detail-page fetches, and continue the rest of the pipeline.
