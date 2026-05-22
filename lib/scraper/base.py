from __future__ import annotations

import asyncio
import random
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from typing import TypeVar

from lib.util import user_agent
from lib.util.logger import logger
from models.scraper.job import RawJob


T = TypeVar("T")


class BaseJobScraper(ABC):
    max_attempts = 3
    min_delay_seconds = 2
    max_delay_seconds = 5

    @abstractmethod
    async def fetch(self, keyword: str, location: str) -> list[RawJob]:
        """Fetch raw job listings for a keyword and location."""

    async def _with_retries(
        self,
        operation: Callable[[], Awaitable[T]],
        *,
        context: str,
    ) -> T:
        last_error: Exception | None = None

        for attempt in range(1, self.max_attempts + 1):
            try:
                await self.random_delay()
                return await operation()
            except Exception as exc:
                last_error = exc
                if attempt == self.max_attempts:
                    break

                backoff = 2 ** (attempt - 1)
                logger.warning(
                    "{} failed on attempt {}/{}: {}. Retrying in {}s.",
                    context,
                    attempt,
                    self.max_attempts,
                    exc,
                    backoff,
                )
                await asyncio.sleep(backoff)

        raise RuntimeError(f"{context} failed after {self.max_attempts} attempts") from last_error

    async def random_delay(self) -> None:
        await asyncio.sleep(random.uniform(self.min_delay_seconds, self.max_delay_seconds))

    def user_agent(self) -> str:
        return user_agent.get_random()
