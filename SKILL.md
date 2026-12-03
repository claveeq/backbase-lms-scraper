---
name: backbase-lms-scraper
description: Scrape and archive Backbase Academy / Docebo LMS courses, learning paths, and Articulate Rise SCORM packages. Requires an active licensed paid Backbase account enrolled in target learning paths open in Google Chrome. Converts lessons, exercises, quizzes, and transcripts to structured Markdown, downloads diagrams/illustrations locally, and fetches HD MP4 videos from Wistia/Docebo CDNs with zero bot-detection risk. Supports scraping entire learning plans or targeting specific individual courses via --course filter.
---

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

## Usage Scenarios & Commands

### Scenario 1: Scrape an Entire Learning Path by URL
Scrape all courses, lessons, diagrams, quizzes, and HD videos in a learning path (e.g., Android Developers):

```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py \
  "https://learn.backbase.com/learn/learning-plans/136/backbase-training-for-android-developers-c" \
  --out-dir "./extracted-courses/android-developers"
```

### Scenario 2: Scrape a Specific Course Inside a Learning Path (`--course`)
```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py \
  "https://learn.backbase.com/learn/learning-plans/136/backbase-training-for-android-developers-c" \
  --course "Architecture Basics"
```

### Scenario 3: Zero-Manual Mode (Current Focused Chrome Tab)
```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py
```
