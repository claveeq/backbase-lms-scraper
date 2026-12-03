# Backbase LMS & SCORM Scraper (`backbase-lms-scraper`)

Official skill and CLI toolkit to extract and archive courses and learning plans from **Backbase Academy / Docebo LMS** (`learn.backbase.com`).

---

## Prerequisites (One-Time Setup for Zero-Manual Mode)

To allow the scraper to read your active session and course data directly from Google Chrome without needing you to copy cURLs, tokens, or cookies from DevTools:

1. In **Google Chrome** menu bar:
   - Click **View** → **Developer** → Check **Allow JavaScript from Apple Events**.
2. Keep `learn.backbase.com` open in any Chrome tab.

---

## Usage Scenarios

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

### 3. Zero-Manual Mode (Active Chrome Tab)
```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py
```

### 4. Direct Course URL
```bash
python3 ~/.cline/skills/backbase-lms-scraper/scripts/auto_scrape.py \
  "https://learn.backbase.com/learn/courses/477/way-of-working-101"
```
