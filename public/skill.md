---
name: aiworkboard-job-finder
description: Find remote AI-training jobs on AIworkboard that match a project's tech stack, from the command line. Use when the user asks for paid remote work, side gigs, annotation or model-evaluation jobs, or wants to know which AIworkboard roles fit their skills.
---

# AIworkboard job finder

AIworkboard is a free job board for remote AI training, data annotation and model
evaluation roles. Four platforms post there: Mercor, Micro1, Begun and Terac.
Listings refresh about every hour. A role is removed after 72 hours without
re-verification. Apply links are referral links.

## Where this skill lives

AIworkboard is a public Open Agentic Web site. Agents can find the site files
here:

| File | Purpose |
| --- | --- |
| `/skill.md` | This skill. |
| `/agent-manifest.json` | Open Agentic Web manifest for the site. |
| `/.well-known/nsdeploy-agent.json` | Network descriptor. |
| `/llms.txt` and `/llms-full.txt` | Site summaries for language models. |
| `/jobs.json` | Live job feed. This is the only data source you need. |

The base URL is `https://aiworkboard.github.io`. Read this skill once, then run
the steps below.

## What you need

- `curl` and `jq`. If `jq` is missing, use Python 3.
- Read access to the user's project folder, to find the tech stack.

## Step 1: Read the project stack

Look for the package files and list the main skills:

| File | What to read |
| --- | --- |
| `package.json` | `dependencies`, `devDependencies`, `scripts` |
| `pyproject.toml`, `requirements.txt`, `setup.py` | packages, ML and data libraries |
| `Cargo.toml` | crates (Rust work) |
| `go.mod` | modules (Go work) |
| `pom.xml`, `build.gradle` | Java or Kotlin work |
| `DESCRIPTION`, `*.R` | R and statistics work |

```bash
ls package.json pyproject.toml requirements.txt Cargo.toml go.mod 2>/dev/null
jq -r '.dependencies, .devDependencies | keys[]' package.json 2>/dev/null
grep -E '^[a-zA-Z0-9_.-]+' requirements.txt 2>/dev/null
```

Then turn the stack into **keywords**, for example:

| Stack signs | Keywords to search |
| --- | --- |
| TypeScript, React, Node, Go, Rust | code, software, developer, engineer, programming |
| PyTorch, pandas, scikit-learn, Jupyter | data science, machine learning, python, statistics |
| SQL, QuickBooks, Excel, audit, accounts | accounting, finance, audit, bookkeeping |
| Contract, paralegal, JD, LLB | legal, contract, attorney, paralegal |
| Nursing, MD, clinical, pharmacy | medical, clinical, nursing, healthcare |
| Translation, Spanish, French, bilingual | translation, language, localization |
| Figma, Photoshop, video editing, copywriting | design, creative, writing, content |

No code stack? Use the job title the user names, or their stated profession.

## Step 2: Get the jobs

```bash
curl -sS https://aiworkboard.github.io/jobs.json -o /tmp/aiworkboard-jobs.json
```

Check the shape before you query it:

```bash
jq -r 'keys' /tmp/aiworkboard-jobs.json
jq -r '.total_jobs, .last_updated' /tmp/aiworkboard-jobs.json
jq -r '.jobs[0] | keys' /tmp/aiworkboard-jobs.json
```

Expected keys:

- Top level: `total_jobs`, `last_updated`, `links`, `platforms`, `categories`,
  `regions`, `jobs`.
- Each job: `id`, `title`, `platform`, `platform_slug`, `category`,
  `category_slug`, `region`, `region_slug`, `pay`, `description`, `apply_url`,
  `source_url`, `posted_at`, `updated_at`, `one_time`, `detail_url`,
  `board_url`.

If `jobs` is missing, stop and report the change to the user. Do not guess field
names. `description` may be short (about 240 characters). Open `detail_url` when
the user needs the full text.

## Step 3: Rank the matches

Write one regex from your keywords, then score each job. A title match is worth
more than a description match.

```bash
KEYWORDS='python|data science|machine learning|pandas|annotation'
jq -r --arg k "$KEYWORDS" '
  [ .jobs[]
    | select((.title + " " + .description) | test($k; "i"))
    | { title, platform, pay, region, detail_url,
        score: (if (.title | test($k; "i")) then 2 else 1 end) } ]
  | sort_by(-.score, .title) | .[:10] | .[]
  | "\(.score) | \(.title) | \(.platform) | \(.pay) | \(.region) | \(.detail_url)"
' /tmp/aiworkboard-jobs.json
```

Python fallback:

```bash
python3 - <<'PY'
import json, re
KEYWORDS = "python|data science|machine learning|pandas|annotation"
jobs = json.load(open("/tmp/aiworkboard-jobs.json"))["jobs"]
pat = re.compile(KEYWORDS, re.I)
hits = [j for j in jobs if pat.search(j["title"] + " " + j.get("description", ""))]
hits.sort(key=lambda j: (not pat.search(j["title"]), j["title"]))
print(len(jobs), "jobs;", len(hits), "matches")
for j in hits[:10]:
    print(f'- {j["title"]} | {j["platform"]} | {j["pay"]} | {j["region"]} | {j["detail_url"]}')
PY
```

Filters you can add with `select`:

- Platform: `.platform_slug == "mercor"` (`mercor`, `micro1`, `begun`, `terac`).
- Region: `.region_slug == "europe"` or `"open-worldwide"`.
- Category: `.category_slug == "engineering-coding"`.
- New only: compare `posted_at` with the time 24 hours ago.

Region slugs: `open-worldwide`, `north-america`, `europe`, `asia`,
`latin-america`.

Category slugs: `engineering-coding`, `language-translation`,
`healthcare-medical`, `finance-accounting`, `legal`, `design-creative-media`,
`general-annotation`, `one-time`.

## Step 4: Report

Give a short list, best match first. For each role, show:

1. Title, platform and pay.
2. Region and category.
3. The link from `detail_url`.
4. One line on why it fits the stack.

Then give the apply links. Say that the links are referral links, and that the
board is free for the user. Do not make up jobs that are not in the file. If
there are no matches, say so and list the closest titles.

## Notes

- Do not edit or republish the feed. Read it only.
- Re-fetch `jobs.json` for each new request. It changes every hour.
- One request to `jobs.json` is enough for all queries. Keep it in `/tmp`.
