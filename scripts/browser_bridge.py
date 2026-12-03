#!/usr/bin/env python3
"""
Direct Browser Bridge for Backbase LMS Scraper.
Connects to Google Chrome via AppleScript.
Supports targeting the active focused tab, or matching a specific URL among open tabs.
"""

import json
import os
import re
import subprocess
import sys


def get_tab_data(target_url=None):
    """
    If target_url is provided, searches all open Chrome tabs for that specific URL.
    Otherwise, grabs credentials from the currently active (frontmost) tab.
    """
    js_code = """
    (function() {
        var tokenObj = JSON.parse(localStorage.getItem('access_token') || '{}');
        var token = tokenObj.access_token || '';

        var session = '';
        var m = document.cookie.match(/docebo_session=([^;]+)/);
        if (m) session = m[1];

        var titles = [];
        document.querySelectorAll('[id*="list-item-title"]').forEach(function(el) {
            var t = el.innerText.trim();
            if (t && titles.indexOf(t) === -1) titles.push(t);
        });

        return JSON.stringify({
            url: window.location.href,
            title: document.title,
            token: token,
            session: session,
            courses: titles
        });
    })()
    """
    clean_js = js_code.replace('\\', '\\\\').replace('"', '\\"').replace('\n', ' ')

    if target_url:
        apple_script = f'''
        tell application "Google Chrome"
            repeat with w in windows
                repeat with t in tabs of w
                    if URL of t contains "{target_url}" then
                        tell t
                            return execute javascript "{clean_js}"
                        end tell
                    end if
                end repeat
            end repeat
            -- Fallback: any learn.backbase.com tab to get token
            repeat with w in windows
                repeat with t in tabs of w
                    if URL of t contains "learn.backbase.com" then
                        tell t
                            return execute javascript "{clean_js}"
                        end tell
                    end if
                end repeat
            end repeat
        end tell
        '''
    else:
        apple_script = f'''
        tell application "Google Chrome"
            set activeTab to active tab of front window
            if URL of activeTab contains "learn.backbase.com" then
                tell activeTab
                    return execute javascript "{clean_js}"
                end tell
            else
                -- Find any open learn.backbase.com tab
                repeat with w in windows
                    repeat with t in tabs of w
                        if URL of t contains "learn.backbase.com" then
                            tell t
                                return execute javascript "{clean_js}"
                            end tell
                        end if
                    end repeat
                end repeat
            end if
        end tell
        '''

    res = subprocess.run(['osascript', '-e', apple_script], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Chrome AppleScript Error: {res.stderr.strip()}")

    out = res.stdout.strip()
    if not out:
        raise RuntimeError("Could not find an open Google Chrome tab with 'learn.backbase.com'.")
    return json.loads(out)


if __name__ == '__main__':
    url_arg = sys.argv[1] if len(sys.argv) > 1 else None
    data = get_tab_data(url_arg)
    print("Browser Bridge Connected!")
    print(f"URL: {data['url']}")
    print(f"Title: {data['title']}")
    print(f"Courses: {data['courses']}")
