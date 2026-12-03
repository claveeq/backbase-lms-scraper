---
name: backbase-lms-scraper
description: Scrape and archive Backbase Academy / Docebo LMS courses, learning paths, and Articulate Rise SCORM packages. Requires an active licensed paid Backbase account enrolled in target learning paths open in Google Chrome. Converts lessons, exercises, quizzes, and transcripts to structured Markdown, downloads diagrams/illustrations locally, and fetches HD MP4 videos from Wistia/Docebo CDNs with zero bot-detection risk. Deduplicates modules shared across learning paths into a shared/ pool. Supports scraping entire learning plans or targeting specific individual courses via --course filter.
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
     Click **View** -> **Developer** -> Check **Allow JavaScript from Apple Events**.
  2. Keep `learn.backbase.com` open in at least one Google Chrome tab.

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
- `--link-mode auto|symlink|junction|copy`: How shared modules are linked (default `auto`).
- `--no-shared`: Disable the `shared/` pool; every plan keeps its own copy.
- `--token <BEARER_TOKEN>`: Manually supply a token if Chrome is closed.

---

## Output Structure

```text
extracted-courses/
├── shared/                                  # modules used by >1 learning path
│   ├── .registry.json
│   └── entitlements_101/  (.module.json, lessons, images/, videos/, attachments/)
├── backbase-frontend-training-c/
│   ├── 01_product_basics/01_product_basics_banking_products -> ../../shared/...
│   └── 12_entitlements_101                                  -> ../shared/entitlements_101
└── backbase-training-for-devops-c/
    └── 04_entitlements_101                                  -> ../shared/entitlements_101
```

Each course folder holds: `README.md` index, `NN_*.md` lessons, `images/`,
`videos/`, `attachments/` and a hidden `.module.json` sidecar.

---

## Architecture Notes & Known Failure Modes

### Articulate Rise payload variants (all supported)

`scrape_rise_course.py` resolves course data in this order and must keep all four
strategies, because Rise packages in the same Learning Path can use different ones:

1. `deserialize("<base64>")` inline in `scormcontent/index.html` (legacy)
2. `window.courseData = "<base64>"` (classic)
3. `locales/und.js` -> `__resolveJsonp("course:und", "<base64>")` (multi-locale)
4. `runtime-data.js` -> `__jsonp("runtime-data.js", "<base64>")` (new Rise runtime)

If a future Rise version introduces a fifth variant, `fetch_rise_course_data()`
raises `ValueError` with the URL so it can be diagnosed instead of silently
producing empty folders.

### Never create output folders before the payload is validated

`run_scraper()` decodes the course JSON **first**, then creates `images/`,
`videos/` and `attachments/`. `discover_and_scrape.py` additionally self-heals by
removing folders that contain zero scraped `.md` files. Any refactor that moves
`os.makedirs()` earlier reintroduces the "empty folder" bug seen in earlier batches.

### Multimedia block forms (all four must stay supported)

| Form | Payload | Asset URL |
|---|---|---|
| Code snippet | `items[].code` (`variant: "code"`) | none (rendered as fenced code) |
| Attachment | `media.attachment.key` | `<scormcontent>/assets/<key>` -> `attachments/` |
| Native Rise video | `media.video.key` | `<scormcontent>/assets/<key>` -> `videos/` |
| Third-party embed | `media.embed` (Wistia/Embedly) | `fast.wistia.net` -> `videos/` |

Regression to avoid: assuming every multimedia block is a Wistia `embed`. That bug
dropped all 20 videos from `Entitlements 101` (native `media.video`) and produced
dozens of empty video headings plus missing `.zip` attachments.

### One canonical folder slug everywhere

`re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_')`. Divergent slug rules across
scripts created duplicate sibling folders (`..._-_banking_products` next to
`...___banking_products`) and silently doubled every count. `normalize_layout.py`
merges such duplicates and never follows symlinks.

### Expiring SCORM `auth_code`

The `auth_code` embedded in `launcher_full.html` is single-use and short-lived.
Always resolve a fresh one through `/learn/v1/lo/<id_org>:<id_resource>/play`
immediately before calling `LoadRemoteSco`; reusing a stale code returns
`{"success": false, "invalidOrExpiredToken": true}`.

### Shared module pool (`shared/`)

Modules appearing in **more than one learning path** are stored once in
`<archive-root>/shared/<module_slug>/` and every plan holds a link to that neutral pool.
No plan links to another plan, so plans stay independent peers.

* Identity: content-addressed Docebo package id from the SCORM URL, verified with a
  sha256 over `(relpath, size)` of the module.
* Link strategies (`--link-mode auto`): **symlink** -> **Windows junction** -> **copy**.
  Symlinks need Developer Mode on Windows; `mklink /J` junctions do not. Use
  `materialize()` to restore real copies before zipping a single plan.
* `discover_and_scrape.py` relocates automatically after extraction and skips the whole
  download when a package already lives in `shared/` with the same `package_key`.
* Manual tools: `shared_store.py --archive-root <dir> [--dry-run] [--verify]`.
