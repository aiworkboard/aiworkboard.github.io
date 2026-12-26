#!/usr/bin/env python3
"""Publish a pretty Bluesky post with AIworkboard jobs and tracked links.

Posting policy:
  1. New unpublished jobs posted in the last NEW_JOB_WINDOW_HOURS.
  2. If none, rotate through unpublished older jobs up to ROTATION_MAX_AGE_DAYS old.
  3. If every eligible job was published, recycle the least-recently posted jobs.
State tracks job IDs that were actually published and when, so every sync can post.

Credentials come from repository secrets (never logged or committed):
  BLUESKY_HANDLE, BLUESKY_APP_PASSWORD

Flags / environment:
  --force / BSKY_FORCE=true            post the newest selection even if already published
  --dry-run / BSKY_DRY_RUN=true        print the post text without publishing or saving state
  BSKY_ROTATION_MAX_AGE_DAYS=21        oldest original job date to feature in rotation
  BSKY_NEW_WINDOW_HOURS=48             how recently a job must be posted to count as new
  BSKY_RECYCLE_COOLDOWN_HOURS=72       minimum wait before featuring a published job again
  BSKY_ACTOR                           author handle or DID for legacy state migration
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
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
BSKY_PUBLIC_APPVIEW = "https://public.api.bsky.app/xrpc"
ROTATION_MAX_AGE_DAYS = int(os.environ.get("BSKY_ROTATION_MAX_AGE_DAYS", "21"))
NEW_JOB_WINDOW_HOURS = int(os.environ.get("BSKY_NEW_WINDOW_HOURS", "48"))
RECYCLE_COOLDOWN_HOURS = int(os.environ.get("BSKY_RECYCLE_COOLDOWN_HOURS", "72"))
MAX_FEED_PAGES = int(os.environ.get("BSKY_FEED_MAX_PAGES", "60"))
HEADER_NEW = "New AI training jobs on AIworkboard"
HEADER_ROTATE = "Open AI training jobs on AIworkboard"
HEADER_RECYCLE = "Featured AI training jobs on AIworkboard"
LOW_INTEREST_TITLE = re.compile(
    r"\b(recruiter|recruiting|talent acquisition|placement|survey|data sourcing|"
    r"photo contributor|video recording opportunity|audio transcription)\b",
    re.I,
)
JOB_SHORT_LINK = re.compile(r"https://aiworkboard\.github\.io/j/([A-Za-z0-9]+)/")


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


def parse_datetime(value: Any) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def job_timestamp(job: dict[str, Any]) -> datetime | None:
    return parse_datetime(job.get("posted_at")) or parse_datetime(job.get("updated_at"))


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


def interest_score(job: dict[str, Any]) -> float:
    pay = str(job.get("pay") or "").strip()
    if not pay or pay == scraper.PAY_FALLBACK:
        return 0.0
    score = float(scraper.parse_pay_score(pay))
    title = str(job.get("title") or "")
    if LOW_INTEREST_TITLE.search(title):
        score *= 0.65
    return score


def pick_diverse(pool: list[dict[str, Any]], limit: int = MAX_JOBS_PER_POST) -> list[dict[str, Any]]:
    """Take one job from each platform in turn, so the first jobs are mixed."""
    queues: dict[str, list[dict[str, Any]]] = {}
    for job in pool:
        platform = str(job.get("platform") or job.get("platform_slug") or "")
        queues.setdefault(platform, []).append(job)
    chosen: list[dict[str, Any]] = []
    while len(chosen) < limit:
        added = False
        for queue in queues.values():
            if not queue:
                continue
            chosen.append(queue.pop(0))
            added = True
            if len(chosen) >= limit:
                break
        if not added:
            break
    return chosen[:limit]


def select_candidates(
    jobs: list[dict[str, Any]],
    published_ids: set[str],
    last_posted: dict[str, str],
    now: datetime,
    *,
    force: bool = False,
    max_age_days: int = ROTATION_MAX_AGE_DAYS,
    new_window_hours: int = NEW_JOB_WINDOW_HOURS,
    recycle_cooldown_hours: int = RECYCLE_COOLDOWN_HOURS,
) -> tuple[list[dict[str, Any]], str]:
    """Pick up to 3 jobs and return (jobs, mode). mode is new, rotate, recycle or empty."""
    if not jobs:
        return [], ""

    candidates_with_time: list[tuple[dict[str, Any], datetime]] = []
    for job in jobs:
        ts = job_timestamp(job)
        if ts is None:
            continue
        age = now - ts
        if age > timedelta(days=max_age_days) or age < -timedelta(days=1):
            continue
        candidates_with_time.append((job, ts))

    # Never let an empty recent pool stop publishing: fall back to the newest active jobs.
    if not candidates_with_time:
        candidates_with_time = [
            (job, job_timestamp(job) or now)
            for job in jobs
        ]

    if force:
        return newest_first([job for job, _ in candidates_with_time])[:MAX_JOBS_PER_POST], "new"

    new_window_start = now - timedelta(hours=new_window_hours)
    new_pool: list[tuple[dict[str, Any], datetime]] = []
    old_unpublished: list[tuple[dict[str, Any], datetime]] = []
    published_pool: list[tuple[dict[str, Any], datetime]] = []
    for job, ts in candidates_with_time:
        job_id = str(job.get("id") or "")
        if job_id not in published_ids:
            (new_pool if ts >= new_window_start else old_unpublished).append((job, ts))
        else:
            published_pool.append((job, ts))

    if new_pool:
        # New jobs can all come from one platform (for example Begun, which has
        # no real post date). Fill the rest of the post from older unpublished
        # jobs so each post shows a mix of platforms.
        old_sorted = sorted(
            old_unpublished,
            key=lambda pair: (
                -interest_score(pair[0]),
                -pair[1].timestamp(),
                str(pair[0].get("id") or ""),
            ),
        )
        combined = newest_first([job for job, _ in new_pool]) + [job for job, _ in old_sorted]
        return pick_diverse(combined), "new"

    if old_unpublished:
        old_sorted = sorted(
            old_unpublished,
            key=lambda pair: (
                -interest_score(pair[0]),
                -pair[1].timestamp(),
                str(pair[0].get("id") or ""),
            ),
        )
        return pick_diverse([job for job, _ in old_sorted]), "rotate"

    if published_pool:
        def posted_at(job: dict[str, Any]) -> datetime:
            return parse_datetime(last_posted.get(str(job.get("id") or ""))) or datetime.min.replace(
                tzinfo=timezone.utc
            )

        cooldown = timedelta(hours=recycle_cooldown_hours)
        recently_posted = [pair for pair in published_pool if now - posted_at(pair[0]) >= cooldown]
        pool = recently_posted or published_pool
        pool_sorted = sorted(
            pool,
            key=lambda pair: (
                posted_at(pair[0]),
                -interest_score(pair[0]),
                str(pair[0].get("id") or ""),
            ),
        )
        return pick_diverse([job for job, _ in pool_sorted]), "recycle"

    return [], ""


def compose_post(
    candidates: list[dict[str, Any]],
    total_jobs: int,
    board_url: str,
    code_map: dict[str, str],
    header: str = HEADER_NEW,
) -> tuple[str, list[dict[str, Any]], list[str]]:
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
    label = "New on AIworkboard:" if header == HEADER_NEW else "Open on AIworkboard:"
    lines = [label, f"{title}" + (f" · {pay}" if pay and pay != scraper.PAY_FALLBACK else ""), link]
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


def load_state(path: Path | None = None) -> tuple[dict[str, Any], bool]:
    state_path = path or BSKY_STATE_PATH
    empty: dict[str, Any] = {"published_ids": set(), "last_posted": {}, "legacy": False}
    if not state_path.exists():
        return empty, False
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"Warning: could not read Bluesky state ({exc}); starting fresh.", flush=True)
        return empty, False
    if not isinstance(data, dict):
        return empty, False
    if "published_ids" in data:
        published = {str(item) for item in data.get("published_ids") or [] if item}
        last_posted = {
            str(key): str(value)
            for key, value in (data.get("last_posted") or {}).items()
            if key and value
        }
        return {"published_ids": published, "last_posted": last_posted, "legacy": False}, True
    # Legacy state marked every seen job as posted, not just the jobs actually published.
    legacy = {str(item) for item in data.get("posted_ids") or [] if item}
    return {"published_ids": legacy, "last_posted": {}, "legacy": True}, True


def save_state(published_ids: set[str], last_posted: dict[str, str], path: Path | None = None) -> None:
    state_path = path or BSKY_STATE_PATH
    state_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "published_ids": sorted(published_ids),
        "last_posted": dict(sorted(last_posted.items())),
    }
    state_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def fetch_published_from_feed(
    actor: str,
    jobs: list[dict[str, Any]],
    code_map: dict[str, str],
) -> tuple[set[str], dict[str, str]] | None:
    """Read the public author feed to find jobs actually featured in past posts."""
    code_to_id = {code: job_id for job_id, code in code_map.items()}
    published: set[str] = set()
    last_posted: dict[str, str] = {}
    cursor: str | None = None
    seen_cursors: set[str] = set()
    for _ in range(MAX_FEED_PAGES):
        params: dict[str, Any] = {"actor": actor, "limit": 100, "filter": "posts_no_replies"}
        if cursor:
            params["cursor"] = cursor
        url = f"{BSKY_PUBLIC_APPVIEW}/app.bsky.feed.getAuthorFeed?{urllib.parse.urlencode(params)}"
        request = urllib.request.Request(url, headers={"User-Agent": "AIworkboardBlueskyBot/1.0"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.load(response)
        except Exception as exc:
            print(f"Warning: could not read Bluesky public feed ({actor}): {exc}", flush=True)
            return None
        feed = payload.get("feed") or []
        if not feed:
            break
        for item in feed:
            if item.get("reason"):
                continue
            post = item.get("post") or {}
            record = post.get("record") or {}
            if record.get("$type") != "app.bsky.feed.post":
                continue
            text = str(record.get("text") or "")
            codes = JOB_SHORT_LINK.findall(text)
            if not codes:
                continue
            created = str(record.get("createdAt") or "")
            for code in codes:
                job_id = code_to_id.get(code)
                if not job_id:
                    continue
                published.add(job_id)
                existing = parse_datetime(last_posted.get(job_id))
                incoming = parse_datetime(created)
                if incoming and (existing is None or incoming > existing):
                    last_posted[job_id] = created
        cursor = payload.get("cursor")
        if not cursor or cursor in seen_cursors:
            break
        seen_cursors.add(cursor)
    return published, last_posted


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
    now = datetime.now(timezone.utc)

    jobs = [job for job in scraper.load_existing(OUTPUT_PATH) if isinstance(job, dict) and job.get("id")]
    if not jobs:
        print("No jobs available; skipping Bluesky post.", flush=True)
        return 0

    code_map = build_code_map(jobs)
    state, state_exists = load_state()
    published: set[str] = set(state.get("published_ids") or set())
    last_posted: dict[str, str] = dict(state.get("last_posted") or {})
    migrated = False

    if state.get("legacy"):
        actor = os.environ.get("BSKY_ACTOR", "").strip() or os.environ.get("BLUESKY_HANDLE", "").strip()
        if actor:
            print(
                "Bluesky state is legacy; reconstructing jobs that were actually published from the public feed.",
                flush=True,
            )
            fetched = fetch_published_from_feed(actor, jobs, code_map)
            if fetched is not None:
                published, last_posted = fetched
                migrated = True
                print(
                    f"Reconstructed {len(published)} published jobs from {len(jobs)} current listings.",
                    flush=True,
                )
        else:
            print(
                "Legacy Bluesky state detected, but no BLUESKY_HANDLE is set to reconstruct it; "
                "keeping legacy state for this run.",
                flush=True,
            )

    if force or not state_exists:
        candidates, mode = select_candidates(jobs, published, last_posted, now, force=True)
    else:
        candidates, mode = select_candidates(jobs, published, last_posted, now)

    if not candidates:
        if migrated and not dry_run:
            save_state(published, last_posted)
        print("No eligible jobs to publish to Bluesky.", flush=True)
        return 0

    if mode == "rotate":
        print(
            f"Rotation mode: no new jobs in the last {NEW_JOB_WINDOW_HOURS}h; "
            f"featured unpublished jobs up to {ROTATION_MAX_AGE_DAYS} days old.",
            flush=True,
        )
    elif mode == "recycle":
        print(
            f"Rotation mode: every eligible job has been published; "
            f"recycling least-recently posted jobs (cooldown {RECYCLE_COOLDOWN_HOURS}h).",
            flush=True,
        )

    header = {
        "new": HEADER_NEW,
        "rotate": HEADER_ROTATE,
        "recycle": HEADER_RECYCLE,
    }.get(mode, HEADER_NEW)
    board_url = scraper.resolve_web_app_url()
    text, chosen, links = compose_post(candidates, len(jobs), board_url, code_map, header=header)
    facets = build_facets(text, links)
    print("Bluesky post preview:", flush=True)
    print(text, flush=True)
    print(f"(characters: {len(text)}, links: {len(facets)})", flush=True)

    if dry_run:
        if migrated:
            print("Dry run only; migrated state was not saved.", flush=True)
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

    now_iso = now.isoformat().replace("+00:00", "Z")
    chosen_ids = {str(job["id"]) for job in chosen}
    updated_published = published | chosen_ids
    updated_last_posted = dict(last_posted)
    for job_id in chosen_ids:
        updated_last_posted[job_id] = now_iso
    save_state(updated_published, updated_last_posted)
    uri = result.get("uri") if isinstance(result, dict) else ""
    print(f"Published Bluesky post: {uri}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
