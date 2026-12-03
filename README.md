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

## How It Works

1. **Zero-Manual Authentication:**
   - Instead of manually copying cURLs, Bearer tokens, or cookies from DevTools, `browser_bridge.py` connects to your open Google Chrome tab via AppleScript to securely retrieve your active `access_token` and Docebo session cookies at runtime.
2. **Tab Matching & Conflict Prevention:**
   - If you pass a specific URL, the bridge matches that exact open tab across your browser windows.
   - If you omit the URL, it automatically targets whichever Backbase tab is currently active and focused in Chrome.
   - Having multiple tabs open for different learning paths will **never** cause conflicts.
3. **Anti-Detection & Safe Extraction:**
   - Sends strictly passive `GET` requests with randomized human delays (2.0-5.0 seconds).
   - Never invokes progress/completion beacons (`cmi.core.lesson_status`, `CommitData`).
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
- `--limit <N>`: Only scrape the first N lessons (pilot run).
- `--link-mode auto|symlink|junction|copy`: How shared modules are linked (default `auto`).
- `--no-shared`: Disable the `shared/` pool; every plan keeps its own copy.
- `--token <BEARER_TOKEN>`: Manually supply a token if Chrome is closed.

---

## Output Structure

```text
extracted-courses/
├── shared/                                   # modules used by >1 learning path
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

## Troubleshooting: Empty Course Folders (Root Cause & Fix)

### Symptom
A batch run left some course folders present but completely empty.

### Root Cause (two compounding issues)

1. **Unsupported Articulate Rise payload variant.** Rise ships course data in at least
   four shapes: inline `deserialize("<base64>")`, `window.courseData = "<base64>"`,
   `locales/und.js` -> `__resolveJsonp(...)`, and `runtime-data.js` -> `__jsonp(...)`.
   Older versions only understood the first three, so every course using the new
   `runtime-data.js` runtime raised `ValueError: Could not locate serialized courseData`
   (this is what hit the `FE Essentials` and `Certification Exam` courses).
2. **Directories were created before the payload was validated.** `run_scraper()` called
   `os.makedirs(out_dir)` *before* decoding, so a failure left an empty course folder (and
   its `images/` / `videos/`) behind.

### Fix Applied

- `scrape_rise_course.py`: added the fourth resolver strategy; moved every `os.makedirs()`
  *after* successful decoding; refuses to run when a decoded course reports `0 lessons`.
- `discover_and_scrape.py`: deletes any target folder left with no `.md`, sweeps empty
  course folders after the run, and prints a `Success / Failed` summary.

### Verifying an Archive Is Complete

```bash
find "<archive-dir>" -type d -empty          # should print nothing
find "<archive-dir>" -name "*.md" | wc -l    # lesson count
```

---

## Why Some Videos Were Missing (Root Cause & Fix)

### Symptom
`12_entitlements_101` (and several FE Essentials courses) produced transcripts but no
video, and some lessons showed a bare `### Video: Video Presentation` heading.

### Root Cause
Articulate Rise wraps media in a `multimedia` block, and the media can be one of four
forms. The parser only recognised third-party **Wistia embeds** (`media.embed`).

| Block form | Payload | Where the file lives |
|---|---|---|
| Code snippet | `items[].code` + `variant: "code"` | inline text, no file |
| Attachment | `media.attachment.key` | `<scormcontent>/assets/<key>` |
| **Native Rise video** | `media.video.key` | `<scormcontent>/assets/<key>` |
| Third-party embed | `media.embed` (Wistia/Embedly) | `fast.wistia.net` |

So Entitlements 101 (all native `media.video`) downloaded nothing, while the block still
emitted a video heading. FE Essentials `code` / `attachment` blocks produced empty headings
and their `.zip` starter apps were never fetched.

### Fix Applied

`parse_lesson()` dispatches on the actual media form: `code` -> fenced block;
`media.attachment` -> `attachments/`; `media.video` -> `videos/` from `assets/<key>`;
`media.embed` -> Wistia; **no media -> block skipped** (no empty heading).

### Verified

| Check | Result |
|---|---|
| `12_entitlements_101` videos | 20 MP4s downloaded |
| Empty video headings across archive | 0 |
| Starter `.zip` attachments | downloaded into `attachments/` |

---

## Duplicate Folders (Root Cause & Fix)

### Root Cause: two different slug rules

Each script had its own `sanitize()` and they disagreed - one kept `-`
(`01_product_basics_-_banking_products`), the other replaced every non-alphanumeric char
(`01_product_basics___banking_products`). The same package therefore resolved to two paths
across runs, nothing overwrote anything, and every count was silently double-counted.

### Fix Applied

1. **One canonical slug everywhere**: `re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_')`.
2. **`normalize_layout.py`** merges duplicate sibling folders into the canonical name
   (keeping the larger/newer file), flattens stray package dirs, and never follows symlinks.
3. **`discover_and_scrape.py` self-heals** by running the normaliser and rebuilding the index.
4. **`generate_root_readme.py`** resolves folder names from disk, so the index cannot drift.

### Verified

| | Before | After |
|---|---|---|
| Duplicate sibling folders | 21 | **0** |
| Markdown lessons | 353 (75 duplicates) | **278** |
| MP4 videos | 131 (27 duplicates) | **104** |
| Diagrams | 441 (104 duplicates) | **337** |

---

## Shared Module Pool (`shared/`)

Learning paths overlap heavily. In the two plans scraped so far, **6 modules are the same
SCORM packages** (Product Basics x2, Way of Working 101, Architecture Basics x2,
Entitlements 101) - **347 MB stored twice**.

Modules that appear in more than one learning path are stored **once** in a neutral pool and
every plan links to it:

```text
extracted-courses/
├── shared/                                  # single source of truth
│   ├── .registry.json                       # identity + hash + referenced_by
│   ├── entitlements_101/
│   ├── way_of_working_101/
│   ├── product_basics_banking_products/
│   ├── product_basics_supporting_platform/
│   ├── architecture_basics_technology/
│   └── architecture_basics_environments/
├── backbase-frontend-training-c/
│   └── 12_entitlements_101   -> ../shared/entitlements_101
└── backbase-training-for-devops-c/
    └── 04_entitlements_101   -> ../shared/entitlements_101
```

**No plan points at another plan.** Every link resolves into the neutral `shared/` pool, so
plans stay independent peers - deleting one plan never breaks another.

### Identity rule

* **primary key** - the content-addressed Docebo package id inside the SCORM URL
  (`.../scorm/<40-hex>/scormcontent/index.html`)
* **verification** - sha256 over `(relative path, size)` of every file in the module

Same key **and** same hash -> reuse. Same key but a different hash means the course was
updated upstream: both copies are kept (second suffixed with a hash prefix) and a warning is
printed - stale content is never served silently.

### Link strategies (in order, `--link-mode auto`)

| Order | Mechanism | Platform | Admin needed |
|---|---|---|---|
| 1 | directory **symlink** | macOS, Linux, Windows **with Developer Mode** | No |
| 2 | directory **junction** (`mklink /J`) | Windows, NTFS local volumes | **No** |
| 3 | **copy** (warning printed) | anything else | No |

**Windows notes**

* Symlinks on Windows need *Settings -> Update & Security -> For developers -> Developer Mode*
  (otherwise `os.symlink` raises `OSError: [WinError 1314]`).
* Without Developer Mode the store **automatically falls back to directory junctions**, which
  need no elevation. Junctions only work on local NTFS volumes.
* `git config core.symlinks` defaults to `false` on Windows - symlinks are then checked out as
  small text files. Either enable it (`git config --global core.symlinks true`) or rely on
  junctions, which git simply ignores.
* `materialize()` replaces links with real copies when you need a self-contained folder.

### Commands

```bash
SK=~/.cline/skills/backbase-lms-scraper/scripts

python3 $SK/shared_store.py --archive-root ./extracted-courses --dry-run   # preview
python3 $SK/shared_store.py --archive-root ./extracted-courses             # apply
python3 $SK/shared_store.py --archive-root ./extracted-courses --verify    # health

python3 -c "import sys; sys.path.insert(0,'$SK'); from shared_store import materialize; \
  materialize('./extracted-courses','backbase-training-for-devops-c')"
```

During a normal scrape the orchestrator does this for you: `discover_and_scrape.py` relocates
after extraction, then re-normalises the layout and rebuilds `README.md`.

### Skip-the-download fast path

If a package is already in `shared/` with the **same `package_key`**, the scraper creates the
link and **skips the entire network fetch** - no SCORM request, no image downloads, no Wistia
calls. Re-scraping a plan whose modules are all shared takes milliseconds.

### Verified on the two existing archives

| | Before | After |
|---|---|---|
| Module copies physically on disk | 12 (6 x 2) | **6** |
| `shared/` size | - | 348 MB |
| `backbase-frontend-training-c` | 1079 MB | **733 MB** |
| `backbase-training-for-devops-c` | 347 MB | **4 KB** (all linked) |
| `extracted-courses/` total | 1426 MB | **~1081 MB** |
| Broken links | - | **0** |
| `video-links == mp4` invariant | - | **holds for every course** |
| Physically duplicated modules remaining | 6 | **0** |
