from __future__ import annotations

from urllib.parse import quote_plus

from bs4 import BeautifulSoup
from parsel import Selector
from playwright.async_api import async_playwright

from lib.scraper.base import BaseJobScraper
from lib.util.logger import logger
from models.scraper.job import RawJob


class LinkedInScraper(BaseJobScraper):
    source = "linkedin"

    async def fetch(self, keyword: str, location: str) -> list[RawJob]:
        return await self._with_retries(
            lambda: self._fetch_once(keyword, location),
            context=f"LinkedIn scrape for {keyword} in {location}",
        )

    async def _fetch_once(self, keyword: str, location: str) -> list[RawJob]:
        search_url = (
            "https://www.linkedin.com/jobs/search/"
            f"?keywords={quote_plus(keyword)}&location={quote_plus(location)}"
        )

        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True)
            context = await browser.new_context(user_agent=self.user_agent())
            page = await context.new_page()

            try:
                await page.goto(search_url, wait_until="domcontentloaded", timeout=45_000)
                if self._is_sign_in_url(page.url):
                    logger.warning("LinkedIn redirected to sign-in for search URL: {}", search_url)
                    return []

                for _ in range(3):
                    await page.mouse.wheel(0, 2500)
                    await page.wait_for_timeout(1200)

                cards = self._extract_cards(await page.content())
                jobs: list[RawJob] = []

                for card in cards:
                    if not card.url:
                        continue

                    try:
                        description = await self._fetch_description(context, card.url)
                    except Exception as exc:
                        logger.warning("Skipping LinkedIn job detail {}: {}", card.url, exc)
                        continue

                    jobs.append(
                        RawJob(
                            source=self.source,
                            title=card.title,
                            company=card.company,
                            location=card.location,
                            url=card.url,
                            salary=None,
                            posted_at_raw=card.posted_at_raw,
                            description=description,
                        )
                    )

                return jobs
            finally:
                await browser.close()

    async def _fetch_description(self, context, url: str) -> str | None:
        page = await context.new_page()
        try:
            await self.random_delay()
            await page.goto(url, wait_until="domcontentloaded", timeout=45_000)
            if self._is_sign_in_url(page.url):
                logger.warning("LinkedIn sign-in redirect for job detail: {}", url)
                return None

            selector = Selector(text=await page.content())
            description = first_text(
                selector,
                [
                    ".description__text ::text",
                    ".show-more-less-html__markup ::text",
                    "#job-details ::text",
                ],
            )
            return description
        finally:
            await page.close()

    def _extract_cards(self, html: str) -> list["_LinkedInCard"]:
        soup = BeautifulSoup(html, "html.parser")
        selector = Selector(text=str(soup))
        card_selectors = selector.css(
            "ul.jobs-search__results-list li, "
            "div.base-search-card, "
            "li.jobs-search-results__list-item"
        )

        cards: list[_LinkedInCard] = []
        seen_urls: set[str] = set()
        for card in card_selectors:
            url = first_attr(
                card,
                [
                    "a.base-card__full-link::attr(href)",
                    "a.job-card-list__title::attr(href)",
                    "a::attr(href)",
                ],
            )
            if not url or url in seen_urls:
                continue

            seen_urls.add(url)
            cards.append(
                _LinkedInCard(
                    title=first_text(
                        card,
                        [
                            "h3.base-search-card__title::text",
                            ".job-card-list__title ::text",
                            "a.base-card__full-link span::text",
                        ],
                    )
                    or "",
                    company=first_text(
                        card,
                        [
                            "h4.base-search-card__subtitle::text",
                            ".job-card-container__primary-description ::text",
                            ".base-search-card__subtitle ::text",
                        ],
                    )
                    or "",
                    location=first_text(
                        card,
                        [
                            ".job-search-card__location::text",
                            ".job-card-container__metadata-item ::text",
                        ],
                    )
                    or "",
                    url=url.split("?")[0],
                    posted_at_raw=first_text(
                        card,
                        [
                            "time::text",
                            ".job-search-card__listdate::text",
                            ".job-card-container__listed-time ::text",
                        ],
                    ),
                )
            )

        return cards

    @staticmethod
    def _is_sign_in_url(url: str) -> bool:
        lowered = url.lower()
        return "login" in lowered or "signin" in lowered or "authwall" in lowered


class _LinkedInCard:
    def __init__(
        self,
        *,
        title: str,
        company: str,
        location: str,
        url: str,
        posted_at_raw: str | None,
    ) -> None:
        self.title = title
        self.company = company
        self.location = location
        self.url = url
        self.posted_at_raw = posted_at_raw


def first_text(selector: Selector, queries: list[str]) -> str | None:
    for query in queries:
        values = [clean_text(value) for value in selector.css(query).getall()]
        values = [value for value in values if value]
        if values:
            return " ".join(values)
    return None


def first_attr(selector: Selector, queries: list[str]) -> str | None:
    for query in queries:
        value = selector.css(query).get()
        if value:
            return value.strip()
    return None


def clean_text(value: str) -> str:
    return " ".join(BeautifulSoup(value, "html.parser").get_text(" ").split())
