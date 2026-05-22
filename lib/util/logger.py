from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger


LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)

logger.remove()
logger.add(sys.stderr, level="INFO")
logger.add(LOG_DIR / "scraper.log", level="DEBUG", rotation="10 MB", retention="14 days")

__all__ = ["logger"]
