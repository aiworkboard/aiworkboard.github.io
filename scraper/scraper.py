#!/usr/bin/env python3
"""Scrape, normalize and publish AI training / data annotation jobs.

Every platform runs inside its own try/except block and has an HTTP-first path
with a Playwright fallback where useful, so a layout change, timeout or network
error on one site never prevents the rest from being collected.
"""

from __future__ import annotations

import collections
import concurrent.futures
import hashlib
import html
import json
import logging
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Iterator
from urllib.parse import parse_qsl, quote, unquote, urlencode, urljoin, urlsplit, urlunsplit

try:
    from config import (
        AFFILIATE_CONFIG,
        BEGUN_FEATURED_URL,
        BEGUN_REQUEST_DELAY,
        BEGUN_SAMPLE_LIMIT,
        BEGUN_SAMPLE_REQUESTS,
        JOB_MAX_AGE_HOURS,
        MAX_SCROLL_STEPS,
        MICRO1_API_URL,
        MICRO1_MAX_PAGES,
        MICRO1_PAGE_SIZE,
        MICRO1_PROXY_BASE,
        MICRO1_PROXY_QUERY,
        MICRO1_SITEMAP_LIMIT,
        MICRO1_SITEMAP_URL,
        MICRO1_SITEMAP_WORKERS,
        MICRO1_WAYBACK_LATEST_PREFIX,
        MICRO1_WAYBACK_SAVE_PREFIX,
        NAVIGATION_TIMEOUT_MS,
        OUTPUT_PATH,
        PLATFORM_ORDER,
        PLATFORMS,
        PLAYWRIGHT_CHANNEL,
        PLAYWRIGHT_EXECUTABLE_PATH,
        RAW_JOBS_URL_FALLBACK,
        README_PLATFORM_RATES,
        README_PLATFORM_TRACKED_URLS,
        README_TOP_MARKER_END,
        README_TOP_MARKER_START,
        README_CATEGORY_NAME,
        README_CATEGORY_SLUG,
        README_FALLBACK_URL,
        README_JOB_LIMIT,
        README_MARKER_END,
        README_MARKER_START,
        README_PATH,
        RENDER_WAIT_MS,
        REQUEST_TIMEOUT,
        TERAC_API_BASE,
        TERAC_LIST_LIMIT,
        TURING_JOBS_API_URL,
        TURING_MAX_PAGES,
        TURING_PAGE_SIZE,
        USER_AGENT,
    )
except ImportError:  # pragma: no cover - allows `python -m scraper.scraper`
    from scraper.config import (  # type: ignore
        AFFILIATE_CONFIG,
        BEGUN_FEATURED_URL,
        BEGUN_REQUEST_DELAY,
        BEGUN_SAMPLE_LIMIT,
        BEGUN_SAMPLE_REQUESTS,
        JOB_MAX_AGE_HOURS,
        MAX_SCROLL_STEPS,
        MICRO1_API_URL,
        MICRO1_MAX_PAGES,
        MICRO1_PAGE_SIZE,
        MICRO1_PROXY_BASE,
        MICRO1_PROXY_QUERY,
        MICRO1_SITEMAP_LIMIT,
        MICRO1_SITEMAP_URL,
        MICRO1_SITEMAP_WORKERS,
        MICRO1_WAYBACK_LATEST_PREFIX,
        MICRO1_WAYBACK_SAVE_PREFIX,
        NAVIGATION_TIMEOUT_MS,
        OUTPUT_PATH,
        PLATFORM_ORDER,
        PLATFORMS,
        PLAYWRIGHT_CHANNEL,
        PLAYWRIGHT_EXECUTABLE_PATH,
        RAW_JOBS_URL_FALLBACK,
        README_PLATFORM_RATES,
        README_PLATFORM_TRACKED_URLS,
        README_TOP_MARKER_END,
        README_TOP_MARKER_START,
        README_CATEGORY_NAME,
        README_CATEGORY_SLUG,
        README_FALLBACK_URL,
        README_JOB_LIMIT,
        README_MARKER_END,
        README_MARKER_START,
        README_PATH,
        RENDER_WAIT_MS,
        REQUEST_TIMEOUT,
        TERAC_API_BASE,
        TERAC_LIST_LIMIT,
        TURING_JOBS_API_URL,
        TURING_MAX_PAGES,
        TURING_PAGE_SIZE,
        USER_AGENT,
    )

LOGGER = logging.getLogger("ai-jobs-scraper")

PAY_FALLBACK = "Pay not listed"

CATEGORIES = {
    "engineering-coding": "Engineering & Coding",
    "language-translation": "Language & Translation",
    "healthcare-medical": "Healthcare & Medical",
    "finance-accounting": "Finance & Accounting",
    "legal": "Legal",
    "design-creative-media": "Design, Creative & Media",
    "general-annotation": "General Annotation",
}

REGIONS = {
    "open-worldwide": "Open Worldwide",
    "north-america": "North America",
    "europe": "Europe",
    "asia": "Asia",
    "latin-america": "Latin America",
}

# Ordered keyword rules. First matching category wins; general-annotation is
# the fallback for generalist / evaluator roles.
CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    (
        "engineering-coding",
        (
            "software",
            "developer",
            "python",
            "coding",
            "code",
            "coder",
            "engineer",
            "engineering",
            "llm",
            "data scientist",
            "data science",
            "programming",
            "programmer",
            "full stack",
            "fullstack",
            "frontend",
            "front end",
            "backend",
            "back end",
            "devops",
            "machine learning",
            "web developer",
            "java",
            "javascript",
            "typescript",
            "react",
            "sql",
            "computer science",
            "data engineer",
            "ml engineer",
            "ai engineer",
            "prompt engineer",
        ),
    ),
    (
        "language-translation",
        (
            "translator",
            "translate",
            "translation",
            "localization",
            "localisation",
            "linguist",
            "bilingual",
            "multilingual",
            "language",
            "spanish",
            "french",
            "german",
            "italian",
            "portuguese",
            "japanese",
            "korean",
            "chinese",
            "mandarin",
            "cantonese",
            "arabic",
            "russian",
            "dutch",
            "polish",
            "turkish",
            "vietnamese",
            "hindi",
            "indonesian",
            "thai",
            "interpreter",
            "interpretation",
            "localizer",
        ),
    ),
    (
        "healthcare-medical",
        (
            "physician",
            "doctor",
            "nurse",
            "nursing",
            "medical",
            "clinical",
            "biology",
            "biologist",
            "pharmacy",
            "pharmacist",
            "healthcare",
            "health care",
            "dentist",
            "dental",
            "medicine",
            "therapist",
            "therapy",
            "psychology",
            "psychologist",
            "biomedical",
            "anatomy",
            "pharmacology",
            "veterinary",
            "veterinarian",
            "radiology",
            "pathology",
            "surgeon",
            "surgery",
            "dermatolog",
        ),
    ),
    (
        "finance-accounting",
        (
            "finance",
            "financial",
            "accounting",
            "accountant",
            "tax",
            "audit",
            "auditor",
            "investment",
            "investing",
            "economics",
            "economist",
            "bookkeeping",
            "bookkeeper",
            "cpa",
            "cfa",
            "fintech",
            "banking",
            "portfolio",
            "equity research",
            "private equity",
            "venture capital",
            "payroll",
            "actuary",
            "actuarial",
            "banker",
            "trading",
            "trader",
        ),
    ),
    (
        "legal",
        (
            "lawyer",
            "attorney",
            "legal",
            "law",
            "paralegal",
            "counsel",
            "litigation",
            "contract review",
            "compliance",
            "jurisprudence",
            "judicial",
            "patent",
        ),
    ),
    (
        "design-creative-media",
        (
            "photographer",
            "photography",
            "photo",
            "video",
            "audio",
            "design",
            "designer",
            "creative",
            "voice",
            "voiceover",
            "music",
            "musician",
            "illustration",
            "illustrator",
            "graphic",
            "animation",
            "animator",
            "film",
            "editing",
            "editor",
            "podcast",
            "sound",
            "visual",
            "art",
            "artist",
            "ux",
            "ui",
            "user experience",
            "user interface",
            "drawing",
            "3d modeling",
            "motion graphics",
            "cinematography",
            "storyboard",
            "speechwriter",
            "writer",
            "copywriter",
            "journalist",
        ),
    ),
]

# Strong title signals that override the ordered keyword rules (for example,
# medical coders must not match the engineering keyword "coder").
TITLE_CATEGORY_OVERRIDES: list[tuple[str, re.Pattern[str]]] = [
    (
        "healthcare-medical",
        re.compile(
            r"\b(?:medical (?:coder|coding|records?|billing)|"
            r"(?:inpatient|outpatient) coder|icd[- ]?(?:9|10)|"
            r"clinical documentation|certified (?:inpatient|outpatient|medical) coder|"
            r"medication safety|clinician|hospitalist|physician)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "general-annotation",
        re.compile(
            r"\b(?:sales|account executive|gtm|go[- ]to[- ]market|business development)\b",
            re.IGNORECASE,
        ),
    ),
]

# More specific regions are checked before the worldwide fallback.
REGION_RULES: list[tuple[str, tuple[str, ...]]] = [
    (
        "north-america",
        (
            "united states",
            "usa",
            "us",
            "north america",
            "canada",
            "canadian",
            "us only",
            "us-based",
            "us based",
        ),
    ),
    (
        "europe",
        (
            "europe",
            "european",
            "uk",
            "united kingdom",
            "britain",
            "british",
            "england",
            "germany",
            "france",
            "spain",
            "italy",
            "eu",
            "netherlands",
            "portugal",
            "ireland",
            "switzerland",
            "austria",
            "belgium",
            "sweden",
            "norway",
            "denmark",
            "finland",
            "poland",
            "czech republic",
            "czechia",
            "romania",
            "greece",
            "hungary",
        ),
    ),
    (
        "asia",
        (
            "asia",
            "asian",
            "india",
            "indian",
            "philippines",
            "filipino",
            "japan",
            "japanese",
            "singapore",
            "indonesia",
            "indonesian",
            "pakistan",
            "pakistani",
            "bangladesh",
            "vietnam",
            "vietnamese",
            "thailand",
            "thai",
            "malaysia",
            "malaysian",
            "south korea",
            "korea",
            "korean",
            "china",
            "chinese",
            "taiwan",
            "hong kong",
            "sri lanka",
            "nepal",
        ),
    ),
    (
        "latin-america",
        (
            "latin america",
            "latin american",
            "latam",
            "brazil",
            "brazilian",
            "mexico",
            "mexican",
            "argentina",
            "argentinian",
            "colombia",
            "colombian",
            "chile",
            "chilean",
            "peru",
            "peruvian",
            "venezuela",
            "ecuador",
            "uruguay",
            "paraguay",
            "bolivia",
            "central america",
            "costa rica",
            "panama",
            "guatemala",
            "dominican republic",
        ),
    ),
    (
        "open-worldwide",
        (
            "worldwide",
            "world wide",
            "global",
            "globally",
            "anywhere",
            "any location",
            "all countries",
            "international",
            "remote",
            "work from home",
            "wfh",
            "distributed",
        ),
    ),
]

EXCLUDE_TITLES = {
    "jobs",
    "job",
    "roles",
    "role",
    "careers",
    "career",
    "apply",
    "apply now",
    "view job",
    "view role",
    "view all jobs",
    "view all roles",
    "see all jobs",
    "see all roles",
    "explore jobs",
    "browse jobs",
    "open positions",
    "all jobs",
    "all roles",
    "learn more",
    "join us",
    "join now",
    "sign up",
    "sign in",
    "log in",
    "login",
    "home",
    "about",
    "about us",
    "contact",
    "contact us",
    "privacy",
    "privacy policy",
    "terms",
    "terms of service",
    "blog",
    "pricing",
    "faq",
    "help",
    "support",
    "how it works",
    "get started",
    "book a call",
    "companies",
    "for companies",
    "for talent",
    "mercor",
    "micro1",
    "begun",
    "turing",
    "terac",
}

TITLE_KEYS = (
    "title",
    "jobTitle",
    "job_title",
    "job_name",
    "roleTitle",
    "role_title",
    "roleName",
    "role_name",
    "positionTitle",
    "position",
    "role",
    "name",
)

URL_KEYS = (
    "url",
    "applyUrl",
    "apply_url",
    "jobUrl",
    "job_url",
    "postingUrl",
    "posting_url",
    "externalUrl",
    "applicationUrl",
    "hostedUrl",
    "link",
    "href",
    "path",
)

SLUG_KEYS = ("slug", "jobSlug", "job_slug", "postSlug", "post_slug", "permalink")

DESCRIPTION_KEYS = (
    "descriptionPlain",
    "description_plain",
    "description",
    "shortDescription",
    "short_description",
    "summary",
    "excerpt",
    "overview",
)

LOCATION_KEYS = (
    "location",
    "locations",
    "locationName",
    "location_name",
    "workplace",
    "city",
    "country",
)

PAY_KEY_NAMES = {
    "pay",
    "payrate",
    "payrange",
    "payment",
    "salary",
    "salaryrange",
    "compensation",
    "compensationsummary",
    "compensationtiers",
    "compensationtiersummary",
    "rate",
    "hourlyrate",
    "hourlypay",
    "hourlyrange",
    "wage",
    "wagerate",
    "minhourlyrate",
    "maxhourlyrate",
    "minrate",
    "maxrate",
    "minpay",
    "maxpay",
    "hourlymin",
    "hourlymax",
}

JSON_LINK_PREFIXES = {
    "mercor": "https://work.mercor.com/jobs/",
    "micro1": "https://jobs.micro1.ai/post/",
    "begun": "https://app.begun.com/opportunities/",
    "turing": "https://work.turing.com/jobs?jobId=",
    "terac": "https://terac.com/opportunities/",
}

CURRENCY = r"(?:US\s?\$|USD\s?|\$|€|£)"
AMOUNT = r"\d[\d,]*(?:\.\d+)?\s*[kKmM]?"
PAY_RE = re.compile(
    CURRENCY
    + r"\s?"
    + AMOUNT
    + r"(?:\s*(?:-|–|—|\bto\b)\s*"
    + CURRENCY
    + r"?\s?"
    + AMOUNT
    + r")?"
    + r"(?:\s*(?:/|per\s+)\s*(?:hr|hour|hourly|h|mo|month|monthly|yr|year|yearly|annum|week|wk|day|task|project|placement)\b)?",
    re.IGNORECASE,
)
PAY_RANGE_RE = re.compile(
    r"\b\d[\d,]*(?:\.\d+)?\s*(?:-|–|—)\s*\d[\d,]*(?:\.\d+)?\s*(?:/|per\s+)\s*(?:hr|hour|month|mo|year|yr)\b",
    re.IGNORECASE,
)
US_PRONOUN_RE = re.compile(
    r"\b(?:join|contact|about|with|for|follow|email|call|message|tell|help|reach|send|give|let|ask|"
    r"pay|pays|paying|paid|hiring|hire|meet|visit|trust|choose|use|using|work\s+with|partner\s+with)\s+us\b",
    re.IGNORECASE,
)

CONTINENT_NAMES = {
    "africa",
    "asia",
    "europe",
    "north america",
    "south america",
    "oceania",
    "antarctica",
}

EXTRACT_LINKS_JS = r"""
(args) => {
  const hostRe = new RegExp(args.hostPattern, 'i');
  const pathRe = new RegExp(args.pathPattern, 'i');
  const exclude = new Set((args.excludeTitles || []).map((t) => t.toLowerCase()));
  const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const seen = new Set();
  const results = [];
  const anchors = Array.from(document.querySelectorAll('a[href]'));
  for (const a of anchors) {
    let url;
    try {
      url = new URL(a.getAttribute('href'), location.href);
    } catch (e) {
      continue;
    }
    if (url.protocol !== 'http:' && url.protocol !== 'https:') continue;
    if (!hostRe.test(url.hostname)) continue;
    if (!pathRe.test(url.pathname)) continue;
    if (url.pathname.replace(/\/+$/, '').length < 2) continue;

    let container = a.closest(
      'article, li, [role="listitem"], [data-testid*="job"], [data-testid*="role"], ' +
      '[class*="jobCard"], [class*="JobCard"], [class*="job-card"], [class*="roleCard"], [class*="RoleCard"]'
    );
    if (!container) {
      let node = a;
      for (let i = 0; i < 2 && node.parentElement; i++) node = node.parentElement;
      container = node;
    }

    let title = '';
    const ownHeading = a.querySelector('h1, h2, h3, h4, h5');
    if (ownHeading) title = clean(ownHeading.innerText);
    if (!title) {
      const lines = (a.innerText || '').split('\n').map(clean).filter(Boolean);
      const candidate = lines.find((line) => line.length > 2 && !exclude.has(line.toLowerCase()));
      if (candidate) title = candidate;
    }
    if (!title && container) {
      const heading = container.querySelector('h1, h2, h3, h4, h5, [class*="title"], [class*="Title"]');
      if (heading) title = clean(heading.innerText);
    }
    if (!title) title = clean(a.getAttribute('aria-label') || a.getAttribute('title') || '');
    title = title.slice(0, 160);
    if (title.length < 3) continue;
    if (exclude.has(title.toLowerCase())) continue;

    let text = '';
    if (container) text = clean(container.innerText).slice(0, 1500);
    if (!text) text = clean(a.innerText).slice(0, 1500);

    const href = url.href;
    const key = (title + '|' + href).toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    results.push({ title, url: href, text });
  }
  return results;
}
"""


# ---------------------------------------------------------------------------
# Generic text / URL helpers
# ---------------------------------------------------------------------------


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def strip_html(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    text = re.sub(r"(?i)<br\s*/?>", " ", text)
    text = re.sub(r"(?i)</(?:p|div|li|h[1-6]|tr)>", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return normalize_text(html.unescape(text))


def clean_title(value: Any) -> str:
    title = normalize_text(value)
    title = title.strip(" \t\n\r\u00a0|-–—•·,:")
    return title[:160].strip()


def is_plausible_title(title: str) -> bool:
    if not title or len(title) < 3 or len(title) > 160:
        return False
    lowered = title.lower()
    if lowered in EXCLUDE_TITLES:
        return False
    if re.fullmatch(r"[\d\s.,$€£%/-]+", title):
        return False
    return True


def normalize_pay(value: Any) -> str:
    if not value:
        return ""
    pay = normalize_text(value)
    pay = re.sub(r"\s*/\s*", "/", pay)
    return pay.strip(" ,.;|·•")[:80]


def brief_description(text: Any, limit: int = 240) -> str:
    cleaned = strip_html(text)
    cleaned = re.sub(r"[*_`#>]+", " ", cleaned)
    cleaned = normalize_text(cleaned)
    if len(cleaned) <= limit:
        return cleaned
    shortened = cleaned[:limit].rstrip()
    if " " in shortened:
        shortened = shortened[: shortened.rfind(" ")]
    return shortened.rstrip(" ,.;:-") + "…"


def extract_pay(text: Any) -> str:
    if not text:
        return ""
    haystack = normalize_text(text)
    match = PAY_RE.search(haystack)
    if match:
        return normalize_pay(match.group(0))
    match = PAY_RANGE_RE.search(haystack)
    if match:
        return normalize_pay(match.group(0))
    return ""


def extract_pay_from_description(text: Any) -> str:
    """Extract pay only from explicit compensation lines, not marketing figures."""
    if not text:
        return ""
    for match in re.finditer(
        r"(?:compensation|salary|hourly rate|pay rate|pay)\s*[:\-–—]\s*([^.\n]{0,120})",
        str(text),
        re.IGNORECASE,
    ):
        pay = extract_pay(match.group(0))
        if pay:
            return pay
    return ""


def keyword_in_text(text: str, keyword: str, allow_suffix: bool) -> bool:
    suffix = r"(?:s|es|ing|ed)?" if allow_suffix else ""
    pattern = r"\b" + re.escape(keyword) + suffix + r"\b"
    return re.search(pattern, text, re.IGNORECASE) is not None


def detect_category(text: str) -> str:
    haystack = normalize_text(text)
    for slug, keywords in CATEGORY_RULES:
        for keyword in keywords:
            if keyword_in_text(haystack, keyword, allow_suffix=True):
                return slug
    return "general-annotation"


def detect_category_for_job(title: str, full_text: str) -> str:
    """Prefer strong title signals and title keywords; fall back to the full description."""
    for slug, pattern in TITLE_CATEGORY_OVERRIDES:
        if pattern.search(title or ""):
            return slug
    for slug, keywords in CATEGORY_RULES:
        for keyword in keywords:
            if keyword_in_text(title, keyword, allow_suffix=True):
                return slug
    return detect_category(full_text)


def prepare_region_text(text: str) -> str:
    haystack = normalize_text(text).lower()
    haystack = haystack.replace("u.s.a.", " usa ").replace("u.s.", " us ").replace("u.k.", " uk ")
    haystack = US_PRONOUN_RE.sub(" ", haystack)
    return normalize_text(haystack)


def detect_region(text: str) -> str:
    haystack = prepare_region_text(text)
    for slug, keywords in REGION_RULES:
        for keyword in keywords:
            if keyword_in_text(haystack, keyword, allow_suffix=False):
                return slug
    return "open-worldwide"


def host_is(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def canonicalize_url(platform_key: str, raw_url: str) -> str:
    raw_url = normalize_text(raw_url)
    if not raw_url:
        return ""
    try:
        parts = urlsplit(raw_url)
    except ValueError:
        return ""
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return ""
    path = parts.path or "/"
    query = parts.query
    fragment = ""
    host = parts.netloc.lower()
    if platform_key == "micro1" and path.startswith("/post/"):
        parts = parts._replace(scheme="https", netloc="jobs.micro1.ai", fragment="")
        host = "jobs.micro1.ai"
        fragment = ""
    elif platform_key == "terac" and host_is(host, "terac.com"):
        host = "terac.com"
    elif platform_key == "turing" and host_is(host, "turing.com"):
        host = "work.turing.com"
        if not path.startswith("/jobs"):
            path = "/jobs"
    return urlunsplit((parts.scheme, host, path, query, fragment))


def is_valid_job_url(platform_key: str, url: str) -> bool:
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    if parts.scheme not in ("http", "https"):
        return False
    host = parts.netloc.lower().split(":")[0]
    path = parts.path.rstrip("/") or "/"
    if platform_key == "mercor":
        return host == "work.mercor.com" and re.search(r"^/jobs/list_[A-Za-z0-9_-]+$", path) is not None
    if platform_key == "micro1":
        return host == "jobs.micro1.ai" and path.startswith("/post/") and len(path) > len("/post/")
    if platform_key == "begun":
        return host == "app.begun.com" and re.search(r"^/opportunities/[^/]+$", path) is not None
    if platform_key == "turing":
        if host != "work.turing.com" or path != "/jobs":
            return False
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        return bool(str(query.get("jobId") or "").strip())
    if platform_key == "terac":
        return host_is(host, "terac.com") and re.search(r"^/opportunities/[A-Za-z0-9_-]+$", path) is not None
    return True


def append_query_params(source_url: str, params: dict[str, Any]) -> str:
    if not params:
        return source_url
    try:
        parts = urlsplit(source_url)
        query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True) if key not in params]
        for key, value in params.items():
            key = str(key or "").strip()
            val = str(value or "").strip()
            if key and val:
                query.append((key, val))
        return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))
    except ValueError:
        return source_url


def apply_affiliate(source_url: str, platform_key: str) -> tuple[str, str]:
    """Return (apply_url, stored_source_url) for a platform.

    - append_param: tracking params are appended to the job URL for both the
      apply URL and the stored source URL, so no vanilla platform links remain.
    - gateway: Apply goes through the configured gateway URL. If the config
      also defines append_params (Turing), those params are still baked into
      the stored source URL as a belt-and-braces fallback.
    """
    config = AFFILIATE_CONFIG.get(platform_key) or {}
    mode = config.get("mode")
    if mode == "gateway":
        apply_url = str(config.get("url") or source_url)
        extra = config.get("append_params")
        stored_source = append_query_params(source_url, extra) if isinstance(extra, dict) else source_url
        return apply_url, stored_source
    if mode == "append_param":
        params = config.get("params") if isinstance(config.get("params"), dict) else {}
        if not params and config.get("param"):
            params = {str(config.get("param")): config.get("id")}
        tracked = append_query_params(source_url, params)
        return tracked, tracked
    return source_url, source_url


def make_affiliate_url(source_url: str, platform_key: str) -> str:
    return apply_affiliate(source_url, platform_key)[0]


def make_job_id(platform_key: str, title: str, source_url: str) -> str:
    digest = hashlib.sha1(f"{platform_key}|{title.lower()}|{source_url}".encode("utf-8")).hexdigest()[:12]
    return f"{platform_key}-{digest}"


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_iso_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def normalize_timestamp(value: Any) -> str:
    if not value:
        return ""
    text = normalize_text(value)
    if not text:
        return ""
    candidates = [text, text.replace(" ", "T", 1)]
    for candidate in candidates:
        try:
            parsed = datetime.fromisoformat(candidate.replace("Z", "+00:00"))
        except ValueError:
            continue
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    return ""


def job_is_fresh(job: dict[str, Any], now_dt: datetime) -> bool:
    updated = parse_iso_datetime(job.get("updated_at"))
    if updated is None:
        return False
    return updated >= now_dt - timedelta(hours=JOB_MAX_AGE_HOURS)


# ---------------------------------------------------------------------------
# Pay formatting helpers
# ---------------------------------------------------------------------------


def format_amount(value: float | int) -> str:
    number = float(value)
    if number.is_integer():
        return f"{number:,.0f}"
    return f"{number:,.2f}"


def format_money(value: Any) -> str:
    if value is None or isinstance(value, bool):
        return ""
    try:
        number = float(str(value).replace("$", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return ""
    if number <= 0:
        return ""
    return f"${format_amount(number)}"


def suffix_for_frequency(frequency: Any) -> str:
    text = str(frequency or "").lower()
    if "hour" in text or text in {"hr", "h"}:
        return "/hr"
    if "task" in text:
        return "/task"
    if "one" in text or "fixed" in text or "project" in text:
        return " one-time"
    if "month" in text or text in {"mo", "monthly"}:
        return "/mo"
    if "week" in text or text == "wk":
        return "/wk"
    if "day" in text:
        return "/day"
    if "year" in text or "annual" in text:
        return "/yr"
    return ""


def format_range_pay(low: Any, high: Any, suffix: str) -> str:
    lo = numeric(low)
    hi = numeric(high)
    if lo is None and hi is None:
        return ""
    if lo is None:
        lo = hi
    if hi is None:
        hi = lo
    if lo == hi:
        return f"${format_amount(lo)}{suffix}"
    return f"${format_amount(lo)}–${format_amount(hi)}{suffix}"


def format_pay_with_frequency(amount: Any, frequency: Any) -> str:
    money = format_money(amount)
    if not money:
        return ""
    return f"{money}{suffix_for_frequency(frequency)}"


# ---------------------------------------------------------------------------
# JSON payload parsing helpers (kept for fallbacks and generic extraction)
# ---------------------------------------------------------------------------


def iter_dicts(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from iter_dicts(value)
    elif isinstance(node, list):
        for item in node:
            yield from iter_dicts(item)


def flatten_text(value: Any, limit: int = 1600) -> str:
    parts: list[str] = []

    def walk(node: Any) -> None:
        if len(" ".join(parts)) > limit:
            return
        if isinstance(node, str):
            parts.append(node)
        elif isinstance(node, (int, float)) and not isinstance(node, bool):
            parts.append(str(node))
        elif isinstance(node, dict):
            for item in node.values():
                walk(item)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(value)
    return normalize_text(" ".join(parts))[:limit]


def first_text(node: dict[str, Any], keys: tuple[str, ...]) -> str:
    lowered = {str(k).lower(): v for k, v in node.items()}
    for key in keys:
        value = lowered.get(key.lower())
        if isinstance(value, str):
            text = normalize_text(value)
            if text:
                return text
        elif isinstance(value, dict):
            nested = first_text(value, ("name", "title", "label"))
            if nested:
                return nested
    return ""


def is_pay_key(key: Any) -> bool:
    normalized = re.sub(r"[^a-z]", "", str(key).lower())
    return (
        normalized in PAY_KEY_NAMES
        or normalized.endswith(("pay", "salary", "wage"))
        or normalized.startswith("compensation")
        or "hourlyrate" in normalized
    )


def interval_suffix(interval: Any) -> str:
    return suffix_for_frequency(interval)


def numeric(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value) if value > 0 else None
    if isinstance(value, str):
        cleaned = value.replace(",", "").replace("$", "").strip()
        if re.fullmatch(r"\d+(?:\.\d+)?", cleaned):
            parsed = float(cleaned)
            return parsed if parsed > 0 else None
    return None


def pay_from_compensation(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return extract_pay(value)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return ""

    def walk(node: Any) -> str:
        if isinstance(node, str):
            return extract_pay(node)
        if isinstance(node, list):
            for item in node:
                found = walk(item)
                if found:
                    return found
            return ""
        if isinstance(node, dict):
            interval = (
                node.get("interval")
                or node.get("intervalType")
                or node.get("interval_type")
                or node.get("period")
                or node.get("payInterval")
            )
            min_value = numeric(
                node.get("minValue", node.get("min_value", node.get("min", node.get("minimum", node.get("minAmount")))))
            )
            max_value = numeric(
                node.get("maxValue", node.get("max_value", node.get("max", node.get("maximum", node.get("maxAmount")))))
            )
            if min_value is not None and (interval or max_value is not None):
                suffix = interval_suffix(interval)
                if max_value is not None and max_value >= min_value:
                    return f"${format_amount(min_value)}–${format_amount(max_value)}{suffix}"
                return f"${format_amount(min_value)}{suffix}"
            for item in node.values():
                found = walk(item)
                if found:
                    return found
        return ""

    found = walk(value)
    if found:
        return found
    return extract_pay(flatten_text(value))


def pay_from_dict(node: dict[str, Any]) -> str:
    for key, value in node.items():
        if is_pay_key(key):
            found = pay_from_compensation(value)
            if found:
                return found
    for key in DESCRIPTION_KEYS:
        value = node.get(key)
        if isinstance(value, str):
            found = extract_pay(value)
            if found:
                return found
    return ""


def record_to_raw(item: dict[str, Any], platform_key: str, base_url: str) -> dict[str, str] | None:
    title = clean_title(first_text(item, TITLE_KEYS))
    if not is_plausible_title(title):
        return None

    link_prefix = JSON_LINK_PREFIXES.get(platform_key, "")
    raw_url = ""
    lowered = {str(k).lower(): v for k, v in item.items()}
    for key in URL_KEYS:
        value = lowered.get(key.lower())
        if isinstance(value, str):
            candidate = normalize_text(value)
            if candidate.startswith(("http://", "https://")):
                raw_url = candidate
                break
            if candidate.startswith(("/", "./")):
                raw_url = urljoin(base_url, candidate)
                break
    if not raw_url:
        for key in SLUG_KEYS:
            value = lowered.get(key.lower())
            if isinstance(value, str):
                slug = normalize_text(value).strip("/")
                if re.fullmatch(r"[A-Za-z0-9._~-]{2,160}", slug) and link_prefix:
                    raw_url = link_prefix + slug
                    break
    if not raw_url:
        return None

    url = canonicalize_url(platform_key, raw_url)
    if not url or not is_valid_job_url(platform_key, url):
        return None

    description = ""
    for key in DESCRIPTION_KEYS:
        value = item.get(key)
        if isinstance(value, str) and normalize_text(value):
            description = normalize_text(value)[:1200]
            break
    location = first_text(item, LOCATION_KEYS)
    if location:
        description = f"{description} {location}".strip()

    return {
        "title": title,
        "url": url,
        "pay": pay_from_dict(item),
        "description": description or flatten_text(item, 800),
    }


def jobs_from_payload(payload: Any, platform_key: str, base_url: str) -> list[dict[str, str]]:
    raw: list[dict[str, str]] = []
    for node in iter_dicts(payload):
        lowered_keys = {str(k).lower() for k in node.keys()}
        if not any(key.lower() in lowered_keys for key in TITLE_KEYS):
            continue
        converted = record_to_raw(node, platform_key, base_url)
        if converted:
            raw.append(converted)
    return raw


def dom_items_to_raw(items: list[dict[str, Any]]) -> list[dict[str, str]]:
    raw: list[dict[str, str]] = []
    for item in items or []:
        title = clean_title(item.get("title"))
        url = normalize_text(item.get("url"))
        text = normalize_text(item.get("text"))
        if not title or not url:
            continue
        raw.append(
            {
                "title": title,
                "url": url,
                "pay": extract_pay(text),
                "description": text[:1400],
            }
        )
    return raw


class JsonCapture:
    """Collect XHR/fetch JSON payloads while a page loads."""

    def __init__(self, page: Any, max_payloads: int = 30) -> None:
        self.page = page
        self.max_payloads = max_payloads
        self.payloads: list[Any] = []
        page.on("response", self._on_response)

    def _on_response(self, response: Any) -> None:
        try:
            if len(self.payloads) >= self.max_payloads:
                return
            if response.request.resource_type not in ("xhr", "fetch"):
                return
            headers = response.headers or {}
            content_type = str(headers.get("content-type", "")).lower()
            if "json" not in content_type:
                return
            if response.status < 200 or response.status >= 300:
                return
            data = response.json()
            if data is not None:
                self.payloads.append(data)
        except Exception:
            return


# ---------------------------------------------------------------------------
# Playwright helpers
# ---------------------------------------------------------------------------


def new_page(context: Any) -> Any:
    page = context.new_page()
    page.set_default_timeout(NAVIGATION_TIMEOUT_MS)
    return page


def auto_scroll(page: Any, steps: int = MAX_SCROLL_STEPS) -> None:
    for _ in range(max(1, steps)):
        try:
            page.mouse.wheel(0, 1600)
            page.wait_for_timeout(400)
        except Exception:
            break


def collect_dom_links(page: Any, host_pattern: str, path_pattern: str) -> list[dict[str, str]]:
    items = page.evaluate(
        EXTRACT_LINKS_JS,
        {
            "hostPattern": host_pattern,
            "pathPattern": path_pattern,
            "excludeTitles": sorted(EXCLUDE_TITLES),
        },
    )
    return dom_items_to_raw(items if isinstance(items, list) else [])


def collect_payloads(payloads: list[Any], platform_key: str, base_url: str) -> list[dict[str, str]]:
    raw: list[dict[str, str]] = []
    for payload in payloads:
        try:
            raw.extend(jobs_from_payload(payload, platform_key, base_url))
        except Exception as exc:  # pragma: no cover - malformed payloads are expected
            LOGGER.debug("Skipping malformed %s JSON payload: %s", platform_key, exc)
    return raw


def navigate(page: Any, url: str, wait_ms: int = RENDER_WAIT_MS) -> bool:
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=NAVIGATION_TIMEOUT_MS)
        page.wait_for_timeout(wait_ms)
        return True
    except Exception as exc:
        LOGGER.warning("Navigation to %s failed: %s", url, exc)
        return False


# ---------------------------------------------------------------------------
# Platform scrapers
# ---------------------------------------------------------------------------

# --- Mercor -----------------------------------------------------------------


def mercor_item_to_raw(item: Any) -> dict[str, str] | None:
    if not isinstance(item, dict):
        return None
    title = clean_title(item.get("title"))
    listing_id = normalize_text(item.get("listingId") or item.get("id"))
    if not title or not re.fullmatch(r"list_[A-Za-z0-9_-]+", listing_id):
        return None
    pay = format_range_pay(item.get("rateMin"), item.get("rateMax"), suffix_for_frequency(item.get("payRateFrequency")))
    if not pay:
        pay = extract_pay(item.get("title"))
    frequency = normalize_text(item.get("payRateFrequency")).replace("_", " ").replace("-", " ")
    description = normalize_text(f"{title}. Pay: {pay}." if pay else f"{title}.")
    if frequency:
        description = normalize_text(f"{description} Pay period: {frequency}.")
    return {
        "title": title,
        "url": f"https://work.mercor.com/jobs/{listing_id}",
        "pay": pay,
        "description": description,
        "posted_at": item.get("postedAt") or item.get("createdAt") or "",
    }


def mercor_explore_to_raw(item: Any) -> dict[str, str] | None:
    if not isinstance(item, dict):
        return None
    if item.get("deletedAt") or item.get("isPrivate") is True or item.get("disableApplications") is True:
        return None
    status = normalize_text(item.get("status")).lower()
    if status and status not in ("active", "open", "published"):
        return None
    title = clean_title(item.get("title"))
    listing_id = normalize_text(item.get("listingId") or item.get("id"))
    if not title or not re.fullmatch(r"list_[A-Za-z0-9_-]+", listing_id):
        return None
    pay = format_range_pay(
        item.get("rateMin"),
        item.get("rateMax"),
        suffix_for_frequency(item.get("payRateFrequency")),
    )
    if not pay:
        pay = extract_pay(item.get("title"))
    description = normalize_text(item.get("description") or "")[:1400]
    location_parts: list[str] = []
    for key in ("location", "workArrangement", "locationType"):
        value = normalize_text(item.get(key))
        if value:
            location_parts.append(value)
    eligible = item.get("eligibleLocation") or item.get("eligibleResidenceLocation")
    if isinstance(eligible, list):
        values = [str(value).strip() for value in eligible if str(value).strip()]
        if len(values) >= 20:
            location_parts.append("Worldwide")
        else:
            location_parts.extend(values)
    elif isinstance(eligible, str) and eligible.strip():
        location_parts.append(eligible.strip())
    location = normalize_text(" ".join(location_parts))[:300]
    return {
        "title": title,
        "url": f"https://work.mercor.com/jobs/{listing_id}",
        "pay": pay,
        "description": description,
        "location": location,
        "posted_at": item.get("postedAt") or item.get("createdAt") or "",
    }


def mercor_jobs_from_payloads(payloads: list[Any]) -> list[dict[str, str]]:
    seen_urls: set[str] = set()
    raw: list[dict[str, str]] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for key in ("latestJobs", "talentNetworkJobs", "latestRoles"):
                value = node.get(key)
                if isinstance(value, list):
                    for item in value:
                        converted = mercor_item_to_raw(item)
                        if converted and converted["url"] not in seen_urls:
                            seen_urls.add(converted["url"])
                            raw.append(converted)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for payload in payloads:
        walk(payload)
    return raw


def mercor_explore_parse(listings: list[Any]) -> list[dict[str, str]]:
    raw: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in listings:
        converted = mercor_explore_to_raw(item)
        if converted and converted["url"] not in seen:
            seen.add(converted["url"])
            raw.append(converted)
    return raw


def mercor_homepage_fallback(page: Any) -> list[dict[str, str]]:
    if not navigate(page, "https://www.mercor.com/", wait_ms=4000):
        return []
    try:
        page.wait_for_selector("#__NEXT_DATA__", state="attached", timeout=8000)
    except Exception:
        pass
    next_data = page.evaluate(
        """() => {
            const el = document.getElementById('__NEXT_DATA__');
            if (!el || !el.textContent) return null;
            try { return JSON.parse(el.textContent); } catch (e) { return null; }
        }"""
    )
    build_id = next_data.get("buildId") if isinstance(next_data, dict) else None
    payloads: list[Any] = []
    if isinstance(next_data, dict):
        payloads.append(next_data)
    if isinstance(build_id, str) and build_id:
        for route in ("experts", "index"):
            data = page.evaluate(
                """async ({ buildId, route }) => {
                    try {
                        const res = await fetch('/_next/data/' + buildId + '/' + route + '.json', {
                            headers: { accept: 'application/json' }
                        });
                        if (!res.ok) return null;
                        return await res.json();
                    } catch (e) {
                        return null;
                    }
                }""",
                {"buildId": build_id, "route": route},
            )
            if isinstance(data, dict):
                payloads.append(data)
    return mercor_jobs_from_payloads(payloads)


def scrape_mercor(context: Any) -> list[dict[str, str]]:
    raw: list[dict[str, str]] = []
    listings: list[Any] = []
    captured: list[list[Any]] = []
    page = new_page(context)

    def on_response(response: Any) -> None:
        try:
            if "listings-explore-page" not in response.url or response.status != 200:
                return
            payload = response.json()
            items = payload.get("listings") if isinstance(payload, dict) else None
            if isinstance(items, list) and items:
                captured.append(items)
        except Exception:
            return

    page.on("response", on_response)
    try:
        if navigate(page, "https://work.mercor.com/explore", wait_ms=4000):
            for _ in range(14):
                if captured:
                    break
                page.wait_for_timeout(500)
            if not captured:
                fetched = page.evaluate(
                    """async () => {
                        try {
                            const res = await fetch('https://aws.api.mercor.com/work/listings-explore-page', {
                                headers: { accept: 'application/json', 'x-requested-with': 'XMLHttpRequest' }
                            });
                            if (!res.ok) return null;
                            return await res.json();
                        } catch (e) {
                            return null;
                        }
                    }"""
                )
                items = fetched.get("listings") if isinstance(fetched, dict) else None
                if isinstance(items, list) and items:
                    captured.append(items)
            if captured:
                listings = max(captured, key=len)
                raw = mercor_explore_parse(listings)
                LOGGER.info(
                    "Mercor: explore API returned %d listings, parsed %d jobs",
                    len(listings),
                    len(raw),
                )

        homepage_raw: list[dict[str, str]] = []
        if len(raw) < 5:
            homepage_raw = mercor_homepage_fallback(page)
            LOGGER.info("Mercor: homepage fallback parsed %d jobs", len(homepage_raw))
            if navigate(page, "https://work.mercor.com/explore", wait_ms=4500):
                for _ in range(12):
                    latest_len = max((len(items) for items in captured), default=0)
                    if latest_len > len(listings):
                        break
                    page.wait_for_timeout(500)
                latest = max(captured, key=len) if captured else []
                if len(latest) > len(listings):
                    listings = latest
                    raw = mercor_explore_parse(listings)
                    LOGGER.info(
                        "Mercor: explore API retry returned %d listings, parsed %d jobs",
                        len(listings),
                        len(raw),
                    )
            if len(raw) < 5 and homepage_raw:
                raw.extend(homepage_raw)

        if len(raw) < 5:
            auto_scroll(page, MAX_SCROLL_STEPS)
            dom_raw = collect_dom_links(
                page,
                host_pattern=r"(?:^|\.)mercor\.com$",
                path_pattern=r"^/jobs/list_[A-Za-z0-9_-]+",
            )
            if dom_raw:
                raw.extend(dom_raw)
    finally:
        page.close()
    return raw


# --- Micro1 -----------------------------------------------------------------


def format_range_dict(value: Any, suffix: str) -> str:
    if not isinstance(value, dict):
        return ""
    return format_range_pay(value.get("min"), value.get("max"), suffix)


def format_micro1_pay(row: dict[str, Any]) -> str:
    tags = {str(tag).strip().lower() for tag in (row.get("job_tags") or []) if str(tag).strip()}
    yearly = format_range_dict(row.get("ideal_yearly_compensation"), "/yr")
    hourly_data = row.get("ideal_hourly_rate")
    hourly = format_range_dict(hourly_data, "/hr")
    hourly_high = numeric(hourly_data.get("max")) if isinstance(hourly_data, dict) else None
    if yearly and ("core team" in tags or (hourly_high is not None and hourly_high >= 1000)):
        return yearly
    if hourly:
        return hourly
    low = numeric(row.get("ideal_monthly_salary_min"))
    high = numeric(row.get("ideal_monthly_salary_max"))
    if low is not None or high is not None:
        low = low if low is not None else high
        high = high if high is not None else low
        if low == high:
            return f"${format_amount(low)}/mo"
        return f"${format_amount(low)}–${format_amount(high)}/mo"
    return yearly


def micro1_rows_to_raw(rows: Any) -> list[dict[str, str]]:
    raw: list[dict[str, str]] = []
    if not isinstance(rows, list):
        return raw
    for row in rows:
        if not isinstance(row, dict):
            continue
        raw_tags = row.get("job_tags") if isinstance(row.get("job_tags"), list) else []
        if any(str(tag).strip().lower() == "core team" for tag in raw_tags):
            continue
        title = clean_title(row.get("job_name") or row.get("title"))
        job_id = normalize_text(row.get("job_id"))
        url = normalize_text(row.get("apply_url"))
        if not url and job_id:
            url = f"https://jobs.micro1.ai/post/{job_id}"
        if not title or not url:
            continue
        skills = " ".join(str(skill) for skill in row.get("skills") or [] if skill)
        tags = " ".join(str(tag) for tag in row.get("job_tags") or [] if tag)
        domain = normalize_text(row.get("domain_slug")).replace("-", " ")
        parts: list[str] = []
        if domain:
            parts.append(f"Domain: {domain}.")
        if skills:
            parts.append(f"Skills: {skills}.")
        if tags:
            parts.append(f"Tags: {tags}.")
        for label, key in (("Job type", "job_type"), ("Location", "location_type"), ("Engagement", "engagement_type")):
            value = normalize_text(row.get(key))
            if value:
                parts.append(f"{label}: {value.replace('_', ' ')}.")
        description = normalize_text(" ".join(parts))[:1200]
        raw.append(
            {
                "title": title,
                "url": url,
                "pay": format_micro1_pay(row),
                "description": description,
                "posted_at": row.get("date_posted") or "",
            }
        )
    return raw


def fetch_micro1_jobs() -> list[dict[str, str]]:
    try:
        import requests
    except Exception as exc:  # pragma: no cover
        LOGGER.warning("Micro1: requests unavailable: %s", exc)
        return []
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Origin": "https://www.micro1.ai",
        "Referer": "https://www.micro1.ai/experts/opportunities",
    }
    session = requests.Session()
    rows: list[dict[str, Any]] = []
    for page_number in range(1, MICRO1_MAX_PAGES + 1):
        url = f"{MICRO1_API_URL}?page={page_number}&limit={MICRO1_PAGE_SIZE}&keyword="
        try:
            response = session.post(
                url,
                headers=headers,
                json={"action": "get_all_jobs", "filters": {"type": ["EXPERT"]}},
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:
            LOGGER.warning("Micro1: API page %d failed: %s", page_number, exc)
            break
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, list) or not data:
            break
        rows.extend(item for item in data if isinstance(item, dict))
        try:
            total = int(payload.get("total") or 0)
        except (TypeError, ValueError):
            total = 0
        if total and len(rows) >= total:
            break
        if len(data) < MICRO1_PAGE_SIZE:
            break
    LOGGER.info("Micro1: API returned %d raw listings", len(rows))
    return micro1_rows_to_raw(rows)


NEXT_FLIGHT_PUSH_RE = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', re.DOTALL)


def decode_next_flight(page_html: str) -> str:
    chunks: list[str] = []
    for match in NEXT_FLIGHT_PUSH_RE.finditer(page_html):
        try:
            chunk = json.loads(match.group(1))
        except Exception:
            continue
        if isinstance(chunk, str):
            chunks.append(chunk)
    if chunks:
        return "".join(chunks)
    return page_html.replace('\\"', '"')


def extract_embedded_field(text: str, key: str) -> Any:
    marker = f'"{key}":'
    index = text.find(marker)
    if index == -1:
        return None
    start = index + len(marker)
    while start < len(text) and text[start] in " \t\r\n":
        start += 1
    try:
        value, _ = json.JSONDecoder().raw_decode(text, start)
        return value
    except Exception:
        return None


def micro1_page_to_raw(url: str, page_html: str) -> dict[str, str] | None:
    flight = decode_next_flight(page_html)
    title_value = extract_embedded_field(flight, "job_role_name")
    title = title_value if isinstance(title_value, str) else ""
    if not title:
        match = re.search(r"<title>(.*?)</title>", page_html, re.S | re.IGNORECASE)
        if match:
            title = html.unescape(match.group(1)).split("| Apply on Job")[0]
    title = clean_title(title)
    if not title:
        return None
    status = extract_embedded_field(flight, "job_status")
    if isinstance(status, str) and status.strip() and status.strip().lower() not in ("open", "active", "published"):
        return None
    pay = format_micro1_pay(
        {
            "ideal_hourly_rate": extract_embedded_field(flight, "ideal_hourly_rate"),
            "ideal_monthly_salary_min": extract_embedded_field(flight, "ideal_monthly_salary_min"),
            "ideal_monthly_salary_max": extract_embedded_field(flight, "ideal_monthly_salary_max"),
            "ideal_yearly_compensation": extract_embedded_field(flight, "ideal_yearly_compensation"),
            "job_tags": extract_embedded_field(flight, "job_tags") or [],
        }
    )
    skills_value = extract_embedded_field(flight, "required_skills")
    tags_value = extract_embedded_field(flight, "job_tags")
    if isinstance(tags_value, list) and any(str(tag).strip().lower() == "core team" for tag in tags_value):
        return None
    skills = " ".join(str(skill) for skill in skills_value if skill) if isinstance(skills_value, list) else ""
    tags = " ".join(str(tag) for tag in tags_value if tag) if isinstance(tags_value, list) else ""
    description_value = extract_embedded_field(flight, "description")
    lead = strip_html(description_value)[:400] if isinstance(description_value, str) else ""
    domain = normalize_text(extract_embedded_field(flight, "domain_slug")).replace("-", " ")
    parts: list[str] = []
    if lead:
        parts.append(lead)
    if domain:
        parts.append(f"Domain: {domain}.")
    if skills:
        parts.append(f"Skills: {skills}.")
    if tags:
        parts.append(f"Tags: {tags}.")
    description = normalize_text(" ".join(parts))[:1200]
    return {
        "title": title,
        "url": url,
        "pay": pay,
        "description": description,
        "posted_at": extract_embedded_field(flight, "create_datetime") or "",
    }


def micro1_proxy_url(url: str) -> str:
    try:
        parts = urlsplit(url)
    except ValueError:
        return ""
    if parts.hostname != "jobs.micro1.ai":
        return ""
    return f"{MICRO1_PROXY_BASE}{parts.path}{MICRO1_PROXY_QUERY}"


def fetch_micro1_sitemap_urls() -> list[str]:
    try:
        import requests
    except Exception as exc:  # pragma: no cover
        LOGGER.warning("Micro1: requests unavailable for sitemap fallback: %s", exc)
        return []
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/xml,text/xml,text/html,application/xhtml+xml,*/*;q=0.8",
    }
    candidates = [
        MICRO1_SITEMAP_URL,
        f"{MICRO1_WAYBACK_SAVE_PREFIX}{MICRO1_SITEMAP_URL}",
        f"{MICRO1_WAYBACK_LATEST_PREFIX}{MICRO1_SITEMAP_URL}",
    ]
    for candidate in candidates:
        try:
            response = requests.get(candidate, headers=headers, timeout=40)
            response.raise_for_status()
            locations = re.findall(r"<loc>\s*([^<]+?)\s*</loc>", response.text)
            post_urls = [location.strip() for location in locations if "/post/" in location]
            if post_urls:
                LOGGER.info("Micro1: sitemap fetched via %s (%d posts)", candidate, len(post_urls))
                return post_urls[:MICRO1_SITEMAP_LIMIT]
            LOGGER.warning("Micro1: sitemap source %s returned no post URLs", candidate)
        except Exception as exc:
            LOGGER.warning("Micro1: sitemap source %s failed: %s", candidate, exc)
    return []


def fetch_micro1_from_sitemap() -> list[dict[str, str]]:
    try:
        import requests
    except Exception as exc:  # pragma: no cover
        LOGGER.warning("Micro1: requests unavailable for sitemap fallback: %s", exc)
        return []
    post_urls = fetch_micro1_sitemap_urls()
    if not post_urls:
        return []
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    use_proxy = False
    try:
        probe = requests.get(post_urls[0], headers=headers, timeout=REQUEST_TIMEOUT)
        probe.raise_for_status()
    except Exception:
        use_proxy = True
        LOGGER.info("Micro1: direct job pages blocked; using translate proxy for %d pages", len(post_urls))

    def fetch_one(url: str) -> dict[str, str] | None:
        target = micro1_proxy_url(url) if use_proxy else url
        if not target:
            return None
        for attempt in range(2):
            try:
                page_response = requests.get(target, headers=headers, timeout=REQUEST_TIMEOUT)
                page_response.raise_for_status()
                parsed = micro1_page_to_raw(url, page_response.text)
                if parsed:
                    return parsed
            except Exception:
                if attempt == 0:
                    time.sleep(0.4)
        return None

    raw: list[dict[str, str]] = []
    workers = max(1, MICRO1_SITEMAP_WORKERS)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        for item in executor.map(fetch_one, post_urls):
            if item:
                raw.append(item)
    LOGGER.info("Micro1: sitemap fallback parsed %d jobs from %d pages (proxy=%s)", len(raw), len(post_urls), use_proxy)
    return raw


def scrape_micro1(context: Any) -> list[dict[str, str]]:
    raw = fetch_micro1_jobs()
    if raw:
        return raw
    LOGGER.warning("Micro1: API unavailable or empty; trying sitemap fallback")
    raw = fetch_micro1_from_sitemap()
    if raw:
        return raw
    LOGGER.warning("Micro1: sitemap unavailable or empty; trying Playwright fallback")
    raw = []
    captured_rows: list[dict[str, Any]] = []
    page = new_page(context)

    def on_response(response: Any) -> None:
        try:
            if "/job/portal" not in response.url or response.status != 200:
                return
            payload = response.json()
            data = payload.get("data") if isinstance(payload, dict) else None
            if isinstance(data, list):
                captured_rows.extend(item for item in data if isinstance(item, dict))
        except Exception:
            return

    page.on("response", on_response)
    try:
        if navigate(page, "https://www.micro1.ai/experts/opportunities", wait_ms=4000):
            auto_scroll(page, MAX_SCROLL_STEPS)
            page.wait_for_timeout(1500)
            raw.extend(micro1_rows_to_raw(captured_rows))
            if not raw:
                raw.extend(
                    collect_dom_links(
                        page,
                        host_pattern=r"(?:^|\.)micro1\.ai$",
                        path_pattern=r"^/post/[^/]+",
                    )
                )
    finally:
        page.close()
    return raw


# --- Begun ------------------------------------------------------------------


def begun_items_to_raw(items: Any) -> list[dict[str, str]]:
    raw: list[dict[str, str]] = []
    if not isinstance(items, list):
        return raw
    for item in items:
        if not isinstance(item, dict):
            continue
        title = normalize_text(item.get("public_name") or item.get("title"))
        title = re.sub(r"^Expert Opportunity\s*[-–—:]\s*", "", title, flags=re.IGNORECASE).strip()
        title = re.sub(r"\s*\([^)]*\$[^)]*\)\s*$", "", title).strip()
        title = clean_title(title)
        slug = normalize_text(item.get("page_slug"))
        if not title or not slug or not re.fullmatch(r"[A-Za-z0-9._-]+", slug):
            continue
        description = strip_html(item.get("description"))
        pay = (
            extract_pay(item.get("public_subtitle"))
            or extract_pay(item.get("title"))
            or extract_pay_from_description(description)
        )
        raw.append(
            {
                "title": title,
                "url": f"https://app.begun.com/opportunities/{slug}",
                "pay": pay,
                "description": description[:1200],
            }
        )
    return raw


def fetch_begun_jobs() -> list[dict[str, str]]:
    try:
        import requests
    except Exception as exc:  # pragma: no cover
        LOGGER.warning("Begun: requests unavailable: %s", exc)
        return []
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    session = requests.Session()
    unique: dict[str, dict[str, Any]] = {}
    for index in range(BEGUN_SAMPLE_REQUESTS):
        try:
            response = session.get(
                BEGUN_FEATURED_URL,
                params={"limit": BEGUN_SAMPLE_LIMIT, "_": int(time.time() * 1000) + index},
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            data = response.json()
        except Exception as exc:
            LOGGER.warning("Begun: featured request %d failed: %s", index + 1, exc)
            continue
        if isinstance(data, list):
            for item in data:
                if not isinstance(item, dict):
                    continue
                slug = normalize_text(item.get("page_slug"))
                if slug and slug not in unique:
                    unique[slug] = item
        if index + 1 < BEGUN_SAMPLE_REQUESTS:
            time.sleep(BEGUN_REQUEST_DELAY)
    LOGGER.info("Begun: %d featured requests -> %d unique opportunities", BEGUN_SAMPLE_REQUESTS, len(unique))
    return begun_items_to_raw(list(unique.values()))


def scrape_begun(context: Any) -> list[dict[str, str]]:
    raw = fetch_begun_jobs()
    if raw:
        return raw
    LOGGER.warning("Begun: API unavailable or empty; trying Playwright fallback")
    raw = []
    page = new_page(context)
    try:
        if navigate(page, "https://app.begun.com/opportunity", wait_ms=3000):
            try:
                page.get_by_text("Featured opportunities", exact=False).first.click(timeout=5000)
                page.wait_for_timeout(2500)
            except Exception:
                pass
            data = page.evaluate(
                """async () => {
                    try {
                        const res = await fetch('https://pollen.begun.com/agent/opportunities/featured?limit=5');
                        if (!res.ok) return null;
                        return await res.json();
                    } catch (e) {
                        return null;
                    }
                }"""
            )
            if isinstance(data, list):
                raw.extend(begun_items_to_raw(data))
            if not raw:
                raw.extend(
                    collect_dom_links(
                        page,
                        host_pattern=r"(?:^|\.)begun\.com$",
                        path_pattern=r"^/opportunities/[^/]+$",
                    )
                )
    finally:
        page.close()
    return raw


# --- Turing -----------------------------------------------------------------


def turing_location_text(places: Any) -> str:
    if not isinstance(places, list):
        return ""
    cleaned = [str(place).strip() for place in places if str(place).strip()]
    if not cleaned:
        return ""
    continents = {place for place in cleaned if place.lower() in CONTINENT_NAMES}
    if len(continents) >= 2 or len(cleaned) >= 15:
        return "Worldwide"
    return " ".join(cleaned)


def format_turing_pay(job: dict[str, Any]) -> str:
    model = str(job.get("paymentModel") or "").lower()
    amount: Any = None
    suffix = ""
    if "hour" in model:
        amount, suffix = job.get("maxHourlyRate"), "/hr"
    elif "task" in model:
        amount, suffix = job.get("maxTaskRate"), "/task"
    if amount is None and job.get("maxHourlyRate") is not None:
        amount, suffix = job.get("maxHourlyRate"), "/hr"
    if amount is None and job.get("maxTaskRate") is not None:
        amount, suffix = job.get("maxTaskRate"), "/task"
    if amount is None:
        return ""
    money = format_money(amount)
    return f"{money}{suffix}" if money else ""


def turing_job_to_raw(job: Any) -> dict[str, str] | None:
    if not isinstance(job, dict):
        return None
    title = clean_title(job.get("title"))
    job_id = job.get("id")
    if not title or job_id is None:
        return None
    description = strip_html(job.get("description") or "")
    one_liner = strip_html(job.get("oneLinerDescription") or "")
    skills = " ".join(
        str(skill.get("skillName") or "") for skill in (job.get("skills") or []) if isinstance(skill, dict)
    )
    parts = [
        one_liner,
        description,
        str(job.get("roleGroup") or ""),
        skills,
        str(job.get("engagementType") or ""),
        str(job.get("locationType") or ""),
    ]
    return {
        "title": title,
        "url": f"https://work.turing.com/jobs?jobId={job_id}",
        "pay": format_turing_pay(job),
        "description": normalize_text(" ".join(parts))[:1400],
        "location": turing_location_text(job.get("places")),
        "posted_at": job.get("createdDate") or "",
    }


def turing_rows_to_raw(rows: Any) -> list[dict[str, str]]:
    raw: list[dict[str, str]] = []
    if not isinstance(rows, list):
        return raw
    for row in rows:
        converted = turing_job_to_raw(row)
        if converted:
            raw.append(converted)
    return raw


def fetch_turing_jobs() -> list[dict[str, str]]:
    try:
        import requests
    except Exception as exc:  # pragma: no cover
        LOGGER.warning("Turing: requests unavailable: %s", exc)
        return []
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Origin": "https://work.turing.com",
        "Referer": "https://work.turing.com/jobs",
    }
    session = requests.Session()
    base_payload = {
        "searchQuery": "",
        "expertise": [],
        "location": [],
        "engagement": [],
        "paymentModel": [],
        "place": [],
        "priorityOnly": False,
        "recentOnly": False,
        "payMin": None,
        "payMax": None,
        "pageSize": TURING_PAGE_SIZE,
        "sortingCriteria": "priority",
    }
    rows: list[dict[str, Any]] = []
    seen_ids: set[Any] = set()
    for page_number in range(1, TURING_MAX_PAGES + 1):
        try:
            response = session.post(
                TURING_JOBS_API_URL,
                headers=headers,
                json=dict(base_payload, pageNumber=page_number),
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:
            LOGGER.warning("Turing: API page %d failed: %s", page_number, exc)
            break
        jobs = payload.get("jobs") if isinstance(payload, dict) else None
        if not isinstance(jobs, list) or not jobs:
            break
        added = 0
        for job in jobs:
            if not isinstance(job, dict) or job.get("id") in seen_ids:
                continue
            seen_ids.add(job.get("id"))
            rows.append(job)
            added += 1
        try:
            total = int(payload.get("totalCount") or 0)
        except (TypeError, ValueError):
            total = 0
        if added == 0:
            break
        if total and len(rows) >= total:
            break
        if len(jobs) < TURING_PAGE_SIZE:
            break
    LOGGER.info("Turing: API returned %d raw listings", len(rows))
    return turing_rows_to_raw(rows)


def scrape_turing(context: Any) -> list[dict[str, str]]:
    raw = fetch_turing_jobs()
    if raw:
        return raw
    LOGGER.warning("Turing: API unavailable or empty; trying Playwright fallback")
    raw = []
    captured: list[dict[str, Any]] = []
    page = new_page(context)

    def on_response(response: Any) -> None:
        try:
            if "/api/jobs/all" not in response.url or response.status != 200:
                return
            payload = response.json()
            jobs = payload.get("jobs") if isinstance(payload, dict) else None
            if isinstance(jobs, list):
                captured.extend(job for job in jobs if isinstance(job, dict))
        except Exception:
            return

    page.on("response", on_response)
    try:
        if navigate(page, "https://work.turing.com/jobs", wait_ms=5000):
            auto_scroll(page, 4)
            page.wait_for_timeout(2000)
            raw = turing_rows_to_raw(captured)
    finally:
        page.close()
    return raw


# --- Terac ------------------------------------------------------------------


def terac_items_from_list_payload(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list) and payload and isinstance(payload[0], dict):
        result = payload[0].get("result")
        if isinstance(result, dict):
            data = result.get("data")
            if isinstance(data, dict) and isinstance(data.get("items"), list):
                return [item for item in data["items"] if isinstance(item, dict)]
    return []


def terac_rates_from_payload(payload: Any) -> dict[str, dict[str, Any]]:
    rates: dict[str, dict[str, Any]] = {}
    data: Any = None
    if isinstance(payload, list) and payload and isinstance(payload[0], dict):
        result = payload[0].get("result")
        if isinstance(result, dict):
            data = result.get("data")
    elif isinstance(payload, dict):
        data = payload.get("data")
    if isinstance(data, list):
        for rate in data:
            if isinstance(rate, dict) and rate.get("studyId"):
                rates[str(rate["studyId"])] = rate
    return rates


def terac_rows_to_raw(items: Any, rates: dict[str, dict[str, Any]] | None = None) -> list[dict[str, str]]:
    raw: list[dict[str, str]] = []
    if not isinstance(items, list):
        return raw
    rate_map = rates or {}
    for item in items:
        if not isinstance(item, dict):
            continue
        title = clean_title(item.get("title"))
        token = normalize_text(item.get("token"))
        if not title or not token or not re.fullmatch(r"[A-Za-z0-9_-]+", token):
            continue
        rate = rate_map.get(str(item.get("studyId") or "")) or {}
        pay = format_pay_with_frequency(
            rate.get("rateUsd"),
            rate.get("payRateFrequency") or item.get("payRateFrequency"),
        )
        tags = " ".join(str(tag) for tag in item.get("tags") or [] if tag)
        parts = [
            item.get("shortDescription") or "",
            tags,
            item.get("category") or "",
            item.get("opportunityType") or "",
            item.get("workMode") or "",
            item.get("location") or "",
        ]
        raw.append(
            {
                "title": title,
                "url": f"https://terac.com/opportunities/{token}",
                "pay": pay,
                "description": normalize_text(" ".join(str(part) for part in parts if part))[:1200],
                "posted_at": item.get("publishedAt") or item.get("createdAt") or "",
            }
        )
    return raw


def terac_list_url() -> str:
    list_input = quote(json.dumps({"0": {"limit": TERAC_LIST_LIMIT}}), safe="")
    return f"{TERAC_API_BASE}/opportunityListing.listPublicListings?batch=1&input={list_input}"


def terac_rates_url(study_ids: list[str]) -> str:
    rates_input = quote(json.dumps({"0": {"studyIds": study_ids}}), safe="")
    return f"{TERAC_API_BASE}/opportunityListing.getAdvertisedRates?batch=1&input={rates_input}"


def fetch_terac_jobs() -> list[dict[str, str]]:
    try:
        import requests
    except Exception as exc:  # pragma: no cover
        LOGGER.warning("Terac: requests unavailable: %s", exc)
        return []
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    session = requests.Session()
    response = session.get(terac_list_url(), headers=headers, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    items = terac_items_from_list_payload(response.json())
    if not items:
        return []
    study_ids = [str(item.get("studyId")) for item in items if item.get("studyId")]
    rates: dict[str, dict[str, Any]] = {}
    if study_ids:
        try:
            rates_response = session.get(terac_rates_url(study_ids), headers=headers, timeout=REQUEST_TIMEOUT)
            rates_response.raise_for_status()
            rates = terac_rates_from_payload(rates_response.json())
        except Exception as exc:
            LOGGER.warning("Terac: advertised rate lookup failed: %s", exc)
    LOGGER.info("Terac: API returned %d raw listings", len(items))
    return terac_rows_to_raw(items, rates)


def scrape_terac(context: Any) -> list[dict[str, str]]:
    try:
        raw = fetch_terac_jobs()
        if raw:
            return raw
    except Exception as exc:
        LOGGER.warning("Terac: API request failed: %s", exc)
    LOGGER.warning("Terac: falling back to Playwright")
    raw = []
    captured_items: list[dict[str, Any]] = []
    captured_rates: dict[str, dict[str, Any]] = {}
    page = new_page(context)

    def on_response(response: Any) -> None:
        try:
            if response.status != 200:
                return
            if "listPublicListings" in response.url:
                captured_items.extend(terac_items_from_list_payload(response.json()))
            elif "getAdvertisedRates" in response.url:
                captured_rates.update(terac_rates_from_payload(response.json()))
        except Exception:
            return

    page.on("response", on_response)
    try:
        if navigate(page, "https://terac.com/opportunities", wait_ms=4000):
            auto_scroll(page, 2)
            page.wait_for_timeout(1000)
            raw = terac_rows_to_raw(captured_items, captured_rates)
            if not raw:
                raw = collect_dom_links(
                    page,
                    host_pattern=r"(?:^|\.)terac\.com$",
                    path_pattern=r"^/opportunities/[A-Za-z0-9_-]+$",
                )
    finally:
        page.close()
    return raw


SCRAPERS: dict[str, Callable[[Any], list[dict[str, str]]]] = {
    "mercor": scrape_mercor,
    "micro1": scrape_micro1,
    "begun": scrape_begun,
    "turing": scrape_turing,
    "terac": scrape_terac,
}


# ---------------------------------------------------------------------------
# Normalization pipeline
# ---------------------------------------------------------------------------


def build_job(
    platform_key: str,
    raw: dict[str, Any],
    now: str,
    previous_posted: dict[str, str] | None = None,
) -> tuple[dict[str, Any], tuple[bool, int]] | None:
    title = clean_title(raw.get("title"))
    if not is_plausible_title(title):
        return None

    raw_url = raw.get("url")
    if not isinstance(raw_url, str) or not raw_url.strip():
        return None
    source_url = canonicalize_url(platform_key, raw_url.strip())
    if not source_url or not is_valid_job_url(platform_key, source_url):
        return None

    description = normalize_text(str(raw.get("description") or "")) + " " + normalize_text(str(raw.get("location") or ""))
    description = normalize_text(description)[:1400]
    url_words = unquote(urlsplit(source_url).path).replace("-", " ").replace("_", " ").replace("/", " ")
    text_for_tags = f"{title} {description} {url_words}"

    category_slug = detect_category_for_job(title, text_for_tags)
    region_slug = detect_region(text_for_tags)
    pay = normalize_pay(raw.get("pay")) or extract_pay_from_description(description) or PAY_FALLBACK
    brief = brief_description(description)
    apply_url, stored_source_url = apply_affiliate(source_url, platform_key)

    job_id = make_job_id(platform_key, title, source_url)
    posted_at = (
        (previous_posted or {}).get(job_id)
        or normalize_timestamp(raw.get("posted_at"))
        or now
    )
    platform = PLATFORMS[platform_key]
    job: dict[str, Any] = {
        "id": job_id,
        "title": title,
        "platform": platform["name"],
        "platform_slug": platform["slug"],
        "category": CATEGORIES[category_slug],
        "category_slug": category_slug,
        "region": REGIONS[region_slug],
        "region_slug": region_slug,
        "pay": pay,
        "description": brief,
        "apply_url": apply_url,
        "source_url": stored_source_url,
        "posted_at": posted_at,
        "updated_at": now,
    }
    score = (pay != PAY_FALLBACK, len(description))
    return job, score


def normalize_fresh_jobs(
    raw_by_platform: dict[str, list[dict[str, Any]]],
    now: str,
    existing: list[dict[str, Any]] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    previous_posted: dict[str, str] = {}
    for job in existing or []:
        if not isinstance(job, dict) or not job.get("id"):
            continue
        stamp = normalize_timestamp(job.get("posted_at"))
        if stamp:
            previous_posted[str(job["id"])] = stamp
    fresh: dict[str, list[dict[str, Any]]] = {key: [] for key in PLATFORM_ORDER}
    for platform_key in PLATFORM_ORDER:
        chosen: dict[tuple[str, str, str], tuple[dict[str, Any], tuple[bool, int]]] = {}
        for raw in raw_by_platform.get(platform_key) or []:
            if not isinstance(raw, dict):
                continue
            try:
                built = build_job(platform_key, raw, now, previous_posted)
            except Exception as exc:  # pragma: no cover - defensive per-record guard
                LOGGER.debug("Skipping malformed %s record: %s", platform_key, exc)
                continue
            if not built:
                continue
            job, score = built
            dedup_key = (platform_key, str(job["title"]).lower(), str(job["source_url"]))
            if dedup_key not in chosen or score > chosen[dedup_key][1]:
                chosen[dedup_key] = (job, score)
        fresh[platform_key] = [job for job, _ in chosen.values()]
    return fresh


def is_valid_stored_job(job: Any) -> bool:
    if not isinstance(job, dict):
        return False
    required = (
        "id",
        "title",
        "platform",
        "platform_slug",
        "category",
        "category_slug",
        "region",
        "region_slug",
        "pay",
        "apply_url",
        "updated_at",
    )
    return all(isinstance(job.get(field), str) and job.get(field) for field in required)


def sort_jobs(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    def sort_key(job: dict[str, Any]) -> tuple[str, str, str]:
        return (
            str(job.get("posted_at") or job.get("updated_at") or ""),
            str(job.get("updated_at") or ""),
            str(job.get("title") or "").lower(),
        )

    return sorted(jobs, key=sort_key, reverse=True)


def load_existing(output_path: Any) -> list[dict[str, Any]]:
    try:
        with open(output_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, list):
            return [job for job in data if isinstance(job, dict)]
        LOGGER.warning("Existing %s is not a JSON array; ignoring it", output_path)
    except FileNotFoundError:
        LOGGER.info("No existing job file at %s", output_path)
    except Exception as exc:
        LOGGER.warning("Could not parse existing %s: %s", output_path, exc)
    return []


def write_jobs_if_changed(output_path: Any, jobs: list[dict[str, Any]]) -> bool:
    serialized = json.dumps(jobs, indent=2, ensure_ascii=False) + "\n"
    try:
        previous = output_path.read_text(encoding="utf-8")
    except Exception:
        previous = ""
    if serialized == previous:
        LOGGER.info("jobs.json is already up to date (%d jobs)", len(jobs))
        return False
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(serialized, encoding="utf-8")
    LOGGER.info("Wrote %d jobs to %s", len(jobs), output_path)
    return True


def run_playwright_scrapers() -> dict[str, list[dict[str, Any]]]:
    from playwright.sync_api import sync_playwright

    raw_by_platform: dict[str, list[dict[str, Any]]] = {key: [] for key in PLATFORM_ORDER}
    launch_kwargs: dict[str, Any] = {
        "headless": True,
        "args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-blink-features=AutomationControlled"],
    }
    if PLAYWRIGHT_EXECUTABLE_PATH:
        launch_kwargs["executable_path"] = PLAYWRIGHT_EXECUTABLE_PATH
    elif PLAYWRIGHT_CHANNEL:
        launch_kwargs["channel"] = PLAYWRIGHT_CHANNEL
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(**launch_kwargs)
        context = browser.new_context(
            user_agent=USER_AGENT,
            viewport={"width": 1440, "height": 900},
            locale="en-US",
            timezone_id="UTC",
        )
        context.set_default_timeout(NAVIGATION_TIMEOUT_MS)
        try:
            for platform_key in PLATFORM_ORDER:
                scraper = SCRAPERS[platform_key]
                try:
                    raw_items = scraper(context) or []
                    raw_by_platform[platform_key] = raw_items
                    LOGGER.info("[%s] collected %d raw listings", platform_key, len(raw_items))
                except Exception as exc:
                    LOGGER.exception("[%s] scraper failed (continuing with other platforms): %s", platform_key, exc)
                    raw_by_platform[platform_key] = []
        finally:
            try:
                context.close()
            finally:
                browser.close()
    return raw_by_platform


# ---------------------------------------------------------------------------
# README generation
# ---------------------------------------------------------------------------


def resolve_web_app_url() -> str:
    explicit = os.environ.get("WEB_APP_URL", "").strip()
    if explicit:
        return explicit.rstrip("/") + "/"
    site = os.environ.get("SITE_URL", "").strip().rstrip("/")
    base = os.environ.get("BASE_PATH", "").strip()
    if site:
        base_clean = base.strip("/")
        if base_clean:
            return f"{site}/{base_clean}/"
        return f"{site}/"
    repository = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if "/" in repository:
        owner, name = repository.split("/", 1)
        owner = owner.strip().lower()
        name = name.strip()
        if owner and name:
            if name.lower() == f"{owner}.github.io":
                return f"https://{owner}.github.io/"
            return f"https://{owner}.github.io/{name}/"
    return README_FALLBACK_URL.rstrip("/") + "/"


def resolve_raw_jobs_url() -> str:
    repository = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if "/" in repository:
        owner, name = repository.split("/", 1)
        owner = owner.strip()
        name = name.strip()
        if owner and name:
            return f"https://raw.githubusercontent.com/{owner}/{name}/main/src/data/jobs.json"
    return RAW_JOBS_URL_FALLBACK


def resolve_repository_slug() -> str:
    match = re.search(r"raw\.githubusercontent\.com/([^/]+/[^/]+)/", resolve_raw_jobs_url())
    return match.group(1) if match else "aiworkboard/aiworkboard.github.io"


def parse_pay_score(pay: Any) -> float:
    """Rough hourly-equivalent pay score used to rank jobs."""
    text = normalize_text(pay).lower()
    if not text or text == PAY_FALLBACK.lower():
        return 0.0
    amounts: list[float] = []
    for match in re.finditer(r"\$\s*(\d[\d,]*(?:\.\d+)?)\s*([km])?", text):
        try:
            value = float(match.group(1).replace(",", ""))
        except ValueError:
            continue
        suffix = (match.group(2) or "").lower()
        if suffix == "k":
            value *= 1000
        elif suffix == "m":
            value *= 1_000_000
        amounts.append(value)
    if not amounts:
        return 0.0
    top = max(amounts)
    if any(token in text for token in ("/yr", "/year", "per year", "annual")):
        hourly = top / 2080.0
    elif any(token in text for token in ("/mo", "/month", "per month", "monthly")):
        hourly = top / 173.0
    elif any(token in text for token in ("/wk", "/week", "per week")):
        hourly = top / 40.0
    elif any(token in text for token in ("/day", "per day")):
        hourly = top / 8.0
    elif "placement" in text:
        hourly = top / 20.0
    elif "/task" in text or "per task" in text:
        hourly = top / 2.0
    elif "one-time" in text or "one time" in text:
        hourly = top / 4.0
    else:
        hourly = top
    return round(hourly, 2)


def markdown_escape_text(value: Any) -> str:
    text = normalize_text(value)
    text = text.replace("\\", "\\\\").replace("|", "\\|")
    text = text.replace("[", "\\[").replace("]", "\\]")
    text = text.replace("*", "\\*").replace("_", "\\_").replace("`", "\\`")
    text = text.replace("<", "&lt;").replace(">", "&gt;")
    return text or "Not listed"


def markdown_url(value: Any) -> str:
    url = str(value or "").strip()
    return (
        url.replace(" ", "%20")
        .replace("(", "%28")
        .replace(")", "%29")
        .replace("|", "%7C")
        .replace("<", "%3C")
        .replace(">", "%3E")
    )


def latest_readme_jobs(jobs: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    matching = sort_jobs(
        [job for job in jobs if isinstance(job, dict) and job.get("category_slug") == README_CATEGORY_SLUG]
    )
    ordered = sorted(
        matching,
        key=lambda job: (
            parse_pay_score(job.get("pay")),
            str(job.get("updated_at") or ""),
            str(job.get("title") or "").lower(),
        ),
        reverse=True,
    )
    return ordered[:README_JOB_LIMIT], len(matching)


def build_readme_top_block(jobs: list[dict[str, Any]], web_url: str, raw_jobs_url: str) -> str:
    total = len(jobs)
    counts = collections.Counter(str(job.get("platform_slug") or "") for job in jobs)
    active_platforms = [key for key in PLATFORM_ORDER if key in PLATFORMS]
    latest_stamp = ""
    for job in jobs:
        stamp = str(job.get("updated_at") or "")
        if stamp > latest_stamp:
            latest_stamp = stamp
    parsed_stamp = parse_iso_datetime(latest_stamp)
    sync_label = parsed_stamp.strftime("%b %d, %Y %H:%M UTC") if parsed_stamp else "pending"
    safe_web = markdown_url(web_url)
    safe_feed = markdown_url(f"{web_url}feed.xml")
    safe_raw = markdown_url(raw_jobs_url)
    repo_slug = resolve_repository_slug()
    guide_links = []
    for key in active_platforms:
        slug = PLATFORMS[key]["slug"]
        guide_url = markdown_url(f"{web_url}guides/{slug}/")
        name = markdown_escape_text(PLATFORMS[key]["name"])
        guide_links.append(f"- **{name} guide (onboarding, assessment, pay):** [{guide_url}]({guide_url})")

    lines = [
        README_TOP_MARKER_START,
        f"[![Active Jobs](https://img.shields.io/badge/Active%20Jobs-{total}-indigo)]({safe_web}) "
        f"[![Updated Every 12h](https://img.shields.io/badge/Updated%20Every%2012h-automated-emerald)]({safe_web}) "
        f"[![Free JSON/RSS Feed](https://img.shields.io/badge/Free%20JSON%20%26%20RSS%20Feed-blue)]({safe_feed}) "
        f"[![README Refresh Every 60m](https://img.shields.io/badge/README%20Refresh-Every%2060m-orange)]({safe_web}) "
        f"[![Sync and deploy](https://github.com/{repo_slug}/actions/workflows/sync-and-deploy.yml/badge.svg)](https://github.com/{repo_slug}/actions/workflows/sync-and-deploy.yml) "
        f"[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://github.com/{repo_slug}/blob/main/LICENSE)",
        "",
        "A zero-cost, fully automated job board for remote AI training, data annotation, and model evaluation roles. "
        "README badges, job feeds, and listings refresh every 60 minutes, and every apply link uses tracked referrals at no extra cost to you.",
        "",
        "## Platform Pay Rates & Quick Apply",
        "",
        "| Platform | Typical pay | Open roles | Company hub | Quick apply |",
        "| --- | --- | --- | --- | --- |",
    ]
    for key in active_platforms:
        platform = PLATFORMS[key]
        name = markdown_escape_text(platform["name"])
        rate = markdown_escape_text(README_PLATFORM_RATES.get(key, "Varies by role"))
        hub = markdown_url(f"{web_url}company/{platform['slug']}/")
        tracked_url = markdown_url(README_PLATFORM_TRACKED_URLS.get(key, platform.get("homepage", "")))
        lines.append(
            f"| **{name}** | {rate} | {counts.get(key, 0)} | [View {name} roles →]({hub}) | "
            f"[Apply on {name} →]({tracked_url}) |"
        )

    lines.extend(
        [
            "",
            "## Free Developer JSON & RSS Feeds",
            "",
            "Build on top of the board with these free, public endpoints:",
            "",
            f"- **Live searchable site:** [{web_url}]({safe_web})",
            f"- **JSON feed:** [{safe_raw}]({safe_raw})",
            f"- **RSS feed:** [{safe_feed}]({safe_feed})",
            "",
            "```bash",
            "# Pull the latest jobs and inspect the first three",
            f"curl -s {safe_raw} | jq '.[0:3]'",
            "",
            "# Or subscribe to the RSS feed",
            f"curl -s {safe_feed}",
            "```",
            "",
            "_Each job includes `title`, `platform`, `category`, `region`, `pay`, `description`, a tracked `apply_url`, `source_url`, and `updated_at`._",
            "",
            "## Agent skill: search jobs from the CLI",
            "",
            "This repo ships an [Agent Skill](https://agentskills.io/specification) named "
            "`aiworkboard-job-finder`. It tells an AI coding agent how to read your project "
            "stack, fetch the job feed, and rank the roles that fit.",
            "",
            f"- **Skill file in this repo:** [`skills/aiworkboard-job-finder/SKILL.md`]"
            f"(https://github.com/{repo_slug}/blob/main/skills/aiworkboard-job-finder/SKILL.md)",
            f"- **Web copy:** [{web_url}skill.md]({markdown_url(f'{web_url}skill.md')})",
            "",
            "```bash",
            "# Install into your project (npx skills, any agent)",
            f"npx skills add {repo_slug} --skill aiworkboard-job-finder",
            "",
            "# Or with the GitHub CLI (Copilot, Claude Code, Codex, Cursor, Gemini CLI, ...)",
            f"gh skill install {repo_slug} aiworkboard-job-finder --pin main",
            "",
            "# Or just read it",
            f"curl -s {markdown_url(f'{web_url}skill.md')}",
            "```",
            "",
            '_Then ask your agent: "Use the aiworkboard-job-finder skill and find jobs for this project."_',
            "",
            "## Free Hiring Guides",
            "",
            f"- **AI training jobs overview:** [{web_url}guides/ai-training-jobs/]({markdown_url(f'{web_url}guides/ai-training-jobs/')})",
            f"- **How to read job listings:** [{web_url}guides/pay-and-listing-caveats/]({markdown_url(f'{web_url}guides/pay-and-listing-caveats/')})",
        ]
        + guide_links
        + [
            "",
            f"**Found this useful?** [Star the repo on GitHub](https://github.com/{repo_slug}) and share the board — every share helps more people find remote AI training work.",
            "",
            f"Last sync: {sync_label} · {total} active jobs across {len(active_platforms)} platforms.",
            README_TOP_MARKER_END,
        ]
    )
    return "\n".join(lines)


def build_readme_block(jobs: list[dict[str, Any]], web_url: str) -> str:
    latest, total = latest_readme_jobs(jobs)
    safe_web_url = markdown_url(web_url)
    category_label = README_CATEGORY_NAME.lower()
    lines = [
        README_MARKER_START,
        f"### Top {README_JOB_LIMIT} Highest-Paying Remote {README_CATEGORY_NAME} Jobs",
        "",
        f"**[Open the full searchable job board →]({safe_web_url})**",
        "",
        "Ranked by hourly-equivalent pay. Apply links go directly to each platform with tracking applied.",
        "",
    ]

    if latest:
        lines.extend(
            [
                "| Role | Platform | Pay | Apply |",
                "| --- | --- | --- | --- |",
            ]
        )
        for job in latest:
            title = markdown_escape_text(job.get("title"))
            platform = markdown_escape_text(job.get("platform"))
            pay = markdown_escape_text(job.get("pay"))
            apply_url = markdown_url(job.get("apply_url"))
            lines.append(f"| [{title}]({apply_url}) | {platform} | {pay} | [Apply →]({apply_url}) |")
        lines.append("")
        role_word = "role" if total == 1 else "roles"
        if total > len(latest):
            lines.append(
                f"Showing the {len(latest)} highest-paying of {total} open {category_label} {role_word}. "
                f"[See all {total} roles →]({markdown_url(web_url + '#jobs')})"
            )
        else:
            lines.append(
                f"{total} open {category_label} {role_word}, ranked by pay. Listings refresh automatically every 60 minutes."
            )
    else:
        lines.append(
            f"No {category_label} roles are listed right now. "
            f"[Browse all open roles →]({safe_web_url})"
        )

    lines.extend(
        [
            "",
            "_Apply links may be affiliate links. They cost you nothing extra and help keep this board free._",
            README_MARKER_END,
        ]
    )
    return "\n".join(lines)


def replace_marked_block(text: str, start_marker: str, end_marker: str, block: str) -> str | None:
    start_index = text.find(start_marker)
    end_index = text.find(end_marker)
    if start_index == -1 or end_index == -1 or end_index <= start_index:
        return None
    return text[:start_index] + block + text[end_index + len(end_marker) :]


def update_readme(readme_path: Any, jobs: list[dict[str, Any]], web_url: str) -> bool:
    raw_jobs_url = resolve_raw_jobs_url()
    top_block = build_readme_top_block(jobs, web_url, raw_jobs_url)
    job_block = build_readme_block(jobs, web_url)
    try:
        existing = readme_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        existing = ""
    except Exception as exc:
        LOGGER.warning("Could not read %s: %s", readme_path, exc)
        existing = ""

    if existing.strip():
        updated = existing
        replaced_top = replace_marked_block(updated, README_TOP_MARKER_START, README_TOP_MARKER_END, top_block)
        if replaced_top is not None:
            updated = replaced_top
        else:
            heading = re.search(r"^# .*$", updated, flags=re.MULTILINE)
            if heading:
                updated = updated[: heading.end()] + "\n\n" + top_block + updated[heading.end() :]
            else:
                updated = top_block + "\n\n" + updated
        replaced_jobs = replace_marked_block(updated, README_MARKER_START, README_MARKER_END, job_block)
        if replaced_jobs is not None:
            updated = replaced_jobs
        else:
            updated = updated.rstrip() + "\n\n" + job_block + "\n"
    else:
        updated = "# AIworkboard\n\n" + top_block + "\n\n" + job_block + "\n"

    if updated == existing:
        LOGGER.info("%s is already up to date", readme_path)
        return False
    try:
        readme_path.parent.mkdir(parents=True, exist_ok=True)
        readme_path.write_text(updated, encoding="utf-8")
        LOGGER.info("Updated README top section and job table in %s", readme_path)
        return True
    except Exception as exc:
        LOGGER.warning("Could not write %s: %s", readme_path, exc)
        return False


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    existing = load_existing(OUTPUT_PATH)
    raw_by_platform = run_playwright_scrapers()
    now = now_iso()
    now_dt = parse_iso_datetime(now) or datetime.now(timezone.utc)
    fresh = normalize_fresh_jobs(raw_by_platform, now, existing)

    if not any(fresh.values()):
        LOGGER.warning("No live jobs were scraped from any platform; keeping existing jobs.json untouched")
        update_readme(README_PATH, existing, resolve_web_app_url())
        return 0

    final_jobs: list[dict[str, Any]] = []
    for platform_key in PLATFORM_ORDER:
        platform_fresh = fresh.get(platform_key) or []
        if platform_fresh:
            final_jobs.extend(platform_fresh)
            continue
        carried = [
            dict(job)
            for job in existing
            if job.get("platform_slug") == platform_key
            and is_valid_stored_job(job)
            and is_valid_job_url(platform_key, str(job.get("source_url") or ""))
            and job_is_fresh(job, now_dt)
        ]
        if carried:
            LOGGER.info("[%s] no fresh listings; carrying forward %d recent jobs", platform_key, len(carried))
            final_jobs.extend(carried)

    final_jobs = sort_jobs(final_jobs)
    fresh_final = [job for job in final_jobs if job_is_fresh(job, now_dt)]
    if len(fresh_final) != len(final_jobs):
        LOGGER.info(
            "Dropped %d jobs older than %d hours",
            len(final_jobs) - len(fresh_final),
            JOB_MAX_AGE_HOURS,
        )
    final_jobs = fresh_final

    if not final_jobs:
        LOGGER.warning("Normalized job list is empty; keeping existing jobs.json untouched")
        return 0

    LOGGER.info("Normalized %d unique jobs across %d platforms", len(final_jobs), len(PLATFORM_ORDER))
    write_jobs_if_changed(OUTPUT_PATH, final_jobs)
    web_url = resolve_web_app_url()
    update_readme(README_PATH, final_jobs, web_url)
    LOGGER.info("Web app URL used for README: %s", web_url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
