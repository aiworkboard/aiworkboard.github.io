#!/usr/bin/env python3
"""Print the weekly GitHub Release digest (top 15 highest-paying jobs) as Markdown."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import scraper  # noqa: E402
from config import OUTPUT_PATH, PLATFORM_ORDER  # noqa: E402


def main() -> int:
    jobs = [job for job in scraper.load_existing(OUTPUT_PATH) if isinstance(job, dict)]
    ranked = sorted(
        jobs,
        key=lambda job: (
            scraper.parse_pay_score(job.get("pay")),
            str(job.get("updated_at") or ""),
            str(job.get("title") or "").lower(),
        ),
        reverse=True,
    )[:15]
    web_url = scraper.resolve_web_app_url()
    raw_jobs_url = scraper.resolve_raw_jobs_url()
    today = datetime.now(timezone.utc).strftime("%B %d, %Y")

    lines = [
        f"# Weekly AIworkboard Digest — {today}",
        "",
        f"**{len(jobs)} active remote roles** across {len(PLATFORM_ORDER)} platforms. "
        "Here are the 15 highest-paying opportunities on the board right now.",
        "",
    ]

    if ranked:
        lines.extend(
            [
                "| # | Role | Platform | Category | Pay | Apply |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        for index, job in enumerate(ranked, 1):
            title = scraper.markdown_escape_text(job.get("title"))
            platform = scraper.markdown_escape_text(job.get("platform"))
            category = scraper.markdown_escape_text(job.get("category"))
            pay = scraper.markdown_escape_text(job.get("pay"))
            apply_url = scraper.markdown_url(job.get("apply_url"))
            lines.append(
                f"| {index} | [{title}]({apply_url}) | {platform} | {category} | {pay} | [Apply →]({apply_url}) |"
            )
    else:
        lines.append("No active jobs are available right now. Check back after the next sync.")

    lines.extend(
        [
            "",
            f"**[Browse all {len(jobs)} jobs on the live board →]({scraper.markdown_url(web_url)})**",
            "",
            f"- JSON feed: {scraper.markdown_url(raw_jobs_url)}",
            f"- RSS feed: {scraper.markdown_url(web_url + 'feed.xml')}",
            "",
            "_Apply links may be affiliate links. They cost you nothing extra and help keep this board free._",
        ]
    )
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
