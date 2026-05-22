from __future__ import annotations

from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup
from parsel import Selector
from playwright.async_api import async_playwright

from lib.scraper.base import BaseJobScraper
from lib.util.logger import logger
from models.scraper.job import RawJob


class IndeedScraper(BaseJobScraper):
    source = "indeed"
    base_url = "https://www.indeed.com"

    async def fetch(self, keyword: str, location: str) -> list[RawJob]:
        return await self._with_retries(
            lambda: self._fetch_once(keyword, location),
            context=f"Indeed scrape for {keyword} in {location}",
        )

    async def _fetch_once(self, keyword: str, location: str) -> list[RawJob]:
        search_url = f"{self.base_url}/jobs?q={quote_plus(keyword)}&l={quote_plus(location)}"

        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True)
            context = await browser.new_context(user_agent=self.user_agent())
            page = await context.new_page()

            try:
                await page.goto(search_url, wait_until="domcontentloaded", timeout=45_000)
                await self._accept_cookie_modal(page)
                await page.wait_for_timeout(1500)

                cards = self._extract_cards(await page.content())
                jobs: list[RawJob] = []

                for card in cards:
                    if not card.url:
                        continue

                    try:
                        description = await self._fetch_description(context, card.url)
                    except Exception as exc:
                        logger.warning("Skipping Indeed job detail {}: {}", card.url, exc)
                        continue

                    jobs.append(
                        RawJob(
                            source=self.source,
                            title=card.title,
                            company=card.company,
                            location=card.location,
                            url=card.url,
                            salary=card.salary,
                            posted_at_raw=card.posted_at_raw,
                            description=description,
                        )
                    )

                return jobs
            finally:
                await browser.close()

    async def _accept_cookie_modal(self, page) -> None:
        for name in ("Accept", "I accept", "Accept All"):
            button = page.get_by_role("button", name=name)
            if await button.count():
                try:
                    await button.first.click(timeout=2_000)
                    return
                except Exception:
                    continue

    async def _fetch_description(self, context, url: str) -> str | None:
        page = await context.new_page()
        try:
            await self.random_delay()
            await page.goto(url, wait_until="domcontentloaded", timeout=45_000)
            selector = Selector(text=await page.content())
            return first_text(
                selector,
                [
                    "#jobDescriptionText ::text",
                    "[data-testid='jobDescriptionText'] ::text",
                    ".jobsearch-jobDescriptionText ::text",
                ],
            )
        finally:
            await page.close()

    def _extract_cards(self, html: str) -> list["_IndeedCard"]:
        soup = BeautifulSoup(html, "html.parser")
        selector = Selector(text=str(soup))
        card_selectors = selector.css(
            "div.job_seen_beacon, "
            "td.resultContent, "
            "div.cardOutline"
        )

        cards: list[_IndeedCard] = []
        seen_urls: set[str] = set()
        for card in card_selectors:
            href = first_attr(
                card,
                [
                    "h2.jobTitle a::attr(href)",
                    "a.jcs-JobTitle::attr(href)",
                    "a[data-jk]::attr(href)",
                    "a::attr(href)",
                ],
            )
            if not href:
                continue

            url = urljoin(self.base_url, href).split("&from=")[0]
            if url in seen_urls:
                continue

            seen_urls.add(url)
            cards.append(
                _IndeedCard(
                    title=first_text(
                        card,
                        [
                            "h2.jobTitle span::attr(title)",
                            "h2.jobTitle span::text",
                            "a.jcs-JobTitle span::text",
                        ],
                    )
                    or "",
                    company=first_text(
                        card,
                        [
                            "[data-testid='company-name']::text",
                            ".companyName::text",
                            "span.companyName::text",
                        ],
                    )
                    or "",
                    location=first_text(
                        card,
                        [
                            "[data-testid='text-location']::text",
                            ".companyLocation::text",
                            "div.company_location div::text",
                        ],
                    )
                    or "",
                    url=url,
                    salary=first_text(
                        card,
                        [
                            ".salary-snippet-container ::text",
                            "[data-testid='attribute_snippet_testid'] ::text",
                            ".metadata.salary-snippet-container ::text",
                        ],
                    ),
                    posted_at_raw=first_text(
                        card,
                        [
                            ".date::text",
                            "[data-testid='myJobsStateDate'] ::text",
                            ".result-footer .date::text",
                        ],
                    ),
                )
            )

        return cards


class _IndeedCard:
    def __init__(
        self,
        *,
        title: str,
        company: str,
        location: str,
        url: str,
        salary: str | None,
        posted_at_raw: str | None,
    ) -> None:
        self.title = title
        self.company = company
        self.location = location
        self.url = url
        self.salary = salary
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
