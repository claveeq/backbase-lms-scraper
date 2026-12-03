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
   - Instead of manually copying cURLs, Bearer tokens, or cookies from DevTools, `browser_bridge.py` connects to your open Google Chrome tab via AppleScript to securely retrieve your active `access_token` and Docebo session cookies at runtime.
2. **Tab Matching & Conflict Prevention:**
   - If you pass a specific URL (e.g., `https://learn.backbase.com/learn/learning-plans/136/backbase-training-for-android-developers-c`), the bridge matches that exact open tab across your browser windows.
   - If you omit the URL, it automatically targets whichever Backbase tab is currently active and focused in Chrome.
   - Having multiple tabs open for different learning paths will **never** cause conflicts or overwrite each other.
3. **Anti-Detection & Safe Extraction:**
   - Sends strictly passive `GET` requests with randomized human delays (2.0–5.0 seconds).
   - Never invokes progress/completion beacons (`cmi.core.lesson_status`, `CommitData`) that could flag account activity.
   - Downloads all heavy assets directly from edge CDNs (`cdn5.dcbstatic.com` & `fast.wistia.net`).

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
- `--limit <N>`: Only scrape the first N lessons (useful for a pilot run).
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
│   ├── images/
│   └── videos/
└── 02_way_of_working_101/
```

---

## Troubleshooting: Empty Course Folders (Root Cause & Fix)

### Symptom
A batch run of a Learning Path left some course folders present but completely
empty (no `.md`, no `images/`, no `videos/`).

### Root Cause (two compounding issues)

1. **Unsupported Articulate Rise payload variant.**
   Rise ships course data in at least four different shapes depending on the
   package version:

   | Variant | Where the payload lives |
   |---|---|
   | Legacy | inline `deserialize("<base64>")` in `scormcontent/index.html` |
   | Classic | `window.courseData = "<base64>"` in `index.html` |
   | Multi-locale | `locales/und.js` → `__resolveJsonp("course:und", "<base64>")` |
   | **New Rise runtime** | `runtime-data.js` → `__jsonp("runtime-data.js", "<base64>")` |

   Older versions of `scrape_rise_course.py` only understood the first three.
   Any course using the new `runtime-data.js` runtime raised
   `ValueError: Could not locate serialized courseData` — exactly what happened
   to the `FE Essentials` and `Certification Exam` courses.

2. **Directories were created before the payload was validated.**
   `run_scraper()` used to call `os.makedirs(out_dir)` *before* fetching and
   decoding the course JSON. When decoding failed the folder (and its `images/`
   and `videos/` subfolders) stayed on disk, so the failure looked like "empty
   folders" instead of a visible error.

### Fix Applied

- **`scrape_rise_course.py`**
  - Added a fourth resolver strategy: fetch `runtime-data.js` and decode
    `__jsonp("runtime-data.js", "<base64>")`.
  - Moved all `os.makedirs()` calls *after* successful payload decoding, so a
    failed course never leaves an empty directory behind.
  - Refuses to run when a decoded course reports `0 lessons`.
- **`discover_and_scrape.py`**
  - On a per-package failure, deletes the target folder if it contains no `.md`.
  - After the run, deletes any course folder with zero scraped `.md` files.
  - Prints a `Success: N, Failed: M` summary so silent gaps are impossible.

### Verifying an Archive Is Complete

```bash
find "<archive-dir>" -type d -empty          # should print nothing
find "<archive-dir>" -name "*.md" | wc -l    # lesson count
```

If a course still fails, re-run just that course with a fresh SCORM URL
(`auth_code` values expire) and confirm the console prints
`Found course: '<title>' with N lessons.`
