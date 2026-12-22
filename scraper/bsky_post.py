#!/usr/bin/env python3
"""Publish a pretty Bluesky post with the newest AIworkboard jobs and tracked links.

Credentials come from repository secrets (never logged or committed):
  BLUESKY_HANDLE, BLUESKY_APP_PASSWORD

Flags / environment:
  --force / BSKY_FORCE=true      post the newest selection even if already posted
  --dry-run / BSKY_DRY_RUN=true  print the post text without publishing or saving state
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import scraper  # noqa: E402
from config import BSKY_STATE_PATH, OUTPUT_PATH  # noqa: E402

MAX_POST_CHARS = 300
MAX_JOBS_PER_POST = 3
BSKY_PUBLIC_API = "https://bsky.social/xrpc"


def truthy(value: Any) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def shorten(text: str, limit: int) -> str:
    text = scraper.normalize_text(text)
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)].rstrip(" ,.;:-–—") + "…"


def build_code_map(jobs: list[dict[str, Any]]) -> dict[str, str]:
    used: set[str] = set()
    codes: dict[str, str] = {}
    for job in jobs:
        job_id = str(job.get("id") or "")
        if not job_id:
            continue
        hash_part = job_id.rsplit("-", 1)[-1] or job_id
        code = hash_part[:8]
        if code in used:
            code = hash_part
        used.add(code)
        codes[job_id] = code
    return codes


def newest_first(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        jobs,
        key=lambda job: (
            str(job.get("posted_at") or job.get("updated_at") or ""),
            str(job.get("updated_at") or ""),
            scraper.parse_pay_score(job.get("pay")),
            str(job.get("title") or "").lower(),
        ),
        reverse=True,
    )


def compose_post(
    candidates: list[dict[str, Any]],
    total_jobs: int,
    board_url: str,
    code_map: dict[str, str],
) -> tuple[str, list[dict[str, Any]], list[str]]:
    header = "New AI training jobs on AIworkboard"
    plans: list[tuple[int, int]] = []
    for count in (2, 3, 1):
        for title_limit in (40, 32, 26, 56, 72):
            plans.append((min(count, len(candidates)), title_limit))

    seen_plans: set[tuple[int, int]] = set()
    for count, title_limit in plans:
        if count <= 0 or (count, title_limit) in seen_plans:
            continue
        seen_plans.add((count, title_limit))
        chosen = candidates[:count]
        lines = [header, ""]
        links: list[str] = []
        for index, job in enumerate(chosen, start=1):
            title = shorten(str(job.get("title") or "AI training role"), title_limit)
            meta_parts = [str(job.get("platform") or "").strip()]
            pay = str(job.get("pay") or "").strip()
            if pay and pay != scraper.PAY_FALLBACK:
                meta_parts.append(pay)
            meta = " · ".join(part for part in meta_parts if part)
            lines.append(f"{index}. {title} ({meta})" if meta else f"{index}. {title}")
            code = code_map.get(str(job.get("id") or ""), "")
            link = f"{board_url}j/{code}/" if code else board_url
            lines.append(link)
            links.append(link)
            if index < count:
                lines.append("")
        lines.extend(["", f"All {total_jobs} roles: {board_url}"])
        links.append(board_url)
        text = "\n".join(lines).strip()
        if len(text) <= MAX_POST_CHARS:
            return text, chosen, links

    job = candidates[0]
    title = shorten(str(job.get("title") or "AI training role"), 48)
    pay = str(job.get("pay") or "").strip()
    code = code_map.get(str(job.get("id") or ""), "")
    link = f"{board_url}j/{code}/" if code else board_url
    lines = ["New on AIworkboard:", f"{title}" + (f" · {pay}" if pay and pay != scraper.PAY_FALLBACK else ""), link]
    text = "\n".join(lines)
    return text[:MAX_POST_CHARS], [job], [link]


def build_facets(text: str, links: list[str]) -> list[dict[str, Any]]:
    facets: list[dict[str, Any]] = []
    cursor = 0
    used_links: set[str] = set()
    for url in links:
        if not url or url in used_links:
            continue
        start = text.find(url, cursor)
        if start == -1:
            start = text.find(url)
        if start == -1:
            continue
        end = start + len(url)
        cursor = end
        used_links.add(url)
        byte_start = len(text[:start].encode("utf-8"))
        byte_end = len(text[:end].encode("utf-8"))
        facets.append(
            {
                "index": {"byteStart": byte_start, "byteEnd": byte_end},
                "features": [
                    {
                        "$type": "app.bsky.richtext.facet#link",
                        "uri": url,
                    }
                ],
            }
        )
    return facets


def load_state() -> tuple[set[str], bool]:
    if not BSKY_STATE_PATH.exists():
        return set(), False
    try:
        data = json.loads(BSKY_STATE_PATH.read_text(encoding="utf-8"))
        ids = data.get("posted_ids") if isinstance(data, dict) else []
        return {str(item) for item in ids or [] if item}, True
    except Exception as exc:
        print(f"Warning: could not read Bluesky state ({exc}); starting fresh.", flush=True)
        return set(), False


def save_state(job_ids: set[str]) -> None:
    BSKY_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {"posted_ids": sorted(job_ids)}
    BSKY_STATE_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def publish_to_bluesky(handle: str, password: str, text: str, facets: list[dict[str, Any]], board_url: str, total_jobs: int) -> dict[str, Any]:
    import requests

    session_response = requests.post(
        f"{BSKY_PUBLIC_API}/com.atproto.server.createSession",
        json={"identifier": handle, "password": password},
        timeout=30,
    )
    if session_response.status_code >= 400:
        raise RuntimeError(f"Bluesky login failed ({session_response.status_code})")
    session = session_response.json()
    access_jwt = session.get("accessJwt")
    did = session.get("did")
    if not access_jwt or not did:
        raise RuntimeError("Bluesky login response missing access token")

    embed = {
        "$type": "app.bsky.embed.external",
        "external": {
            "uri": board_url,
            "title": "AIworkboard — Remote AI Training Jobs",
            "description": (
                f"{total_jobs} open AI training, data annotation, and model evaluation roles "
                "across Mercor, Micro1, Begun, and Terac."
            ),
        },
    }
    created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    record = {
        "$type": "app.bsky.feed.post",
        "text": text,
        "facets": facets,
        "langs": ["en"],
        "createdAt": created_at,
        "embed": embed,
    }
    response = requests.post(
        f"{BSKY_PUBLIC_API}/com.atproto.repo.createRecord",
        headers={"Authorization": f"Bearer {access_jwt}"},
        json={"repo": did, "collection": "app.bsky.feed.post", "record": record},
        timeout=30,
    )
    if response.status_code >= 400:
        detail = response.text[:400]
        raise RuntimeError(f"Bluesky post failed ({response.status_code}): {detail}")
    return response.json()


def main() -> int:
    force = "--force" in sys.argv or truthy(os.environ.get("BSKY_FORCE"))
    dry_run = "--dry-run" in sys.argv or truthy(os.environ.get("BSKY_DRY_RUN"))

    jobs = [job for job in scraper.load_existing(OUTPUT_PATH) if isinstance(job, dict) and job.get("id")]
    if not jobs:
        print("No jobs available; skipping Bluesky post.", flush=True)
        return 0

    code_map = build_code_map(jobs)
    ordered = newest_first(jobs)
    state_exists = BSKY_STATE_PATH.exists()
    posted_ids, state_loaded = load_state()
    state_exists = state_exists or state_loaded
    current_ids = {str(job["id"]) for job in jobs}

    if force or not state_exists:
        candidates = ordered[:MAX_JOBS_PER_POST]
    else:
        candidates = [job for job in ordered if str(job["id"]) not in posted_ids][:MAX_JOBS_PER_POST]

    if not candidates:
        merged = posted_ids | current_ids
        if not dry_run and merged != posted_ids:
            save_state(merged)
        print("No new jobs to post to Bluesky.", flush=True)
        return 0

    board_url = scraper.resolve_web_app_url()
    text, chosen, links = compose_post(candidates, len(jobs), board_url, code_map)
    facets = build_facets(text, links)
    print("Bluesky post preview:", flush=True)
    print(text, flush=True)
    print(f"(characters: {len(text)}, links: {len(facets)})", flush=True)

    if dry_run:
        print("Dry run only; nothing published.", flush=True)
        return 0

    handle = os.environ.get("BLUESKY_HANDLE", "").strip()
    password = os.environ.get("BLUESKY_APP_PASSWORD", "").strip()
    if not handle or not password:
        print("Bluesky secrets are not configured; skipping publish.", flush=True)
        return 0

    try:
        result = publish_to_bluesky(handle, password, text, facets, board_url, len(jobs))
    except Exception as exc:
        print(f"Bluesky publish error: {exc}", flush=True)
        return 1

    posted_ids = posted_ids | current_ids | {str(job["id"]) for job in chosen}
    save_state(posted_ids)
    uri = result.get("uri") if isinstance(result, dict) else ""
    print(f"Published Bluesky post: {uri}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
