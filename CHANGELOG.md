# Changelog

## [1.2.1] - Canonical folder slugs + duplicate cleanup

### Fixed
- **Duplicate sibling folders** (e.g. `01_product_basics_-_banking_products` next to
  `01_product_basics___banking_products`). Cause: each script had its own `sanitize()`
  and they disagreed (one kept `-`, the other replaced every non-alphanumeric char).
  All scripts now share one canonical rule: `re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_')`.
- `generate_root_readme.py` now resolves folder names from disk instead of re-deriving
  slugs, so the index cannot drift from the layout.

### Added
- `scripts/normalize_layout.py` - merges duplicate folders into the canonical name
  (keeping the larger/newer copy of each file), flattens stray package dirs for
  single-package courses, and reports what it changed.
- `discover_and_scrape.py` runs the normaliser + index rebuild automatically after
  each extraction, so duplicates cannot accumulate.

### Verified
- 21 duplicate folders merged -> 0 remaining.
- Archive re-baselined: 278 markdown lessons, 104 MP4s, 337 diagrams, 25 attachments.
- `video-links == mp4 count` holds for all 19 courses.

## [1.2.0] - Multimedia forms + folder safety

### Fixed
- **Missing videos in `Entitlements 101` and other native-media courses.**
  Rise `multimedia` blocks can carry media in four forms; the parser only handled
  third-party `media.embed` (Wistia). Added full dispatch:
  1. `items[].code` (variant `code`) -> fenced Markdown code block
  2. `media.attachment.key` -> downloaded into `attachments/`
  3. `media.video.key` / `media.audio.key` -> downloaded from `assets/<key>` into `videos/`
  4. `media.embed` -> Wistia resolver
  Blocks with no media are now skipped instead of emitting an empty
  `### Video: Video Presentation` heading.
- **Empty course folders after failed payload decoding.** `run_scraper()` now decodes
  the course payload *before* creating `images/` / `videos/`; `discover_and_scrape.py`
  deletes any folder left with zero `.md` files and prints a `Success/Failed` summary.
- **Unsupported Rise payload variant.** Added support for
  `runtime-data.js` -> `__jsonp("runtime-data.js", "<base64>")` in addition to inline
  `deserialize(...)`, `window.courseData`, and `locales/und.js`.

### Added
- `attachments/` output directory for `.zip` / `.pdf` course resources.
- `--limit N` pilot flag documented for `scrape_rise_course.py`.
