import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError


IMPORTANT_PATHS = [
    "about",
    "about-us",
    "company",
    "team",
    "leadership",
    "contact",
    "contact-us",
    "pricing"
]

MAX_PAGES = 7
MAX_CHARS_PER_PAGE = 10000


def normalize_url(url):
    parsed = urlparse(url)

    if not parsed.scheme:
        url = "https://" + url

    return url.rstrip("/")


def is_internal_link(url, domain):
    parsed = urlparse(url)

    return (
        parsed.netloc == ""
        or parsed.netloc == domain
        or parsed.netloc.endswith("." + domain)
    )


def clean_html(html):
    soup = BeautifulSoup(html, "html.parser")

    # Remove unnecessary elements.
    for element in soup([
        "script",
        "style",
        "svg",
        "noscript",
        "iframe",
        "header",
        "footer",
        "nav",
        "aside",
        "form"
    ]):
        element.decompose()

    # Remove elements that are usually irrelevant.
    for element in soup.select(
        "[hidden], [aria-hidden='true'], .cookie-banner, .cookie-consent"
    ):
        element.decompose()

    text = soup.get_text(separator="\n")

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    # Remove duplicate lines.
    unique_lines = list(dict.fromkeys(lines))

    return "\n".join(unique_lines)


def extract_emails(text):
    pattern = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"

    emails = re.findall(pattern, text)

    return sorted(set(emails))


def extract_linkedin_links(soup):
    links = []

    for anchor in soup.find_all("a", href=True):
        href = anchor["href"]

        if "linkedin.com/in/" in href.lower():
            links.append(href)

    return sorted(set(links))


def scrape_website(domain):
    domain = domain.strip()
    base_url = normalize_url(domain)

    parsed = urlparse(base_url)
    hostname = parsed.netloc

    if not hostname:
        raise ValueError("Invalid website domain")

    pages = []
    visited = set()
    discovered_links = set()

    emails = set()
    linkedin_links = set()

    errors = []

    with sync_playwright() as playwright:

        browser = playwright.chromium.launch(headless=True)

        page = browser.new_page(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
            )
        )

        try:
            response = page.goto(
                base_url,
                wait_until="domcontentloaded",
                timeout=30000
            )

            if response and response.status >= 400:
                errors.append(
                    f"Homepage returned HTTP {response.status}"
                )

            try:
                page.wait_for_load_state(
                    "networkidle",
                    timeout=8000
                )
            except PlaywrightTimeoutError:
                pass

            homepage_html = page.content()

            soup = BeautifulSoup(homepage_html, "html.parser")

            # Discover internal links.
            for anchor in soup.find_all("a", href=True):
                href = anchor["href"]

                absolute_url = urljoin(base_url + "/", href)
                parsed_link = urlparse(absolute_url)

                if (
                    is_internal_link(absolute_url, hostname)
                    and parsed_link.scheme in ("http", "https")
                ):
                    discovered_links.add(absolute_url.split("#")[0].rstrip("/"))

            # Add common paths even if not linked on homepage.
            for path in IMPORTANT_PATHS:
                discovered_links.add(
                    urljoin(base_url + "/", path)
                )

            # Homepage is always the first page.
            urls_to_visit = [base_url]

            relevant_links = []

            for link in discovered_links:
                path = urlparse(link).path.lower()

                if any(
                    keyword in path
                    for keyword in IMPORTANT_PATHS
                ):
                    relevant_links.append(link)

            urls_to_visit.extend(
                sorted(set(relevant_links))[:MAX_PAGES - 1]
            )

            # Visit pages.
            for url in urls_to_visit:

                if url in visited:
                    continue

                visited.add(url)

                try:
                    response = page.goto(
                        url,
                        wait_until="domcontentloaded",
                        timeout=20000
                    )

                    if response and response.status >= 400:
                        errors.append(
                            f"{url}: HTTP {response.status}"
                        )
                        continue

                    try:
                        page.wait_for_load_state(
                            "networkidle",
                            timeout=5000
                        )
                    except PlaywrightTimeoutError:
                        pass

                    html = page.content()

                    page_soup = BeautifulSoup(html, "html.parser")

                    text = clean_html(html)

                    emails.update(extract_emails(text))
                    linkedin_links.update(
                        extract_linkedin_links(page_soup)
                    )

                    if text:
                        pages.append({
                            "url": url,
                            "content": text[:MAX_CHARS_PER_PAGE]
                        })

                except Exception as exc:
                    errors.append(
                        f"{url}: {str(exc)[:200]}"
                    )

        finally:
            browser.close()

    if not pages:
        raise RuntimeError(
            "Could not extract readable content from the website. "
            + "; ".join(errors[:3])
        )

    combined_text = "\n\n".join(
        [
            f"PAGE URL: {item['url']}\n{item['content']}"
            for item in pages
        ]
    )

    return {
        "domain": domain,
        "pages": pages,
        "combined_text": combined_text,
        "emails": sorted(emails),
        "linkedin_links": sorted(linkedin_links),
        "source_urls": [item["url"] for item in pages],
        "scrape_errors": errors
    }