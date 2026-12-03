#!/usr/bin/env python3
"""
Simple CLI: Auto-scrape Backbase course or learning plan.
Features zero-manual mode via Chrome browser bridge and support for targeting specific courses inside a plan.
"""

import argparse
import json
import os
import re
import sys
import subprocess
import urllib.request
import time
import random

CONFIG_PATH = os.path.expanduser('~/.cline/skills/backbase-lms-scraper/config.json')
SCRAPER_SCRIPT = os.path.join(os.path.dirname(__file__), 'scrape_rise_course.py')
BRIDGE_SCRIPT = os.path.join(os.path.dirname(__file__), 'browser_bridge.py')

def get_session():
    if not os.path.exists(CONFIG_PATH):
        return None, None
    with open(CONFIG_PATH, 'r') as f:
        data = json.load(f)
        return data.get('token'), data.get('session')

def save_session(token, session):
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    with open(CONFIG_PATH, 'w') as f:
        json.dump({'token': token, 'session': session}, f, indent=2)

def sanitize(name):
    name = re.sub(r'[^a-zA-Z0-9_\-]', '_', name.lower())
    return re.sub(r'_+', '_', name).strip('_')

def scrape_single_course(course_id, token, session, out_dir, skip_videos=False):
    headers = {
        'accept': 'application/json, text/plain, */*',
        'authorization': f'Bearer {token}',
        'cookie': f'docebo_session={session}; hydra_access_token={token}',
        'user-agent': 'Mozilla/5.0'
    }
    los_url = f"https://learn.backbase.com/learn/v1/courses/{course_id}/los"
    req = urllib.request.Request(los_url, headers=headers)
    with urllib.request.urlopen(req) as resp:
        los_data = json.loads(resp.read().decode('utf-8'))

    scorm_items = [it for it in los_data.get('data', {}).get('items', []) if it.get('object_type') == 'scormorg']
    print(f"Found {len(scorm_items)} SCORM package(s) for course {course_id}.")

    for idx, s in enumerate(scorm_items):
        id_org = s.get('id_org')
        id_resource = s.get('id_resource')
        title = s.get('title')

        play_url = f"https://learn.backbase.com/learn/v1/lo/{id_org}:{id_resource}/play?device=desktop"
        req_play = urllib.request.Request(play_url, headers=headers)
        with urllib.request.urlopen(req_play) as resp_play:
            play_resp = json.loads(resp_play.read().decode('utf-8'))

        launch_raw = play_resp.get('data', {}).get('launch_params', {}).get('url', '')
        m_auth = re.search(r'auth_code=([a-zA-Z0-9]+)', launch_raw)
        auth_code = m_auth.group(1) if m_auth else token
        m_user = re.search(r'id_user=([0-9]+)', launch_raw)
        id_user = m_user.group(1) if m_user else '33396'
        m_item = re.search(r'id_item=([0-9]+)', launch_raw)
        id_item = m_item.group(1) if m_item else id_resource

        load_sco_url = (
            f"https://learn.backbase.com/lms/index.php?r=scormorg/scormapi/LoadRemoteSco"
            f"&id_reference={id_org}"
            f"&id_user={id_user}"
            f"&id_resource={id_resource}"
            f"&id_item={id_item}"
            f"&auth_code={auth_code}"
            f"&as_json=1&context=lms"
        )
        req_sco = urllib.request.Request(load_sco_url, headers=headers)
        with urllib.request.urlopen(req_sco) as resp_sco:
            sco_resp = json.loads(resp_sco.read().decode('utf-8'))

        cdn_launch = sco_resp.get('launch_url', '')
        scorm_url = cdn_launch.rsplit('/', 2)[0] + '/scormcontent/index.html'

        target = os.path.join(out_dir, f"{idx+1:02d}_{sanitize(title)}") if len(scorm_items) > 1 else out_dir
        print(f"Scraping '{title}' -> {target}")
        scrape_cmd = [sys.executable, SCRAPER_SCRIPT, '--url', scorm_url, '--out-dir', target]
        if skip_videos:
            scrape_cmd.append('--no-videos')
        subprocess.run(scrape_cmd, check=True)

def main():
    parser = argparse.ArgumentParser(description="Auto-scrape Backbase course or learning plan by URL.")
    parser.add_argument('url', nargs='?', default=None, help="URL from learn.backbase.com (or omit to scrape current active Chrome tab)")
    parser.add_argument('--course', help="Optional filter: specific course name or course ID to scrape from the learning plan")
    parser.add_argument('--out-dir', default=None, help="Target output directory")
    parser.add_argument('--token', default=None, help="Bearer token (optional if browser bridge or config is available)")
    parser.add_argument('--session', default=None, help="Docebo session cookie (optional)")
    parser.add_argument('--no-videos', action='store_true', help="Skip video downloads")
    args = parser.parse_args()

    token = args.token
    session = args.session
    target_url = args.url

    # Check active browser tab if URL or tokens are missing
    try:
        sys.path.insert(0, os.path.dirname(__file__))
        from browser_bridge import get_tab_data
        tab_data = get_tab_data(target_url)
        if not target_url:
            target_url = tab_data.get('url')
            print(f"[BROWSER BRIDGE] Using active Chrome tab: {target_url}")
        if not token and tab_data.get('token'):
            token = tab_data.get('token')
            session = tab_data.get('session')
            save_session(token, session)
            print("[BROWSER BRIDGE] Extracted active credentials directly from Chrome!")
    except Exception:
        saved_token, saved_session = get_session()
        token = token or saved_token
        session = session or saved_session

    if not target_url:
        print("[ERROR] No URL provided and no active Chrome tab found.")
        sys.exit(1)

    if not token:
        print("[ERROR] No authentication token found. Please open learn.backbase.com in Chrome or pass --token.")
        sys.exit(1)

    # Determine default output directory based on URL slug
    slug = re.sub(r'[^a-zA-Z0-9_\-]', '_', target_url.rstrip('/').rsplit('/', 1)[-1].lower()).strip('_')
    out_dir = args.out_dir or os.path.expanduser(f"~/.cline/data/workspaces/chat/extracted-courses/{slug}")
    os.makedirs(out_dir, exist_ok=True)

    lp_match = re.search(r'learning-plans/([0-9]+)', target_url)
    course_match = re.search(r'courses/([0-9]+)', target_url)

    if lp_match:
        lp_id = int(lp_match.group(1))
        print(f"[FOUND] Detected Learning Plan ID: {lp_id}")

        if args.course:
            print(f"[FILTER] Targeting specific course: '{args.course}' inside Learning Plan {lp_id}")
            headers = {
                'accept': 'application/json, text/plain, */*',
                'authorization': f'Bearer {token}',
                'cookie': f'docebo_session={session}; hydra_access_token={token}',
                'user-agent': 'Mozilla/5.0'
            }
            lp_url = f"https://learn.backbase.com/learn/v1/learning-plans/{lp_id}?get_courses_instructors=1"
            req = urllib.request.Request(lp_url, headers=headers)
            try:
                with urllib.request.urlopen(req) as resp:
                    lp_data = json.loads(resp.read().decode('utf-8')).get('data', {})
                    courses = lp_data.get('courses', [])
            except Exception:
                courses = []

            matched_course_id = None
            if args.course.isdigit():
                matched_course_id = int(args.course)
            else:
                for c in courses:
                    if args.course.lower() in c.get('name', '').lower() or args.course.lower() in c.get('code', '').lower():
                        matched_course_id = c.get('idCourse')
                        break

            if matched_course_id:
                print(f"[MATCH] Found course ID {matched_course_id}. Scraping only this course...")
                course_out = os.path.join(out_dir, f"course_{matched_course_id}")
                scrape_single_course(matched_course_id, token, session, course_out, args.no_videos)
            else:
                print(f"[ERROR] Could not find course matching '{args.course}' in Learning Plan {lp_id}.")
                sys.exit(1)
        else:
            disc_script = os.path.join(os.path.dirname(__file__), 'discover_and_scrape.py')
            cmd = [
                sys.executable, disc_script,
                '--token', token,
                '--session', session or token,
                '--lp-id', str(lp_id),
                '--out-dir', out_dir
            ]
            if args.no_videos:
                cmd.append('--no-videos')
            subprocess.run(cmd, check=True)

    elif course_match:
        course_id = int(course_match.group(1))
        print(f"[FOUND] Detected Course ID: {course_id}")
        scrape_single_course(course_id, token, session, out_dir, args.no_videos)

if __name__ == '__main__':
    main()
