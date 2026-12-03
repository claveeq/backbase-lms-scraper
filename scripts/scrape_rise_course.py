#!/usr/bin/env python3
"""
Reusable parser for Articulate Rise SCORM packages hosted on Docebo CDN.
Handles single-locale (embedded base64), multi-locale (locales/und.js), window.courseData,
and the new Rise runtime-data.js (__jsonp) payload.
Converts lessons into well-structured Markdown, downloads diagrams/videos/attachments locally,
renders code snippets, and writes a .module.json sidecar used by the shared store.
"""

import argparse
import base64
import html
import json
import os
import re
import urllib.request
import urllib.parse

try:
    from shared_store import dir_hash as _dir_hash, write_meta as _write_meta, META_NAME
    _HAVE_STORE = True
except Exception:  # pragma: no cover - script still works without the store
    _HAVE_STORE = False
    META_NAME = '.module.json'


def clean_html(raw_html):
    if not raw_html:
        return ''
    txt = raw_html
    txt = re.sub(r'<h1[^>]*>(.*?)</h1>', r'\n\n# \1\n\n', txt, flags=re.DOTALL)
    txt = re.sub(r'<h2[^>]*>(.*?)</h2>', r'\n\n## \1\n\n', txt, flags=re.DOTALL)
    txt = re.sub(r'<h3[^>]*>(.*?)</h3>', r'\n\n### \1\n\n', txt, flags=re.DOTALL)
    txt = re.sub(r'<h4[^>]*>(.*?)</h4>', r'\n\n#### \1\n\n', txt, flags=re.DOTALL)
    txt = re.sub(r'<strong>(.*?)</strong>', r'**\1**', txt, flags=re.DOTALL)
    txt = re.sub(r'<b>(.*?)</b>', r'**\1**', txt, flags=re.DOTALL)
    txt = re.sub(r'<em>(.*?)</em>', r'*\1*', txt, flags=re.DOTALL)
    txt = re.sub(r'<i>(.*?)</i>', r'*\1*', txt, flags=re.DOTALL)
    txt = re.sub(r'<code>(.*?)</code>', r'`\1`', txt, flags=re.DOTALL)
    txt = re.sub(r'<li><p>(.*?)</p></li>', r'\n- \1', txt, flags=re.DOTALL)
    txt = re.sub(r'<li>(.*?)</li>', r'\n- \1', txt, flags=re.DOTALL)
    txt = re.sub(r'<br\s*/?>', '\n', txt)
    txt = re.sub(r'</?(?:p|div|ul|ol|span|figure|figcaption)[^>]*>', '\n', txt)
    txt = html.unescape(txt)
    txt = re.sub(r'\n{3,}', '\n\n', txt)
    return txt.strip()


def download_asset(url, dest_path):
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    if os.path.exists(dest_path) and os.path.getsize(dest_path) > 0:
        return True
    try:
        req = urllib.request.Request(
            url,
            headers={'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)'}
        )
        with urllib.request.urlopen(req) as resp, open(dest_path, 'wb') as f:
            f.write(resp.read())
        return True
    except Exception as e:
        print(f"    [WARN] Failed to download asset {url}: {e}")
        return False


def resolve_and_download_wistia(wistia_id, dest_path):
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    if os.path.exists(dest_path) and os.path.getsize(dest_path) > 0:
        print(f"    [INFO] Video already exists: {os.path.basename(dest_path)}")
        return True
    try:
        api_url = f"https://fast.wistia.net/embed/medias/{wistia_id}.json"
        req = urllib.request.Request(api_url, headers={
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)',
            'Referer': 'https://fast.wistia.net/'
        })
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode('utf-8'))

        assets = data.get('media', {}).get('assets', [])
        video_url = None
        for pref in ['hd_mp4_video', 'md_mp4_video', 'mp4_video', 'original', 'iphone_video']:
            match = [a for a in assets if a.get('type') == pref]
            if match:
                video_url = match[0].get('url')
                break

        if not video_url and assets:
            video_url = assets[0].get('url')

        if video_url:
            print(f"    [DOWNLOAD] Downloading video ({wistia_id}) to {os.path.basename(dest_path)}...")
            v_req = urllib.request.Request(video_url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(v_req) as v_resp, open(dest_path, 'wb') as vf:
                vf.write(v_resp.read())
            size_mb = os.path.getsize(dest_path) / (1024 * 1024)
            print(f"    [SUCCESS] Video downloaded ({size_mb:.2f} MB)")
            return True
        else:
            print(f"    [WARN] No video asset stream found for Wistia ID: {wistia_id}")
            return False
    except Exception as e:
        print(f"    [WARN] Failed to download Wistia video {wistia_id}: {e}")
        return False


def parse_lesson(lesson, course_title, base_assets_url, img_out_dir, img_rel_dir, vid_out_dir, vid_rel_dir,
                 download_videos=True, att_out_dir=None, att_rel_dir='./attachments'):
    lines = []
    lesson_title = lesson.get('title', 'Untitled Lesson').strip()
    lines.append(f"# {course_title}")
    lines.append(f"## {lesson_title}\n")

    img_counter = 0
    vid_counter = 0

    for it in lesson.get('items', []):
        itype = it.get('type')
        sub_items = it.get('items', [])

        if itype == 'text':
            for sub in sub_items:
                heading = clean_html(sub.get('heading', ''))
                p = clean_html(sub.get('paragraph', ''))
                if heading:
                    lines.append(f"### {heading}\n")
                if p:
                    lines.append(f"{p}\n")

        elif itype == 'list':
            for sub in sub_items:
                p = clean_html(sub.get('paragraph', ''))
                if p:
                    lines.append(f"- {p}")
            lines.append("")

        elif itype == 'image':
            for sub in sub_items:
                img = sub.get('media', {}).get('image', {})
                crushed = img.get('crushedKey', '')
                orig_url = img.get('originalUrl', '')
                alt = img.get('alt', '') or orig_url or 'Illustration'
                caption = clean_html(sub.get('caption', ''))

                if crushed:
                    img_counter += 1
                    ext = os.path.splitext(crushed)[1] or '.png'
                    safe_slug = re.sub(r'[^a-zA-Z0-9_\-]', '_', lesson_title[:20].lower())
                    local_filename = f"{safe_slug}_{img_counter}{ext}"
                    local_filepath = os.path.join(img_out_dir, local_filename)
                    rel_filepath = os.path.join(img_rel_dir, local_filename)

                    cdn_img_url = base_assets_url + crushed
                    download_asset(cdn_img_url, local_filepath)

                    lines.append(f"\n![{alt}]({rel_filepath})")
                    if caption:
                        lines.append(f"*{caption}*")
                    lines.append(f"*(CDN Asset: [{orig_url or 'Direct link'}]({cdn_img_url}))*\n")

        elif itype == 'multimedia':
            for sub in sub_items:
                media = sub.get('media', {})

                # Form 0: inline code snippet (variant="code")
                if sub.get('code'):
                    lang = sub.get('language') or ''
                    lines.append("")
                    lines.append("```" + lang)
                    lines.append(sub['code'].rstrip())
                    lines.append("```")
                    if sub.get('caption'):
                        lines.append(f"*{clean_html(sub['caption'])}*")
                    lines.append("")
                    continue

                # Form A1: downloadable attachment (variant="attachment")
                att = media.get('attachment') or {}
                if att.get('key'):
                    att_name = att.get('key') or att.get('originalUrl') or 'attachment'
                    lines.append("")
                    lines.append(f"\U0001F4CE **Attachment:** `{att_name}`")
                    if att.get('size'):
                        lines.append(f"*Size: {att['size'] / (1024 * 1024):.2f} MB*")
                    if att_out_dir:
                        os.makedirs(att_out_dir, exist_ok=True)
                        safe_att = re.sub(r'[^a-zA-Z0-9._\-]', '_', att_name)
                        local_att = os.path.join(att_out_dir, safe_att)
                        media_url = base_assets_url + att['key']
                        if download_asset(media_url, local_att):
                            lines.append(f"- **Local File:** [{att_name}]({os.path.join(att_rel_dir, safe_att)})")
                        lines.append(f"- **Online Source:** [Direct Download]({media_url})")
                    lines.append("")
                    continue

                # Form A2: Rise-hosted native video (media.video)
                native = media.get('video') or media.get('audio') or {}
                if native.get('key'):
                    v_title = (native.get('title') or sub.get('title')
                               or sub.get('caption') or 'Video Presentation')
                    v_title = clean_html(v_title) or 'Video Presentation'
                    duration = native.get('duration') or 0

                    lines.append(f"\n---")
                    lines.append(f"### \U0001F3A5 Video: {v_title}")
                    if duration:
                        lines.append(f"*{int(duration) // 60}m {int(duration) % 60}s*")

                    if download_videos:
                        vid_counter += 1
                        ext = os.path.splitext(str(native.get('key', '')))[1] or '.mp4'
                        safe_vtitle = re.sub(r'[^a-zA-Z0-9_\-]', '_', v_title.lower()).strip('_')[:60] or 'video'
                        safe_lesstitle = re.sub(r'[^a-zA-Z0-9_\-]', '_', lesson_title[:20].lower()).strip('_')
                        vid_filename = f"{safe_lesstitle}_{vid_counter}_{safe_vtitle}{ext}"
                        local_vid_path = os.path.join(vid_out_dir, vid_filename)
                        rel_vid_path = os.path.join(vid_rel_dir, vid_filename)

                        media_url = base_assets_url + native['key']
                        if download_asset(media_url, local_vid_path):
                            size_mb = os.path.getsize(local_vid_path) / (1024 * 1024)
                            print(f"    [SUCCESS] Video downloaded ({size_mb:.2f} MB)")
                            lines.append(f"- **Local Video File:** [\u25B6\uFE0F Play Local MP4]({rel_vid_path})")
                        lines.append(f"- **Online Source:** [Direct MP4]({media_url})")

                    lines.append(f"---\n")
                    continue

                # Form B: third-party embed (Wistia / Vimeo / Embedly)
                embed = media.get('embed', {})
                if not embed:
                    continue

                v_title = embed.get('title', 'Video Presentation')
                v_desc = embed.get('description', '')
                v_url = embed.get('originalUrl', '') or embed.get('src', '')

                m_id = re.search(r'wistia\.(?:net|com)/(?:embed/iframe|medias)/([a-zA-Z0-9]+)', (embed.get('src', '') + ' ' + embed.get('originalUrl', '')))
                wistia_id = m_id.group(1) if m_id else None

                lines.append(f"\n---")
                lines.append(f"### \U0001F3A5 Video: {v_title}")
                if v_desc:
                    lines.append(f"*{v_desc}*")

                if wistia_id and download_videos:
                    vid_counter += 1
                    safe_vtitle = re.sub(r'[^a-zA-Z0-9_\-]', '_', v_title.lower()).strip('_')
                    safe_lesstitle = re.sub(r'[^a-zA-Z0-9_\-]', '_', lesson_title[:20].lower()).strip('_')
                    vid_filename = f"{safe_lesstitle}_{vid_counter}_{safe_vtitle}.mp4"
                    local_vid_path = os.path.join(vid_out_dir, vid_filename)
                    rel_vid_path = os.path.join(vid_rel_dir, vid_filename)

                    if resolve_and_download_wistia(wistia_id, local_vid_path):
                        lines.append(f"- **Local Video File:** [\u25B6\uFE0F Play Local MP4]({rel_vid_path})")
                    lines.append(f"- **Online Source:** [Watch on Wistia](https://fast.wistia.net/embed/iframe/{wistia_id})")
                elif v_url:
                    lines.append(f"- **Video Source:** [{v_title}]({v_url})")

                lines.append(f"---\n")

        elif itype == 'interactive':
            for sub in sub_items:
                sub_title = clean_html(sub.get('title', ''))
                sub_desc = clean_html(sub.get('description', ''))
                sub_para = clean_html(sub.get('paragraph', ''))
                sub_label = clean_html(sub.get('label', ''))

                title_str = sub_title or sub_label or "Interactive Note"
                content_str = sub_desc or sub_para

                if 'transcript' in title_str.lower():
                    lines.append(f"\n<details>")
                    lines.append(f"<summary><strong>\U0001F4DC {title_str}</strong> (Click to expand)</summary>\n")
                    lines.append(content_str)
                    lines.append(f"\n</details>\n")
                else:
                    lines.append(f"\n#### \U0001F4A1 {title_str}")
                    if content_str:
                        lines.append(f"{content_str}\n")

        elif itype in ['MULTIPLE_CHOICE', 'MULTIPLE_RESPONSE']:
            q_title = clean_html(it.get('title', 'Question'))
            lines.append(f"\n### \u2753 {q_title}\n")

            correct_set = set()
            if itype == 'MULTIPLE_RESPONSE':
                raw_corrects = it.get('corrects', [])
                if isinstance(raw_corrects, list):
                    correct_set.update(raw_corrects)
            else:
                raw_correct = it.get('correct')
                if raw_correct:
                    correct_set.add(raw_correct)

            for ans in it.get('answers', []):
                ans_title = clean_html(ans.get('title', ''))
                is_correct = ans.get('id') in correct_set
                marker = "[x]" if is_correct else "[ ]"
                status = " **(Correct Answer)**" if is_correct else ""
                lines.append(f"- {marker} {ans_title}{status}")

            feedback = clean_html(it.get('feedback', ''))
            if feedback:
                lines.append(f"\n> **Explanation:** {feedback}\n")

    return "\n".join(lines)


def fetch_rise_course_data(index_url):
    """Resolve the base64-encoded course payload from any known Rise packaging variant."""
    req = urllib.request.Request(index_url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req) as resp:
        raw_html = resp.read().decode('utf-8', errors='ignore')

    # Variant 1 (legacy)
    m = re.search(r'deserialize\([\"\']([^\"\']+)[\"\']\)', raw_html)
    if m:
        return json.loads(base64.b64decode(m.group(1)).decode('utf-8', errors='ignore'))

    # Variant 2 (classic)
    m_win = re.search(r'window\.courseData\s*=\s*[\"\']([^\"\']+)[\"\']', raw_html)
    if m_win:
        return json.loads(base64.b64decode(m_win.group(1)).decode('utf-8', errors='ignore'))

    base_scorm = index_url.rsplit('/', 1)[0]

    # Variant 3 (multi-locale)
    for loc in ['locales/und.js', 'locales/en.js']:
        try:
            req_loc = urllib.request.Request(f"{base_scorm}/{loc}", headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req_loc) as resp_loc:
                loc_js = resp_loc.read().decode('utf-8', errors='ignore')
            m_loc = re.search(
                r'__resolveJsonp\([\"\x27]course:[a-zA-Z0-9_\-]+[\"\x27],\s*[\"\x27]([^\x22\x27]+)[\"\x27]\)',
                loc_js
            )
            if m_loc:
                return json.loads(base64.b64decode(m_loc.group(1)).decode('utf-8', errors='ignore'))
        except Exception:
            continue

    # Variant 4 (new Rise runtime)
    try:
        req_rd = urllib.request.Request(f"{base_scorm}/runtime-data.js", headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req_rd) as resp_rd:
            rd_text = resp_rd.read().decode('utf-8', errors='ignore')
        m_rd = re.search(
            r'__jsonp\([\"\x27]runtime-data\.js[\"\x27],\s*[\"\x27]([^\x22\x27]+)[\"\x27]\)',
            rd_text
        )
        if m_rd:
            return json.loads(base64.b64decode(m_rd.group(1)).decode('utf-8', errors='ignore'))
    except Exception:
        pass

    raise ValueError(
        f"Could not locate serialized courseData in {index_url} or its locale/runtime bundles."
    )


def run_scraper(index_url, out_dir, lesson_limit=None, download_videos=True, meta=None):
    base_assets_url = index_url.rsplit('/', 1)[0] + '/assets/'

    # IMPORTANT: resolve the payload BEFORE creating directories (no empty folders)
    print(f"Fetching course data from: {index_url}")
    data = fetch_rise_course_data(index_url)
    course = data['course']
    course_title = course.get('title', 'Course').strip()

    lessons = course.get('lessons', [])
    total_lessons = len(lessons)
    if total_lessons == 0:
        raise ValueError(f"Course '{course_title}' has 0 lessons - refusing to create empty folders.")

    img_out_dir = os.path.join(out_dir, 'images')
    vid_out_dir = os.path.join(out_dir, 'videos')
    att_out_dir = os.path.join(out_dir, 'attachments')
    os.makedirs(img_out_dir, exist_ok=True)
    if download_videos:
        os.makedirs(vid_out_dir, exist_ok=True)

    print(f"Found course: '{course_title}' with {total_lessons} lessons.")

    target_lessons = lessons[:lesson_limit] if lesson_limit else lessons
    index_lines = [f"# {course_title}\n", "## Table of Contents\n"]

    for idx, l in enumerate(target_lessons):
        lesson_title = l.get('title', f'Lesson {idx+1}').strip()
        clean_name = re.sub(r'^[0-9]+[\.\s\-]+', '', lesson_title)
        safe_name = re.sub(r'[^a-zA-Z0-9_\-]', '_', clean_name.lower()).strip('_')
        filename = f"{idx+1:02d}_{safe_name}.md"
        filepath = os.path.join(out_dir, filename)

        print(f"\nProcessing [{idx+1}/{len(target_lessons)}] {lesson_title}")
        md_content = parse_lesson(
            lesson=l,
            course_title=course_title,
            base_assets_url=base_assets_url,
            img_out_dir=img_out_dir,
            img_rel_dir="./images",
            vid_out_dir=vid_out_dir,
            vid_rel_dir="./videos",
            download_videos=download_videos,
            att_out_dir=att_out_dir,
            att_rel_dir="./attachments"
        )

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(md_content)

        index_lines.append(f"{idx+1}. [{lesson_title}]({filename})")

    with open(os.path.join(out_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write("\n".join(index_lines) + "\n")

    # Persist module metadata for the shared store
    try:
        import datetime
        meta = dict(meta or {})
        meta.setdefault('title', course_title)
        meta['lesson_count'] = len(target_lessons)
        meta['video_count'] = len([
            f for f in os.listdir(vid_out_dir) if f.endswith('.mp4')
        ]) if os.path.isdir(vid_out_dir) else 0
        meta['attachment_count'] = len(os.listdir(att_out_dir)) if os.path.isdir(att_out_dir) else 0
        meta['source_url'] = index_url
        meta['scraped_at'] = datetime.datetime.utcnow().replace(microsecond=0).isoformat() + 'Z'
        if _HAVE_STORE:
            meta['content_hash'] = _dir_hash(out_dir)
            _write_meta(out_dir, meta)
        else:
            with open(os.path.join(out_dir, META_NAME), 'w', encoding='utf-8') as _f:
                json.dump(meta, _f, indent=2, sort_keys=True)
    except Exception as _e:
        print(f"    [WARN] could not write {META_NAME}: {_e}")

    print(f"\nDone! Scraped {len(target_lessons)} lessons into '{out_dir}'.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Scrape Articulate Rise course from Docebo SCORM.")
    parser.add_argument('--url', required=True, help="URL to scormcontent/index.html")
    parser.add_argument('--out-dir', required=True, help="Directory to save markdown, images, videos and attachments")
    parser.add_argument('--limit', type=int, default=None, help="Limit number of lessons to scrape")
    parser.add_argument('--no-videos', action='store_true', help="Skip downloading video files")
    parser.add_argument('--meta', action='append', default=[], metavar='KEY=VALUE',
                        help="Extra metadata written to .module.json (repeatable)")
    args = parser.parse_args()

    meta = {}
    for item in args.meta:
        if '=' in item:
            k, v = item.split('=', 1)
            meta[k.strip()] = v.strip()

    run_scraper(args.url, args.out_dir, args.limit,
                download_videos=not args.no_videos, meta=meta)
