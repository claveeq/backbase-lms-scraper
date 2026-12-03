---
name: backbase-lms-scraper
description: Scrape and archive Backbase Academy / Docebo LMS courses, learning plans, and Articulate Rise SCORM packages. Zero-manual browser bridge extracts active session credentials from Google Chrome. Converts lessons, exercises, quizzes, and transcripts to structured Markdown, downloads diagrams/illustrations locally, and fetches HD MP4 videos from Wistia/Docebo CDNs with zero bot-detection risk. Supports scraping entire learning plans or targeting specific individual courses via --course filter.
---

# Backbase LMS & SCORM Scraper (`backbase-lms-scraper`)

This skill provides an automated, anti-detection extraction pipeline for courses and learning plans on `learn.backbase.com` (Docebo LMS) and embedded Articulate Rise SCORM modules.

---

## Prerequisites (One-Time Setup for Zero-Manual Mode)

To allow the scraper to read your active session and course data directly from Google Chrome without needing you to copy cURLs, tokens, or cookies from DevTools:

1. In **Google Chrome** menu bar:
   - Click **View** → **Developer** → Check **Allow JavaScript from Apple Events**.
2. Keep `learn.backbase.com` open in any Chrome tab.

---

## Standard Usage

### 1. Scrape an Entire Learning Plan by URL
```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py \
  "https://learn.backbase.com/learn/learning-plans/173/backbase-training-for-devops-c"
```

### 2. Scrape a Specific Course Inside a Learning Plan (`--course`)
```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py \
  "https://learn.backbase.com/learn/learning-plans/173/backbase-training-for-devops-c" \
  --course "Entitlements 101"
```

### 3. Zero-Manual Mode (Current Chrome Tab)
```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py
```
