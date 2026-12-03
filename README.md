# Backbase LMS & SCORM Scraper (`backbase-lms-scraper`)

Official skill and CLI toolkit to extract and archive courses, learning paths/plans, diagrams, quizzes, and 1080p HD videos from **Backbase Academy / Docebo LMS** (`learn.backbase.com`).

---

## Important Prerequisites & Requirements

### 1. Account Subscription & Access Level
- You must log in using an active **licensed paid Backbase / BPI enterprise account**.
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
   - Having multiple tabs open for different learning paths (e.g., Android, DevOps, Frontend) will **never** cause conflicts or overwrite each other—each path writes into its own dedicated folder.
3. **Anti-Detection & Safe Extraction:**
   - Sends strictly passive `GET` requests with randomized human delays (2.0–5.0 seconds).
   - Never invokes progress/completion beacons (`cmi.core.lesson_status`, `CommitData`) that could flag account activity.
   - Downloads all heavy assets (1080p MP4 videos, slide illustrations, JSON payloads) directly from edge CDNs (`cdn5.dcbstatic.com` & `fast.wistia.net`).

---

## Usage Scenarios & Commands

### Scenario 1: Scrape an Entire Learning Path by URL
Scrape all courses, lessons, diagrams, quizzes, and HD videos in a learning path (e.g., Android Developers):

```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py \
  "https://learn.backbase.com/learn/learning-plans/136/backbase-training-for-android-developers-c" \
  --out-dir "./extracted-courses/android-developers"
```

### Scenario 2: Scrape a Specific Course Inside a Learning Path (`--course`)
If you only want to extract a single course (e.g., *Architecture Basics*) from a learning path:

```bash
# Target by course name:
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py \
  "https://learn.backbase.com/learn/learning-plans/136/backbase-training-for-android-developers-c" \
  --course "Architecture Basics" \
  --out-dir "./extracted-courses/architecture-basics-only"

# Target by course ID:
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py \
  "https://learn.backbase.com/learn/learning-plans/136/backbase-training-for-android-developers-c" \
  --course "668" \
  --out-dir "./extracted-courses/architecture-basics-only"
```

### Scenario 3: Zero-Manual Mode (Current Focused Chrome Tab)
If you already have the learning path open in your frontmost Chrome tab, omit the URL completely:

```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py
```
