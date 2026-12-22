#!/usr/bin/env python3
"""Validate affiliate tracking across jobs.json, redirect pages, and built HTML.

Usage:
  python scraper/validate_links.py            # validate jobs.json URLs
  python scraper/validate_links.py --dist dist  # validate built site + redirect pages
  python scraper/validate_links.py --live     # browser smoke check on a Mercor job
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import scraper  # noqa: E402
from config import AFFILIATE_CONFIG, OUTPUT_PATH, PLATFORM_ORDER, USER_AGENT  # noqa: E402

ALLOWED_HOSTS = {
    "mercor": {"work.mercor.com"},
    "micro1": {"jobs.micro1.ai"},
    "begun": {"app.begun.com"},
    "terac": {"terac.com", "www.terac.com"},
    "turing": {"work.turing.com"},
}

PLATFORM_DOMAINS = {
    "mercor": "mercor.com",
    "micro1": "micro1.ai",
    "begun": "begun.com",
    "terac": "terac.com",
    "turing": "turing.com",
}


def query_map(url: str) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for key, value in parse_qsl(urlsplit(url).query, keep_blank_values=True):
        result.setdefault(key, []).append(value)
    return result


def validate_tracked_url(platform_key: str, url: str, field: str, apply: bool = True) -> list[str]:
    errors: list[str] = []
    parts = urlsplit(url)
    if parts.scheme != "https":
        errors.append(f"{field}: not HTTPS ({url[:80]})")
    if not parts.netloc:
        errors.append(f"{field}: missing host ({url[:80]})")
    allowed = ALLOWED_HOSTS.get(platform_key, set())
    host = parts.hostname or ""
    if host not in allowed:
        errors.append(f"{field}: unexpected host {host!r} for {platform_key}")
    config = AFFILIATE_CONFIG.get(platform_key, {})
    mode = config.get("mode")
    if mode == "append_param":
        params = config.get("params") if isinstance(config.get("params"), dict) else {}
        qmap = query_map(url)
        for key, value in params.items():
            expected = str(value)
            if qmap.get(key) != [expected]:
                errors.append(f"{field}: missing/duplicate {key}={expected} ({url[:100]})")
    elif mode == "gateway":
        gateway = str(config.get("url") or "")
        if apply and gateway and url != gateway:
            errors.append(f"{field}: expected gateway {gateway}, got {url[:100]}")
        append_params = config.get("append_params")
        if not apply and isinstance(append_params, dict):
            qmap = query_map(url)
            for key, value in append_params.items():
                if qmap.get(str(key)) != [str(value)]:
                    errors.append(f"{field}: source missing {key}={value} ({url[:100]})")
    else:
        errors.append(f"{field}: unknown affiliate mode for {platform_key}")
    return errors


def validate_jobs(jobs: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    seen_ids: set[str] = set()
    for job in jobs:
        title = str(job.get("title") or "")[:60]
        job_id = str(job.get("id") or "")
        if not job_id:
            errors.append(f"job missing id: {title}")
            continue
        if job_id in seen_ids:
            errors.append(f"duplicate job id: {job_id}")
        seen_ids.add(job_id)
        platform_key = str(job.get("platform_slug") or "")
        if platform_key not in PLATFORM_ORDER:
            errors.append(f"{job_id}: platform {platform_key!r} not active")
            continue
        apply_url = str(job.get("apply_url") or "")
        source_url = str(job.get("source_url") or "")
        if not apply_url:
            errors.append(f"{job_id}: missing apply_url")
        if not source_url:
            errors.append(f"{job_id}: missing source_url")
        if apply_url:
            for err in validate_tracked_url(platform_key, apply_url, "apply_url", apply=True):
                errors.append(f"{job_id} ({title}): {err}")
        if source_url:
            for err in validate_tracked_url(platform_key, source_url, "source_url", apply=False):
                errors.append(f"{job_id} ({title}): {err}")
    return errors


def is_platform_url(url: str) -> tuple[str | None, bool]:
    host = (urlsplit(url).hostname or "").lower()
    for key, domain in PLATFORM_DOMAINS.items():
        if host == domain or host.endswith("." + domain):
            return key, True
    return None, False


def validate_rendered_link(url: str) -> list[str]:
    key, is_platform = is_platform_url(url)
    if not key:
        return []
    errors: list[str] = []
    qmap = query_map(url)
    path = urlsplit(url).path
    if key == "mercor":
        expected = str(AFFILIATE_CONFIG["mercor"]["params"]["referralCode"])
        if qmap.get("referralCode") != [expected]:
            errors.append(f"mercor link missing referralCode: {url[:140]}")
    elif key == "micro1":
        expected = str(AFFILIATE_CONFIG["micro1"]["params"]["referralCode"])
        if qmap.get("referralCode") != [expected]:
            errors.append(f"micro1 link missing referralCode: {url[:140]}")
    elif key == "begun":
        ref = str(AFFILIATE_CONFIG["begun"]["params"]["ref"])
        if qmap.get("ref") != [ref] and not path.startswith(f"/refer/{ref}"):
            errors.append(f"begun link missing ref: {url[:140]}")
    elif key == "terac":
        ref = str(AFFILIATE_CONFIG["terac"]["params"]["ref"])
        if qmap.get("ref") != [ref] and not path.startswith(f"/refer/{ref}"):
            errors.append(f"terac link missing ref: {url[:140]}")
    elif key == "turing":
        ref = str(AFFILIATE_CONFIG["turing"]["append_params"]["r"])
        if qmap.get("r") != [ref] and not path.startswith(f"/r/{ref}"):
            errors.append(f"turing link missing r=: {url[:140]}")
    return errors


def validate_dist(dist_path: Path, jobs: list[dict[str, Any]]) -> tuple[list[str], dict[str, int]]:
    errors: list[str] = []
    counts = {"html_files": 0, "platform_links": 0, "redirect_pages": 0}
    if not dist_path.exists():
        return [f"dist directory not found: {dist_path}"], counts

    apply_targets = {str(job.get("apply_url") or "") for job in jobs if job.get("apply_url")}
    redirect_targets: set[str] = set()
    for redirect_file in sorted((dist_path / "j").glob("*/index.html")) if (dist_path / "j").exists() else []:
        text = redirect_file.read_text(encoding="utf-8", errors="ignore")
        match = re.search(r'<meta[^>]+http-equiv="refresh"[^>]+content="0;\s*url=([^"]+)"', text, re.IGNORECASE)
        if not match:
            errors.append(f"redirect page missing meta refresh: {redirect_file}")
            continue
        target = html_lib.unescape(match.group(1)).strip()
        redirect_targets.add(target)
        counts["redirect_pages"] += 1
        if target not in apply_targets:
            errors.append(f"redirect target not a tracked apply_url: {redirect_file} -> {target[:120]}")
    missing_redirects = apply_targets - redirect_targets
    if missing_redirects:
        errors.append(f"{len(missing_redirects)} job apply URLs have no /j/<code>/ redirect page")

    href_re = re.compile(r'href="(https?://[^"]+)"', re.IGNORECASE)
    for html_file in sorted(dist_path.rglob("*.html")):
        counts["html_files"] += 1
        text = html_file.read_text(encoding="utf-8", errors="ignore")
        for raw_url in href_re.findall(text):
            url = html_lib.unescape(raw_url)
            key, is_platform = is_platform_url(url)
            if not is_platform:
                continue
            counts["platform_links"] += 1
            for err in validate_rendered_link(url):
                errors.append(f"{html_file.relative_to(dist_path)}: {err}")
    return errors, counts


def live_mercor_check(jobs: list[dict[str, Any]]) -> list[str]:
    candidates = [
        job
        for job in jobs
        if job.get("platform_slug") == "mercor"
        and "referralCode=" in str(job.get("apply_url") or "")
        and "work.mercor.com/jobs/" in str(job.get("apply_url") or "")
    ]
    if not candidates:
        return ["live Mercor check skipped: no Mercor apply URL found"]
    url = str(candidates[0]["apply_url"])
    expected_code = str(AFFILIATE_CONFIG["mercor"]["params"]["referralCode"])
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        return [f"live check unavailable: {exc}"]

    errors: list[str] = []
    launch_kwargs: dict[str, Any] = {"headless": True, "args": ["--no-sandbox", "--disable-blink-features=AutomationControlled"]}
    executable = os.environ.get("PLAYWRIGHT_EXECUTABLE_PATH", "").strip()
    if executable:
        launch_kwargs["executable_path"] = executable
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(**launch_kwargs)
        context = browser.new_context(user_agent=USER_AGENT, viewport={"width": 1400, "height": 900}, locale="en-US")
        page = context.new_page()
        try:
            response = page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(3500)
            final_url = page.url
            if response is None or response.status >= 400:
                errors.append(f"live Mercor URL returned {response.status if response else 'no response'}: {url[:120]}")
            if "work.mercor.com/jobs/" not in final_url:
                errors.append(f"live Mercor redirect left work.mercor.com: {final_url[:140]}")
            if query_map(final_url).get("referralCode") != [expected_code]:
                errors.append(f"live Mercor final URL lost referralCode: {final_url[:160]}")
            attribution = page.evaluate(
                """() => { try { return localStorage.getItem('mercor-attribution-store'); } catch (e) { return null; } }"""
            )
            if not attribution:
                errors.append("live Mercor page did not set mercor-attribution-store")
            print(f"Live Mercor check: status={response.status if response else None} referral_kept={'referralCode=' in final_url} attribution={'yes' if attribution else 'no'}", flush=True)
        except Exception as exc:
            errors.append(f"live Mercor check failed: {exc}")
        finally:
            context.close()
            browser.close()
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate affiliate links in jobs.json / built site")
    parser.add_argument("--dist", help="Validate built dist directory")
    parser.add_argument("--live", action="store_true", help="Run a browser smoke check on a Mercor job URL")
    args = parser.parse_args()

    jobs = scraper.load_existing(OUTPUT_PATH)
    if not jobs:
        print("No jobs found to validate.", flush=True)
        return 1

    errors: list[str] = []
    if args.dist:
        dist_errors, counts = validate_dist(Path(args.dist), jobs)
        errors.extend(dist_errors)
        print(
            f"Validated dist: {counts['html_files']} HTML files, {counts['platform_links']} tracked platform links, "
            f"{counts['redirect_pages']} /j/ redirects, {len(jobs)} jobs.",
            flush=True,
        )
    else:
        errors.extend(validate_jobs(jobs))
        print(f"Validated {len(jobs)} job records in {OUTPUT_PATH}.", flush=True)

    if args.live:
        live_errors = live_mercor_check(jobs)
        errors.extend(live_errors)

    if errors:
        print(f"\nAffiliate validation FAILED with {len(errors)} issue(s):", flush=True)
        for error in errors[:50]:
            print(f"  - {error}", flush=True)
        if len(errors) > 50:
            print(f"  ... and {len(errors) - 50} more", flush=True)
        return 1

    print("Affiliate validation passed: no vanilla platform links found.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
