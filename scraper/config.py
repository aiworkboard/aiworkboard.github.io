"""Configuration for the AI training job scraper.

Affiliate tracking IDs are configured in AFFILIATE_CONFIG below.
"""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = PROJECT_ROOT / "src" / "data" / "jobs.json"
BSKY_STATE_PATH = PROJECT_ROOT / "src" / "data" / "bsky_state.json"
BSKY_FOLLOW_STATE_PATH = PROJECT_ROOT / "src" / "data" / "bsky_follow_state.json"
TELEGRAM_STATE_PATH = PROJECT_ROOT / "src" / "data" / "telegram_state.json"
MASTODON_STATE_PATH = PROJECT_ROOT / "src" / "data" / "mastodon_state.json"

README_PATH = PROJECT_ROOT / "README.md"
README_MARKER_START = "<!-- JOBS:START -->"
README_MARKER_END = "<!-- JOBS:END -->"
README_TOP_MARKER_START = "<!-- README:TOP:START -->"
README_TOP_MARKER_END = "<!-- README:TOP:END -->"
README_JOB_LIMIT = 25
README_CATEGORY_SLUG = "engineering-coding"
README_CATEGORY_NAME = "Engineering & Coding"
# Used when neither WEB_APP_URL nor GITHUB_REPOSITORY is available (e.g. local runs).
README_FALLBACK_URL = "https://aiworkboard.github.io/"
RAW_JOBS_URL_FALLBACK = "https://raw.githubusercontent.com/aiworkboard/aiworkboard.github.io/main/src/data/jobs.json"

INDEXNOW_KEY = "a7f3c9e1b5d2486fa0c4e8b2d6f1a9c3"

README_PLATFORM_RATES = {
    "mercor": "$20–$100+/hr",
    "micro1": "$15–$80/hr",
    "begun": "$18–$75/hr",
    "turing": "$15–$60/hr",
    "terac": "$20–$200/hr",
}

README_PLATFORM_TRACKED_URLS = {
    "mercor": "https://mercor.com/?referralCode=6c8d92ea-ea9e-c6d8-55e4-50b9d979aec4&utm_campaign=platform&utm_medium=info_modal&utm_source=referral",
    "micro1": "https://micro1.ai/?referralCode=a7d4d7e6-57c8-4769-a0f8-1355bb8e6984&utm_source=referral&utm_medium=share&utm_campaign=job_referral",
    "begun": "https://app.begun.com/refer/4pwfp1djufvv",
    "turing": "https://work.turing.com/r/EFXGo4N5hT",
    "terac": "https://terac.com/refer/56cf2446",
}

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

REQUEST_TIMEOUT = 25
NAVIGATION_TIMEOUT_MS = 45_000
RENDER_WAIT_MS = 3_000
MAX_SCROLL_STEPS = 8

# Jobs that are not seen again expire after this many hours.
JOB_MAX_AGE_HOURS = 72

# Optional local overrides. Leave empty in CI so Playwright uses its bundled Chromium.
PLAYWRIGHT_EXECUTABLE_PATH = os.environ.get("PLAYWRIGHT_EXECUTABLE_PATH", "").strip()
PLAYWRIGHT_CHANNEL = os.environ.get("PLAYWRIGHT_CHANNEL", "").strip()

# Public endpoints used by the scrapers.
MICRO1_API_URL = "https://prod-api.micro1.ai/api/v1/job/portal"
MICRO1_SITEMAP_URL = "https://jobs.micro1.ai/sitemap.xml"
MICRO1_PROXY_BASE = "https://jobs-micro1-ai.translate.goog"
MICRO1_PROXY_QUERY = "?_x_tr_sl=en&_x_tr_tl=es&_x_tr_hl=en"
MICRO1_WAYBACK_SAVE_PREFIX = "https://web.archive.org/save/"
MICRO1_WAYBACK_LATEST_PREFIX = "https://web.archive.org/web/2id_/"
MICRO1_PAGE_SIZE = 100
MICRO1_MAX_PAGES = 10
MICRO1_SITEMAP_LIMIT = 500
MICRO1_SITEMAP_WORKERS = 8

BEGUN_FEATURED_URL = "https://pollen.begun.com/agent/opportunities/featured"
BEGUN_SAMPLE_REQUESTS = 20
BEGUN_SAMPLE_LIMIT = 5
BEGUN_REQUEST_DELAY = 0.15

TURING_JOBS_API_URL = "https://work.turing.com/api/jobs/all"
TURING_PAGE_SIZE = 100
TURING_MAX_PAGES = 6

TERAC_API_BASE = "https://terac.com/api/trpc"
TERAC_LIST_LIMIT = 200

AFFILIATE_CONFIG = {
    "mercor": {
        "mode": "append_param",
        "params": {
            "referralCode": "6c8d92ea-ea9e-c6d8-55e4-50b9d979aec4",
            "utm_campaign": "platform",
            "utm_medium": "info_modal",
            "utm_source": "referral",
        },
    },
    "micro1": {
        "mode": "append_param",
        "params": {
            "referralCode": "a7d4d7e6-57c8-4769-a0f8-1355bb8e6984",
            "utm_source": "referral",
            "utm_medium": "share",
            "utm_campaign": "job_referral",
        },
    },
    "turing": {
        "mode": "gateway",
        "url": "https://work.turing.com/r/EFXGo4N5hT",
        "append_params": {
            "r": "EFXGo4N5hT",
        },
    },
    "begun": {
        "mode": "append_param",
        "params": {
            "ref": "4pwfp1djufvv",
        },
        "gateway": "https://app.begun.com/refer/4pwfp1djufvv",
    },
    "terac": {
        "mode": "append_param",
        "params": {
            "ref": "56cf2446",
        },
        "gateway": "https://terac.com/refer/56cf2446",
    },
}

PLATFORMS = {
    "mercor": {
        "name": "Mercor",
        "slug": "mercor",
        "homepage": "https://mercor.com",
    },
    "micro1": {
        "name": "Micro1",
        "slug": "micro1",
        "homepage": "https://micro1.ai",
    },
    "begun": {
        "name": "Begun",
        "slug": "begun",
        "homepage": "https://begun.com",
    },
    "turing": {
        "name": "Turing",
        "slug": "turing",
        "homepage": "https://turing.com",
    },
    "terac": {
        "name": "Terac",
        "slug": "terac",
        "homepage": "https://terac.com",
    },
}

# Active platforms shown on the site. Turing is temporarily hidden while its
# affiliate attribution is being fixed; its config and scraper code remain below.
PLATFORM_ORDER = ["mercor", "micro1", "begun", "terac"]
