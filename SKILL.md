---
name: backbase-lms-scraper
description: Scrape and archive Backbase Academy / Docebo LMS courses, learning paths, and Articulate Rise SCORM packages. Requires an active licensed paid Backbase account enrolled in target learning paths open in Google Chrome. Converts lessons, exercises, quizzes, and transcripts to structured Markdown, downloads diagrams/illustrations locally, and fetches HD MP4 videos from Wistia/Docebo CDNs with zero bot-detection risk. Supports scraping entire learning plans or targeting specific individual courses via --course filter.
---

# Backbase LMS & SCORM Scraper (`backbase-lms-scraper`)

Official skill and CLI toolkit to extract and archive courses, learning paths/plans, diagrams, quizzes, and 1080p HD videos from **Backbase Academy / Docebo LMS** (`learn.backbase.com`).

---

## Important Prerequisites & Requirements

### 1. Account Subscription & Access Level
- You must log in using an active **licensed paid Backbase enterprise account**.
- Your account must have **active subscription access / enrollment** for the specific learning paths you intend to scrape (e.g. Android, Frontend, DevOps, iOS, or Backend learning plans).

### 2. Browser Environment
- **Google Chrome Only:** The automated zero-manual browser bridge is currently **designed and tested exclusively for Google Chrome** on macOS.
- **One-Time Chrome Setting (Zero-Manual Mode):**
  1. In **Google Chrome** menu bar:
     Click **View** → **Developer** → Check **Allow JavaScript from Apple Events**.
  2. Keep `learn.backbase.com` open in at least one Google Chrome tab.

---

## How It Works

1. **Zero-Manual Authentication:**
   - `browser_bridge.py` connects to your open Google Chrome tab via AppleScript to retrieve your active `access_token` and Docebo session cookies at runtime — no DevTools copying required.
2. **Tab Matching & Conflict Prevention:**
   - If you pass a specific URL, the bridge matches that exact open tab across your browser windows.
   - If you omit the URL, it targets whichever Backbase tab is currently focused in Chrome.
   - Multiple tabs / multiple learning paths never conflict; each writes into its own folder.
3. **Anti-Detection & Safe Extraction:**
   - Strictly passive `GET` requests with randomized human delays (2.0–5.0 s).
   - Never invokes progress/completion beacons (`cmi.core.lesson_status`, `CommitData`).
   - Heavy assets are pulled from edge CDNs (`cdn5.dcbstatic.com`, `fast.wistia.net`).

---

## Usage Scenarios & Commands

### Scenario 1: Scrape an Entire Learning Path by URL
```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py \
  "https://learn.backbase.com/learn/learning-plans/136/backbase-training-for-android-developers-c" \
  --out-dir "./extracted-courses/android-developers"
```

### Scenario 2: Scrape a Specific Course Inside a Learning Path (`--course`)
```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py \
  "https://learn.backbase.com/learn/learning-plans/136/backbase-training-for-android-developers-c" \
  --course "Architecture Basics" \
  --out-dir "./extracted-courses/architecture-basics-only"
```

### Scenario 3: Zero-Manual Mode (Current Focused Chrome Tab)
```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py
```

### Scenario 4: Scrape a Direct Course URL
```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py \
  "https://learn.backbase.com/learn/courses/477/way-of-working-101"
```

### Scenario 5: Scrape Any Direct SCORM Package URL
```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/scrape_rise_course.py \
  --url "<SCORM_INDEX_URL>" \
  --out-dir "./output-folder"
```

---

## Helpful CLI Flags
- `--course "<NAME_OR_ID>"`: Filter and scrape only a specific course from a learning path.
- `--no-videos`: Skip downloading HD MP4 video streams.
- `--out-dir <PATH>`: Custom destination folder path.
- `--limit <N>`: Only scrape the first N lessons (pilot run).
- `--token <BEARER_TOKEN>`: Manually supply a token if Chrome is closed.

---

## Output Structure

```text
extracted-courses/<learning-path-name>/
├── README.md                                  # Master Table of Contents
├── 01_product_basics/
│   ├── README.md                              # Course Index
│   ├── 01_introduction.md
│   ├── 03_knowledge_check.md                  # Quiz with [x] answers + explanations
│   ├── images/                                # High-res diagrams (.png/.jpg)
│   └── videos/                                # 1080p HD MP4 videos
└── 02_way_of_working_101/
```

---

## Architecture Notes & Known Failure Modes

### Articulate Rise payload variants (all supported)

`scrape_rise_course.py` resolves course data in this order and must keep all four
strategies, because Rise packages inside a single Learning Path can use different ones:

1. `deserialize("<base64>")` inline in `scormcontent/index.html` (legacy)
2. `window.courseData = "<base64>"` (classic)
3. `locales/und.js` → `__resolveJsonp("course:und", "<base64>")` (multi-locale)
4. `runtime-data.js` → `__jsonp("runtime-data.js", "<base64>")` (new Rise runtime)

If a future Rise version adds a fifth variant, `fetch_rise_course_data()` raises
`ValueError` naming the URL, so it fails loudly instead of silently producing
empty folders.

### Never create output folders before the payload is validated

`run_scraper()` decodes the course JSON **first**, then creates `images/` and
`videos/`. `discover_and_scrape.py` additionally self-heals by deleting any
folder containing zero scraped `.md` files and prints a `Success: N, Failed: M`
summary. This is a hard rule: moving `os.makedirs()` earlier reintroduces the
"empty folder" bug observed in earlier batch runs.

### Expiring SCORM `auth_code`

The `auth_code` embedded in `launcher_full.html` is single-use and short-lived.
Always resolve a fresh one via `/learn/v1/lo/<id_org>:<id_resource>/play`
immediately before calling `LoadRemoteSco`; reusing a stale code returns
`{"success": false, "invalidOrExpiredToken": true}`.
