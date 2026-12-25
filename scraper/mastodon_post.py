#!/usr/bin/env python3
"""Publish AIworkboard jobs to a Mastodon account.

Uses the same selection and rotation policy as the Bluesky poster, with its own
state file so each channel rotates independently.

Credentials come from repository secrets (never logged or committed):
  MASTODON_INSTANCE_URL (for example https://mastodon.social)
  MASTODON_ACCESS_TOKEN (write:statuses scope)

Flags / environment:
  --force / MASTODON_FORCE=true       post the newest selection even if already published
  --dry-run / MASTODON_DRY_RUN=true   print the post text without publishing or saving state
"""

from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import bsky_post  # noqa: E402
import scraper  # noqa: E402
from config import MASTODON_STATE_PATH, OUTPUT_PATH  # noqa: E402


def truthy(value: Any) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def publish(instance_url: str, token: str, text: str) -> dict[str, Any]:
    base = instance_url.rstrip("/")
    data = urllib.parse.urlencode({"status": text, "visibility": "public"}).encode("utf-8")
    request = urllib.request.Request(
        f"{base}/api/v1/statuses",
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=scraper.REQUEST_TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> int:
    force = "--force" in sys.argv or truthy(os.environ.get("MASTODON_FORCE"))
    dry_run = "--dry-run" in sys.argv or truthy(os.environ.get("MASTODON_DRY_RUN"))
    now = datetime.now(timezone.utc)

    jobs = [job for job in scraper.load_existing(OUTPUT_PATH) if isinstance(job, dict) and job.get("id")]
    if not jobs:
        print("No jobs available; skipping Mastodon post.", flush=True)
        return 0

    code_map = bsky_post.build_code_map(jobs)
    state, state_exists = bsky_post.load_state(MASTODON_STATE_PATH)
    published: set[str] = set(state.get("published_ids") or set())
    last_posted: dict[str, str] = dict(state.get("last_posted") or {})

    candidates, mode = bsky_post.select_candidates(
        jobs, published, last_posted, now, force=force or not state_exists or state.get("legacy")
    )
    if not candidates:
        print("No eligible jobs to publish to Mastodon.", flush=True)
        return 0

    header = {
        "new": bsky_post.HEADER_NEW,
        "rotate": bsky_post.HEADER_ROTATE,
        "recycle": bsky_post.HEADER_RECYCLE,
    }.get(mode, bsky_post.HEADER_NEW)
    board_url = scraper.resolve_web_app_url()
    text, chosen, _links = bsky_post.compose_post(candidates, len(jobs), board_url, code_map, header=header)

    print("Mastodon post preview:", flush=True)
    print(text, flush=True)

    if dry_run:
        print("Dry run only; nothing published.", flush=True)
        return 0

    instance_url = os.environ.get("MASTODON_INSTANCE_URL", "").strip()
    token = os.environ.get("MASTODON_ACCESS_TOKEN", "").strip()
    if not instance_url or not token:
        print("Mastodon secrets are not configured; skipping publish.", flush=True)
        return 0

    try:
        result = publish(instance_url, token, text)
    except Exception as exc:
        print(f"Mastodon publish error: {exc}", flush=True)
        return 1

    now_iso = now.isoformat().replace("+00:00", "Z")
    chosen_ids = {str(job["id"]) for job in chosen}
    updated_last_posted = dict(last_posted)
    for job_id in chosen_ids:
        updated_last_posted[job_id] = now_iso
    bsky_post.save_state(published | chosen_ids, updated_last_posted, MASTODON_STATE_PATH)
    url = result.get("url") if isinstance(result, dict) else ""
    print(f"Published Mastodon post: {url}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
