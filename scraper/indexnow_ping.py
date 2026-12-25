#!/usr/bin/env python3
"""Ping IndexNow (Bing, Yandex, Seznam, Naver) with the latest AIworkboard URLs."""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import scraper  # noqa: E402
from config import INDEXNOW_KEY, OUTPUT_PATH, PLATFORM_ORDER, USER_AGENT  # noqa: E402


def main() -> int:
    board_url = scraper.resolve_web_app_url()
    jobs = scraper.load_existing(OUTPUT_PATH)
    urls = [
        board_url,
        f"{board_url}sitemap.xml",
        f"{board_url}jobs.json",
        f"{board_url}llms.txt",
        f"{board_url}llms-full.txt",
    ]
    for slug in scraper.CATEGORIES:
        urls.append(f"{board_url}roles/{slug}/")
    for slug in scraper.REGIONS:
        urls.append(f"{board_url}location/{slug}/")
    for key in PLATFORM_ORDER:
        urls.append(f"{board_url}company/{key}/")
    for job in jobs:
        if isinstance(job, dict) and job.get("id"):
            urls.append(f"{board_url}jobs/{job['id']}/")

    urls = list(dict.fromkeys(urls))[:10000]
    host = urlsplit(board_url).netloc
    payload = {
        "host": host,
        "key": INDEXNOW_KEY,
        "keyLocation": f"{board_url}{INDEXNOW_KEY}.txt",
        "urlList": urls,
    }
    request = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": USER_AGENT},
        method="POST",
    )
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                print(f"IndexNow ping: HTTP {response.status} ({len(urls)} URLs)", flush=True)
                return 0 if response.status < 400 else 1
        except urllib.error.HTTPError as exc:
            body = exc.read()[:300].decode("utf-8", errors="replace")
            print(f"IndexNow ping attempt {attempt} failed: HTTP {exc.code} {body}", flush=True)
        except Exception as exc:
            print(f"IndexNow ping attempt {attempt} failed: {exc}", flush=True)
        if attempt < 3:
            time.sleep(8)
    return 1


if __name__ == "__main__":
    sys.exit(main())
