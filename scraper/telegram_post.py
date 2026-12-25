#!/usr/bin/env python3
"""Publish AIworkboard jobs to a Telegram channel.

Uses the same selection and rotation policy as the Bluesky poster, with its own
state file so each channel rotates independently.

Credentials come from repository secrets (never logged or committed):
  TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

Flags / environment:
  --force / TELEGRAM_FORCE=true       post the newest selection even if already published
  --dry-run / TELEGRAM_DRY_RUN=true   print the post text without publishing or saving state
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
from config import OUTPUT_PATH, TELEGRAM_STATE_PATH  # noqa: E402

TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"


def truthy(value: Any) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def send_message(token: str, chat_id: str, text: str) -> dict[str, Any]:
    data = urllib.parse.urlencode(
        {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": "false",
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        TELEGRAM_API.format(token=token),
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=scraper.REQUEST_TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> int:
    force = "--force" in sys.argv or truthy(os.environ.get("TELEGRAM_FORCE"))
    dry_run = "--dry-run" in sys.argv or truthy(os.environ.get("TELEGRAM_DRY_RUN"))
    now = datetime.now(timezone.utc)

    jobs = [job for job in scraper.load_existing(OUTPUT_PATH) if isinstance(job, dict) and job.get("id")]
    if not jobs:
        print("No jobs available; skipping Telegram post.", flush=True)
        return 0

    code_map = bsky_post.build_code_map(jobs)
    state, state_exists = bsky_post.load_state(TELEGRAM_STATE_PATH)
    published: set[str] = set(state.get("published_ids") or set())
    last_posted: dict[str, str] = dict(state.get("last_posted") or {})

    candidates, mode = bsky_post.select_candidates(
        jobs, published, last_posted, now, force=force or not state_exists or state.get("legacy")
    )
    if not candidates:
        print("No eligible jobs to publish to Telegram.", flush=True)
        return 0

    header = {
        "new": bsky_post.HEADER_NEW,
        "rotate": bsky_post.HEADER_ROTATE,
        "recycle": bsky_post.HEADER_RECYCLE,
    }.get(mode, bsky_post.HEADER_NEW)
    board_url = scraper.resolve_web_app_url()
    text, chosen, _links = bsky_post.compose_post(candidates, len(jobs), board_url, code_map, header=header)

    print("Telegram post preview:", flush=True)
    print(text, flush=True)

    if dry_run:
        print("Dry run only; nothing published.", flush=True)
        return 0

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("Telegram secrets are not configured; skipping publish.", flush=True)
        return 0

    try:
        result = send_message(token, chat_id, text)
    except Exception as exc:
        print(f"Telegram publish error: {exc}", flush=True)
        return 1

    if not (isinstance(result, dict) and result.get("ok")):
        print(f"Telegram publish failed: {result}", flush=True)
        return 1

    now_iso = now.isoformat().replace("+00:00", "Z")
    chosen_ids = {str(job["id"]) for job in chosen}
    updated_last_posted = dict(last_posted)
    for job_id in chosen_ids:
        updated_last_posted[job_id] = now_iso
    bsky_post.save_state(published | chosen_ids, updated_last_posted, TELEGRAM_STATE_PATH)
    message_id = (result.get("result") or {}).get("message_id")
    print(f"Published Telegram post: message_id={message_id}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
