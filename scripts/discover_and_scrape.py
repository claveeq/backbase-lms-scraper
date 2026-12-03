#!/usr/bin/env python3
"""
Full orchestrator for discovering and scraping Backbase Docebo LMS Learning Plans & Courses.
Applies human-like pacing and anti-ban safeguards.

Self-healing: relocates cross-plan duplicate modules into shared/, removes folders that
ended up with zero scraped lessons, normalises the layout and rebuilds the README index.
"""

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import urllib.request

SCRAPER_SCRIPT = os.path.join(os.path.dirname(__file__), 'scrape_rise_course.py')

try:
    from shared_store import (SHARED_DIRNAME, module_slug, package_key,
                              read_meta, link_dir, relocate_all, is_link)
    _HAVE_SHARED = True
except Exception:  # pragma: no cover
    _HAVE_SHARED = False


def sanitize(name):
    """Canonical folder slug: lowercase, any run of non-alphanumeric -> '_'."""
    return re.sub(r'[^a-z0-9]+', '_', str(name).lower()).strip('_') or 'untitled'


def run_orchestration(token, session_id, lp_id, out_dir, skip_videos=False,
                      link_mode='auto', use_shared=True):
    os.makedirs(out_dir, exist_ok=True)
    headers = {
        'accept': 'application/json, text/plain, */*',
        'authorization': f'Bearer {token}',
        'cookie': f'docebo_session={session_id}; hydra_access_token={token}',
        'user-agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36'
    }

    lp_url = f"https://learn.backbase.com/learn/v1/learning-plans/{lp_id}?get_courses_instructors=1"
    print(f"Fetching Learning Plan {lp_id} details...")
    req = urllib.request.Request(lp_url, headers=headers)
    with urllib.request.urlopen(req) as resp:
        lp_data = json.loads(resp.read().decode('utf-8')).get('data', {})

    lp_name = lp_data.get('name', f'learning_plan_{lp_id}')
    courses = lp_data.get('courses', [])
    print(f"Discovered Learning Plan: '{lp_name}' with {len(courses)} courses.")

    manifest = []

    for idx, c in enumerate(courses):
        course_id = c.get('idCourse')
        course_name = c.get('name')
        course_code = c.get('code', '')
        print(f"\n[{idx+1}/{len(courses)}] Resolving Course {course_id} ({course_code} - {course_name})...")

        los_url = f"https://learn.backbase.com/learn/v1/courses/{course_id}/los"
        try:
            req_los = urllib.request.Request(los_url, headers=headers)
            with urllib.request.urlopen(req_los) as resp_los:
                los_data = json.loads(resp_los.read().decode('utf-8'))

            items = los_data.get('data', {}).get('items', [])
            scorm_items = [it for it in items if it.get('object_type') == 'scormorg']

            course_entry = {
                "course_id": course_id,
                "code": course_code,
                "name": course_name,
                "packages": []
            }

            for s in scorm_items:
                id_org = s.get('id_org')
                id_resource = s.get('id_resource')
                lo_title = s.get('title')

                time.sleep(round(random.uniform(1.5, 3.0), 2))

                play_url = f"https://learn.backbase.com/learn/v1/lo/{id_org}:{id_resource}/play?device=desktop&learning_plan_id={lp_id}"
                req_play = urllib.request.Request(play_url, headers=headers)
                with urllib.request.urlopen(req_play) as resp_play:
                    play_resp = json.loads(resp_play.read().decode('utf-8'))

                launch_url_raw = play_resp.get('data', {}).get('launch_params', {}).get('url', '')
                m_auth = re.search(r'auth_code=([a-zA-Z0-9]+)', launch_url_raw)
                auth_code = m_auth.group(1) if m_auth else None
                m_user = re.search(r'id_user=([0-9]+)', launch_url_raw)
                id_user = m_user.group(1) if m_user else '33396'
                m_item = re.search(r'id_item=([0-9]+)', launch_url_raw)
                id_item = m_item.group(1) if m_item else id_resource

                load_sco_url = (
                    f"https://learn.backbase.com/lms/index.php?r=scormorg/scormapi/LoadRemoteSco"
                    f"&id_reference={id_org}"
                    f"&id_user={id_user}"
                    f"&id_resource={id_resource}"
                    f"&id_item={id_item}"
                    f"&auth_code={auth_code}"
                    f"&as_json=1"
                    f"&context=lms"
                )

                req_sco = urllib.request.Request(load_sco_url, headers=headers)
                with urllib.request.urlopen(req_sco) as resp_sco:
                    sco_resp = json.loads(resp_sco.read().decode('utf-8'))

                cdn_launch = sco_resp.get('launch_url', '')
                scormcontent_url = cdn_launch.rsplit('/', 2)[0] + '/scormcontent/index.html'

                course_entry["packages"].append({
                    "title": lo_title,
                    "scormcontent_url": scormcontent_url,
                    "id_org": id_org,
                    "id_resource": id_resource,
                    "package_key": package_key(scormcontent_url) if _HAVE_SHARED else None,
                })
                print(f"    -> Discovered package: {lo_title}")

            manifest.append(course_entry)

        except Exception as e:
            print(f"  [ERROR] Failed resolving course {course_id}: {e}")

        time.sleep(round(random.uniform(2.0, 4.0), 2))

    print(f"\n==================================================")
    print(f"Starting Content Extraction ({len(manifest)} courses)")
    print(f"==================================================")

    ok_count = 0
    fail_count = 0

    for c_idx, course in enumerate(manifest):
        c_name = course.get('name', 'untitled')
        packages = course.get('packages', [])
        clean_course_folder = f"{c_idx+1:02d}_{sanitize(c_name)}"
        course_dir = os.path.join(out_dir, clean_course_folder)

        print(f"\n[{c_idx+1}/{len(manifest)}] Scraping: {c_name}")
        for p_idx, pkg in enumerate(packages):
            p_title = pkg.get('title', 'module')
            scorm_url = pkg.get('scormcontent_url')
            target_out = os.path.join(course_dir, f"{p_idx+1:02d}_{sanitize(p_title)}") if len(packages) > 1 else course_dir

            # If this exact package already lives in shared/, link it and skip the fetch
            if _HAVE_SHARED:
                shared_candidate = os.path.join(out_dir, SHARED_DIRNAME, module_slug(p_title))
                want_key = pkg.get('package_key')
                if os.path.isdir(shared_candidate) and not is_link(shared_candidate):
                    have_key = (read_meta(shared_candidate) or {}).get('package_key')
                    if want_key and have_key == want_key:
                        os.makedirs(os.path.dirname(target_out), exist_ok=True)
                        link_dir(shared_candidate, target_out, mode=link_mode)
                        print(f"    [SHARED] Reused '{p_title}' -> {SHARED_DIRNAME}/"
                              f"{module_slug(p_title)} (no download)")
                        ok_count += 1
                        continue

            cmd = [sys.executable, SCRAPER_SCRIPT, '--url', scorm_url, '--out-dir', target_out]
            if skip_videos:
                cmd.append('--no-videos')
            if _HAVE_SHARED:
                for k, v in (
                    ('package_key', pkg.get('package_key')),
                    ('id_org', pkg.get('id_org')),
                    ('id_resource', pkg.get('id_resource')),
                    ('course_id', course.get('course_id')),
                    ('course_name', c_name),
                ):
                    if v is not None:
                        cmd += ['--meta', f"{k}={v}"]

            try:
                res = subprocess.run(cmd, check=True, capture_output=True, text=True)
                print(f"    OK Scraped '{p_title}' -> {os.path.basename(target_out)}")
                ok_count += 1
            except subprocess.CalledProcessError as e:
                fail_count += 1
                err = (e.stderr or '').strip().splitlines()
                print(f"    FAIL '{p_title}': {err[-1] if err else 'unknown error'}")
                if os.path.isdir(target_out) and not any(
                    f.endswith('.md') for f in os.listdir(target_out)
                ):
                    shutil.rmtree(target_out, ignore_errors=True)
                    print(f"    [CLEANUP] Removed empty folder: {target_out}")

    for c_idx, course in enumerate(manifest):
        clean_course_folder = f"{c_idx+1:02d}_{sanitize(course.get('name', 'untitled'))}"
        course_dir = os.path.join(out_dir, clean_course_folder)
        if os.path.isdir(course_dir) and not is_link(course_dir) and not any(
            f.endswith('.md') for _, _, fs in os.walk(course_dir) for f in fs
        ):
            shutil.rmtree(course_dir, ignore_errors=True)
            print(f"[CLEANUP] Removed empty course folder: {course_dir}")

    print(f"\nExtraction complete! Success: {ok_count}, Failed: {fail_count}")

    # 1) Relocate modules shared across learning paths
    if _HAVE_SHARED and use_shared:
        try:
            moved = relocate_all(out_dir, dry_run=False, link_mode=link_mode, verbose=False)
            if moved:
                print(f"[SHARED] Relocated {len(moved)} module group(s) into "
                      f"{SHARED_DIRNAME}/ (see {SHARED_DIRNAME}/.registry.json)")
        except Exception as e:
            print(f"[SHARED] skipped: {e}")

    # 2) Auto-heal folder layout, then rebuild the index
    try:
        import json as _json
        import tempfile
        from normalize_layout import normalize
        from generate_root_readme import build as build_readme

        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as tf:
            _json.dump(manifest, tf)
            tmp_manifest = tf.name
        merged = normalize(out_dir, tmp_manifest, verbose=False)
        if merged:
            print(f"[NORMALIZE] Merged {len(merged)} duplicate folder(s).")
        build_readme(out_dir, tmp_manifest)
        os.unlink(tmp_manifest)
    except Exception as e:
        print(f"[NORMALIZE] skipped: {e}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Orchestrator to discover and scrape a Backbase Learning Plan.")
    parser.add_argument('--token', required=True, help="Bearer token from Authorization header")
    parser.add_argument('--session', required=True, help="docebo_session cookie value")
    parser.add_argument('--lp-id', type=int, required=True, help="Learning Plan ID (e.g. 134)")
    parser.add_argument('--out-dir', required=True, help="Target output directory")
    parser.add_argument('--no-videos', action='store_true', help="Skip downloading HD MP4 videos")
    parser.add_argument('--link-mode', default='auto', choices=['auto', 'symlink', 'junction', 'copy'],
                        help="How to link modules that live in shared/ (default: auto)")
    parser.add_argument('--no-shared', action='store_true',
                        help="Disable the shared/ module pool (each plan keeps its own copy)")
    args = parser.parse_args()

    run_orchestration(args.token, args.session, args.lp_id, args.out_dir, args.no_videos,
                      link_mode=args.link_mode, use_shared=not args.no_shared)
