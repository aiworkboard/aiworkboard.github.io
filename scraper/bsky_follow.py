#!/usr/bin/env python3
"""Follow relevant AI-work experts on Bluesky.

Credentials come from repository secrets (never logged or committed):
  BLUESKY_HANDLE, BLUESKY_APP_PASSWORD

Flags / environment:
  --count N / BSKY_FOLLOW_COUNT=20   number of new experts to follow per run
  --dry-run / BSKY_FOLLOW_DRY_RUN=1  preview the shortlist without following
  BSKY_FOLLOW_DELAY=2.0              seconds between follow writes
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import scraper  # noqa: E402
from config import BSKY_FOLLOW_STATE_PATH, USER_AGENT  # noqa: E402

PUBLIC_API = "https://public.api.bsky.app/xrpc"
AUTH_API = "https://bsky.social/xrpc"
DEFAULT_COUNT = 20
DEFAULT_DELAY = 2.0
MIN_FOLLOWERS = 10
MIN_POSTS = 3
MAX_ACTIVE_DAYS = 180
PREFILTER_LIMIT = 180

SEARCH_QUERIES = [
    "AI trainer",
    "AI training",
    "data annotation",
    "data annotator",
    "annotation specialist",
    "RLHF",
    "AI evaluator",
    "AI evaluation",
    "LLM evaluator",
    "prompt engineer",
    "computational linguist",
    "linguist AI",
    "translator AI",
    "medical writer",
    "clinical AI",
    "AI safety researcher",
    "AI red team",
    "machine learning engineer",
    "data scientist",
    "subject matter expert AI",
    "freelance AI researcher",
    "AI content evaluator",
    "finance AI analyst",
    "legal AI reviewer",
]

SCORE_TERMS: dict[str, float] = {
    "ai trainer": 8,
    "ai training": 6,
    "data annotation": 8,
    "data annotator": 8,
    "annotation specialist": 7,
    "annotation": 4,
    "annotator": 5,
    "rlhf": 7,
    "human feedback": 6,
    "ai evaluator": 8,
    "ai evaluation": 6,
    "llm evaluator": 7,
    "model evaluation": 6,
    "prompt engineer": 5,
    "prompt engineering": 4,
    "ai red team": 6,
    "red team": 4,
    "subject matter expert": 5,
    "ai safety": 4,
    "ai researcher": 4,
    "machine learning": 4,
    "ml engineer": 4,
    "data scientist": 4,
    "data science": 3,
    "data analyst": 3,
    "software engineer": 3,
    "developer": 2,
    "engineer": 1,
    "physician": 4,
    "medical": 3,
    "clinical": 3,
    "nurse": 3,
    "doctor": 3,
    "biology": 2,
    "translator": 4,
    "translation": 3,
    "linguist": 4,
    "localization": 3,
    "lawyer": 4,
    "attorney": 4,
    "legal": 3,
    "finance": 3,
    "financial": 3,
    "accounting": 3,
    "accountant": 3,
    "economist": 3,
    "designer": 2,
    "photographer": 2,
    "video editor": 3,
    "voice": 2,
    "freelance": 1,
    "consultant": 1,
    "researcher": 1,
    "scientist": 1,
}

EXCLUDE_RE = re.compile(
    r"\b(?:job board|job boards|job alerts?|we're hiring|we are hiring|hiring|recruiter|recruiting|"
    r"staffing|agency|marketplace|aggregator|platform|official account|newsletter|parody|"
    r"journalist|reporter|correspondent|columnist|bestselling author|novelist|"
    r"bpo|provider|services|company|corporation|inc|ltd|llc|consulting firm|"
    r"experiment|community|association|organization|prompt ideas|refinements|"
    r"nsfw|18\+|porn|casino|giveaway|follow back|followback|onlyfans|escort|adult)\b",
    re.IGNORECASE,
)
NO_AI_RE = re.compile(
    r"\bno\b[^.\n|]{0,40}\bai\b|\bnot\b[^.\n|]{0,30}\bai\b|\bwithout\b[^.\n|]{0,30}\bai\b|"
    r"\banti[-\s]?ai\b|\bai[-\s]free\b|\bno\s+generative\s+ai\b|ai学習禁止|"
    r"[🚫⛔❌][^\n]{0,20}\bai\b",
    re.IGNORECASE,
)
AI_SIGNAL_RE = re.compile(
    r"\b(?:ai|a\.i\.|artificial intelligence|llm|llms|machine learning|ml|rlhf|data annotation|"
    r"data science|data scientist|data analyst|prompt engineer(?:ing)?|model evaluation|"
    r"ai training|ai trainer|annotation|annotator|computational linguist|deep learning|"
    r"neural network|red team|software engineer|software developer|full stack|developer|"
    r"engineer|computer science)\b",
    re.IGNORECASE,
)
SPAM_LABELS = {"porn", "spam", "scam", "impersonation", "!hide", "sexual", "nudity", "gore"}


def truthy(value: Any) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def build_requests_session() -> Any:
    import requests

    return requests.Session()


def api_get(session: Any, path: str, params: Any, jwt: str | None = None) -> dict[str, Any]:
    base = AUTH_API if jwt else PUBLIC_API
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if jwt:
        headers["Authorization"] = f"Bearer {jwt}"
    response = session.get(f"{base}/{path}", params=params, headers=headers, timeout=25)
    response.raise_for_status()
    data = response.json()
    return data if isinstance(data, dict) else {}


def login(session: Any, handle: str, password: str) -> tuple[str, str]:
    response = session.post(
        f"{AUTH_API}/com.atproto.server.createSession",
        json={"identifier": handle, "password": password},
        timeout=30,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"Bluesky login failed ({response.status_code})")
    data = response.json()
    jwt = data.get("accessJwt")
    did = data.get("did")
    if not jwt or not did:
        raise RuntimeError("Bluesky login response missing access token")
    return str(jwt), str(did)


def load_state() -> tuple[set[str], set[str]]:
    if not BSKY_FOLLOW_STATE_PATH.exists():
        return set(), set()
    try:
        data = json.loads(BSKY_FOLLOW_STATE_PATH.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return set(), set()
        followed = {str(item) for item in data.get("followed_dids") or [] if item}
        attempted = {str(item) for item in data.get("attempted_dids") or [] if item}
        return followed, attempted
    except Exception as exc:
        print(f"Warning: could not read follow state ({exc}); starting fresh.", flush=True)
        return set(), set()


def save_state(followed: set[str], attempted: set[str]) -> None:
    BSKY_FOLLOW_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "followed_dids": sorted(followed),
        "attempted_dids": sorted(attempted),
        "updated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    }
    BSKY_FOLLOW_STATE_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def get_existing_follows(session: Any, actor: str, jwt: str | None) -> set[str]:
    follows: set[str] = set()
    cursor: str | None = None
    for _ in range(200):
        params: dict[str, Any] = {"actor": actor, "limit": 100}
        if cursor:
            params["cursor"] = cursor
        try:
            data = api_get(session, "app.bsky.graph.getFollows", params, jwt)
        except Exception as exc:
            print(f"Warning: could not load existing follows ({exc}).", flush=True)
            break
        for item in data.get("follows") or []:
            if isinstance(item, dict) and item.get("did"):
                follows.add(str(item["did"]))
        cursor = data.get("cursor")
        if not cursor:
            break
    return follows


def profile_text(actor: dict[str, Any]) -> str:
    return f"{actor.get('displayName') or ''} {actor.get('description') or ''}".strip()


def bio_score(text: str) -> float:
    lowered = scraper.normalize_text(text).lower()
    score = 0.0
    for term, weight in SCORE_TERMS.items():
        if term in lowered:
            score += weight
    return score


def passes_role_filter(text: str) -> bool:
    return bio_score(text) >= 4 and bool(AI_SIGNAL_RE.search(text))


def is_excluded_actor(text: str, handle: str, labels: list[Any] | None = None) -> bool:
    if not text or len(text.strip()) < 8:
        return True
    if handle.lower() in {"handle.invalid"} or handle.lower().endswith(".invalid"):
        return True
    if EXCLUDE_RE.search(text) or NO_AI_RE.search(text):
        return True
    if re.search(r"(?:^|[._-])bot(?:[._-]|$)", handle.lower()):
        return True
    for label in labels or []:
        if isinstance(label, dict) and str(label.get("val") or "").lower() in SPAM_LABELS:
            return True
    return False


def search_candidates(session: Any, jwt: str | None, excluded: set[str], page_depth: int = 1) -> dict[str, dict[str, Any]]:
    candidates: dict[str, dict[str, Any]] = {}
    for query in SEARCH_QUERIES:
        try:
            data = api_get(session, "app.bsky.actor.searchActors", {"q": query, "limit": 50}, jwt)
        except Exception as exc:
            print(f"Warning: search failed for {query!r}: {exc}", flush=True)
            continue
        for actor in data.get("actors") or []:
            if not isinstance(actor, dict):
                continue
            did = str(actor.get("did") or "")
            handle = str(actor.get("handle") or "")
            if not did or not handle or did in excluded:
                continue
            text = profile_text(actor)
            if is_excluded_actor(text, handle, []):
                continue
            entry = candidates.get(did)
            if entry is None:
                entry = {
                    "did": did,
                    "handle": handle,
                    "displayName": str(actor.get("displayName") or ""),
                    "description": str(actor.get("description") or ""),
                    "query_hits": 0,
                    "matched_queries": [],
                }
                candidates[did] = entry
            entry["query_hits"] += 1
            if query not in entry["matched_queries"]:
                entry["matched_queries"].append(query)
        for _ in range(page_depth - 1):
            cursor = data.get("cursor")
            if not cursor:
                break
            try:
                data = api_get(session, "app.bsky.actor.searchActors", {"q": query, "limit": 50, "cursor": cursor}, jwt)
            except Exception as exc:
                print(f"Warning: search page failed for {query!r}: {exc}", flush=True)
                break
            for actor in data.get("actors") or []:
                if not isinstance(actor, dict):
                    continue
                did = str(actor.get("did") or "")
                handle = str(actor.get("handle") or "")
                if not did or not handle or did in excluded:
                    continue
                text = profile_text(actor)
                if is_excluded_actor(text, handle, []):
                    continue
                entry = candidates.get(did)
                if entry is None:
                    entry = {
                        "did": did,
                        "handle": handle,
                        "displayName": str(actor.get("displayName") or ""),
                        "description": str(actor.get("description") or ""),
                        "query_hits": 0,
                        "matched_queries": [],
                    }
                    candidates[did] = entry
                entry["query_hits"] += 1
                if query not in entry["matched_queries"]:
                    entry["matched_queries"].append(query)
        time.sleep(0.08)
    return candidates


def enrich_profiles(
    session: Any,
    entries: list[dict[str, Any]],
    jwt: str | None,
    min_followers: int = 10,
    min_posts: int = 3,
    apply_ratio_filters: bool = True,
    require_role: bool = True,
) -> list[dict[str, Any]]:
    by_did = {entry["did"]: entry for entry in entries}
    enriched: list[dict[str, Any]] = []
    for index in range(0, len(entries), 25):
        batch = entries[index : index + 25]
        params = [("actors", entry["did"]) for entry in batch]
        try:
            data = api_get(session, "app.bsky.actor.getProfiles", params, jwt)
        except Exception as exc:
            print(f"Warning: profile lookup failed for batch {index // 25 + 1}: {exc}", flush=True)
            continue
        for profile in data.get("profiles") or []:
            if not isinstance(profile, dict):
                continue
            did = str(profile.get("did") or "")
            entry = by_did.get(did)
            if entry is None:
                continue
            viewer = profile.get("viewer") if isinstance(profile.get("viewer"), dict) else {}
            if viewer.get("following") or viewer.get("blockedBy") or viewer.get("blocking"):
                continue
            handle = str(profile.get("handle") or entry["handle"])
            display_name = str(profile.get("displayName") or "")
            description = str(profile.get("description") or "")
            text = profile_text({"displayName": display_name, "description": description})
            labels = profile.get("labels") if isinstance(profile.get("labels"), list) else []
            if is_excluded_actor(text, handle, labels):
                continue
            followers = int(profile.get("followersCount") or 0)
            following = int(profile.get("followsCount") or 0)
            posts = int(profile.get("postsCount") or 0)
            if followers < min_followers or posts < min_posts:
                continue
            if apply_ratio_filters and followers < 50 and following > 1000:
                continue
            if apply_ratio_filters and followers < 1000 and following > 5000:
                continue
            relevance = bio_score(text) + min(float(entry["query_hits"]), 6.0) * 0.35
            if require_role and not passes_role_filter(text):
                continue
            entry.update(
                {
                    "handle": handle,
                    "displayName": display_name,
                    "description": description,
                    "followers": followers,
                    "following": following,
                    "posts": posts,
                    "relevance": relevance,
                    "final_score": relevance + math.log10(min(followers, 20000) + 1) * 0.8,
                    "text": text,
                }
            )
            enriched.append(entry)
    return enriched


def latest_post_days(session: Any, did: str, jwt: str | None) -> float | None:
    try:
        data = api_get(
            session,
            "app.bsky.feed.getAuthorFeed",
            {"actor": did, "limit": 1, "filter": "posts_no_replies"},
            jwt,
        )
    except Exception:
        return None
    feed = data.get("feed") if isinstance(data.get("feed"), list) else []
    if not feed:
        return 9999.0
    post = feed[0].get("post") if isinstance(feed[0], dict) else {}
    indexed = str((post or {}).get("indexedAt") or "")
    parsed = scraper.parse_iso_datetime(indexed)
    if parsed is None:
        record = (post or {}).get("record") if isinstance((post or {}).get("record"), dict) else {}
        parsed = scraper.parse_iso_datetime(str(record.get("createdAt") or ""))
    if parsed is None:
        return None
    return max(0.0, (datetime.now(timezone.utc) - parsed).total_seconds() / 86400.0)


def shortlist_candidates(
    session: Any,
    jwt: str | None,
    excluded: set[str],
    wanted: int,
) -> list[dict[str, Any]]:
    TIERS = [
        {"min_score": 4.0, "require_ai_signal": True, "max_days": 180, "desc": "strict"},
        {"min_score": 2.0, "require_ai_signal": True, "max_days": 365, "desc": "relaxed"},
        {"min_score": 0.0, "require_ai_signal": True, "max_days": None, "desc": "ai-only"},
        {"min_score": 0.0, "require_ai_signal": False, "max_days": None, "desc": "non-spam"},
    ]
    accumulated: list[dict[str, Any]] = []
    accumulated_ids: set[str] = set()
    for tier in TIERS:
        all_candidates = search_candidates(session, jwt, excluded, page_depth=3 if tier["desc"] == "non-spam" else 1)
        # Pre-filter on cheap signals
        prefiltered: list[dict[str, Any]] = []
        for entry in all_candidates.values():
            text = profile_text(entry)
            ai = bool(AI_SIGNAL_RE.search(text))
            relevance = bio_score(text) + min(float(entry.get("query_hits") or 0), 6.0) * 0.35
            if tier["require_ai_signal"] and not ai:
                continue
            if tier["min_score"] is not None and relevance < tier["min_score"]:
                continue
            if not is_excluded_actor(text, entry["handle"], []):
                prefiltered.append(entry)
        # Enrich profiles with tier-aware settings
        enriched = enrich_profiles(
            session, prefiltered, jwt,
            min_followers=3 if tier["desc"] in ("ai-only", "non-spam") else 10,
            min_posts=1 if tier["desc"] in ("ai-only", "non-spam") else 3,
            apply_ratio_filters=tier["desc"] != "non-spam",
            require_role=tier["desc"] != "non-spam",
        )
        # Activity check (skip for last tier)
        if tier["max_days"] is not None:
            now = datetime.now(timezone.utc)
            for c in enriched:
                days = latest_post_days(session, c["did"], jwt)
                if days is not None and days > tier["max_days"]:
                    c["_filtered_out_days"] = True
                else:
                    c["_filtered_out_days"] = False
        # Collect until wanted
        for c in enriched:
            if len(accumulated) >= wanted:
                break
            did = c["did"]
            if did in accumulated_ids:
                continue
            if tier["desc"] == "non-spam" or not c.get("_filtered_out_days", False):
                c["tier"] = tier["desc"]
                accumulated.append(c)
                accumulated_ids.add(did)
        if len(accumulated) >= wanted:
            break
    # Sort by tier priority then by final_score desc
    tier_order = {"strict": 0, "relaxed": 1, "ai-only": 2, "non-spam": 3}
    accumulated.sort(key=lambda c: (tier_order.get(c.get("tier", "strict"), 0), c.get("final_score", 0)), reverse=False)
    return accumulated[:wanted]


def print_shortlist(candidates: list[dict[str, Any]], dry_run: bool) -> None:
    label = "Dry-run shortlist" if dry_run else "Following"
    print(f"\n{label} ({len(candidates)}):", flush=True)
    for index, candidate in enumerate(candidates, start=1):
        days = candidate.get("last_post_days")
        last_post = "unknown" if days is None else ("no posts" if days >= 9000 else f"{days:.0f}d ago")
        bio = scraper.normalize_text(candidate.get("description") or "")[:150]
        matched = ", ".join(candidate.get("matched_queries") or [])
        print(
            f"{index:2d}. @{candidate['handle']} | score {candidate['final_score']:.1f} | "
            f"{candidate['followers']} followers | {candidate['posts']} posts | last post {last_post}",
            flush=True,
        )
        if bio:
            print(f"    {bio}", flush=True)
        print(f"    matched: {matched}", flush=True)


def follow_actor(session: Any, jwt: str, did: str, subject_did: str) -> tuple[bool, int, str]:
    record = {
        "$type": "app.bsky.graph.follow",
        "subject": subject_did,
        "createdAt": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    }
    try:
        response = session.post(
            f"{AUTH_API}/com.atproto.repo.createRecord",
            headers={"Authorization": f"Bearer {jwt}"},
            json={"repo": did, "collection": "app.bsky.graph.follow", "record": record},
            timeout=30,
        )
    except Exception as exc:
        return False, 0, str(exc)
    if response.status_code >= 400:
        return False, response.status_code, response.text[:200]
    return True, response.status_code, ""


def main() -> int:
    dry_run = "--dry-run" in sys.argv or truthy(os.environ.get("BSKY_FOLLOW_DRY_RUN"))
    count = DEFAULT_COUNT
    if "--count" in sys.argv:
        try:
            count = int(sys.argv[sys.argv.index("--count") + 1])
        except (ValueError, IndexError):
            print("Invalid --count value; using default 20.", flush=True)
    env_count = os.environ.get("BSKY_FOLLOW_COUNT", "").strip()
    if env_count:
        try:
            count = int(env_count)
        except ValueError:
            print(f"Invalid BSKY_FOLLOW_COUNT={env_count!r}; using default 20.", flush=True)
    count = max(1, min(count, 50))

    try:
        delay = float(os.environ.get("BSKY_FOLLOW_DELAY", str(DEFAULT_DELAY)))
    except ValueError:
        delay = DEFAULT_DELAY
    delay = max(0.0, delay)

    handle = os.environ.get("BLUESKY_HANDLE", "").strip()
    password = os.environ.get("BLUESKY_APP_PASSWORD", "").strip()
    session = build_requests_session()
    jwt: str | None = None
    did = ""
    if handle and password:
        try:
            jwt, did = login(session, handle, password)
        except Exception as exc:
            print(f"Bluesky login error: {exc}", flush=True)
            if not dry_run:
                return 1
    elif not dry_run:
        print("Bluesky secrets are not configured; skipping follows.", flush=True)
        return 0

    stored_followed, attempted = load_state()
    actor = did or handle
    existing_follows = get_existing_follows(session, actor, jwt) if actor else set()
    already_followed = stored_followed | existing_follows
    print(
        f"Follow routine: existing={len(existing_follows)} stored={len(stored_followed)} "
        f"attempted={len(attempted)} target={count} dry_run={dry_run}",
        flush=True,
    )

    excluded = already_followed | attempted | ({did} if did else set())
    selected = shortlist_candidates(session, jwt, excluded, count)
    if not selected:
        print("No new matching experts found right now.", flush=True)
        return 0

    print_shortlist(selected, dry_run)
    if dry_run:
        print("\nDry run only; no follow records created and no state saved.", flush=True)
        return 0

    succeeded: list[str] = []
    failed: list[str] = []
    new_attempted: set[str] = set()
    for index, candidate in enumerate(selected, start=1):
        ok, status, detail = follow_actor(session, str(jwt), did, candidate["did"])
        if status == 429:
            print(f"[429 rate-limited] stopping follows at [{index}/{len(selected)}]", flush=True)
            break
        new_attempted.add(candidate["did"])
        if ok:
            succeeded.append(candidate["handle"])
            stored_followed.add(candidate["did"])
            print(f"[{index}/{len(selected)}] Followed @{candidate['handle']}", flush=True)
        else:
            failed.append(candidate["handle"])
            print(
                f"[{index}/{len(selected)}] Follow failed for @{candidate['handle']} "
                f"(status={status}) {detail}",
                flush=True,
            )
        if index < len(selected) and delay:
            time.sleep(delay)

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sd = stored_followed.get("daily_counts", {})
    sd[today] = sd.get(today, 0) + len(succeeded)
    saved = {"followed_dids": sorted(stored_followed), "attempted_dids": sorted(attempted | new_attempted), "daily_counts": sd}
    save_state(saved)
    print(
        f"\nDone: followed {len(succeeded)}, failed {len(failed)}. "
        f"State saved to {BSKY_FOLLOW_STATE_PATH}.",
        flush=True,
    )
    return 0 if succeeded or not failed else 1


if __name__ == "__main__":
    sys.exit(main())
