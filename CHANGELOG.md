# Changelog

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

### Verified (Backbase Frontend learning path)
| Metric | Before | After |
|---|---|---|
| Lessons as Markdown | 140 | 353 |
| MP4 videos | 53 | 131 |
| Diagrams | 130 | 441 |
| Attachments | 0 | 24 |
| `Entitlements 101` videos | 0 | 20 |
| Empty `Video` headings | 21 (in FE Essentials alone) | 0 |
| Empty directories | 47 | 0 |
