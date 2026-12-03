# Changelog

## [1.3.0] - Shared module pool

### Added
- **`shared/` module pool.** Modules occurring in more than one learning path are stored
  once in `<archive-root>/shared/` and linked from every plan; no plan links to another plan.
  Reclaimed **347 MB** (6 duplicated modules) across the two existing archives.
- **`scripts/shared_store.py`** - identity via the content-addressed Docebo package id +
  sha256 fingerprint, `--dry-run`, `--verify`, `relocate_all()`, `materialize()`, and a
  registry at `shared/.registry.json`.
- **3-tier link layer** - directory symlink -> Windows directory junction (`mklink /J`, no
  admin required) -> copy, so Windows works without Developer Mode.
- **`.module.json` sidecar** written per module (title, package_key, content_hash,
  lesson/video/attachment counts, scraped_at, source_url).
- **Skip-the-download fast path** - if the package is already in `shared/` with the same
  `package_key`, the scraper links it and performs no network fetch at all.
- Orchestrator flags `--link-mode {auto,symlink,junction,copy}` and `--no-shared`.
- `generate_root_readme.py` badges shared modules with `*↗ shared*` and explains the legend.

### Changed
- `normalize_layout.py` no longer follows, merges or deletes symlinks.

### Verified
- 6 module groups relocated; 0 broken links; 0 physically duplicated modules;
  `video-links == mp4` still holds for every course when following links.
- `extracted-courses/` 1426 MB -> ~1081 MB; devops plan 347 MB -> 4 KB (all linked).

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
