#!/usr/bin/env python3
"""
Normalize an extracted archive to the canonical folder layout and remove duplicates.

Canonical slug (used by every script):
    lowercase -> collapse any run of [^a-z0-9] into a single '_' -> strip '_'

Symlinks created by shared_store.py are never followed, merged or deleted.

Usage:
    python3 normalize_layout.py --archive <dir> --manifest <learning_plan_manifest.json>
"""

import argparse
import json
import os
import re
import shutil


def slugify(name):
    """Canonical folder slug used across all scripts."""
    s = re.sub(r'[^a-z0-9]+', '_', str(name).lower()).strip('_')
    return s or 'untitled'


def merge_tree(src, dst):
    """Recursively move files from src into dst, overwriting older copies."""
    moved = 0
    for root, dirs, files in os.walk(src):
        # never descend into symlinked subdirectories (they are shared-module links)
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(root, d))]
        rel = os.path.relpath(root, src)
        target_dir = dst if rel == '.' else os.path.join(dst, rel)
        os.makedirs(target_dir, exist_ok=True)
        for f in files:
            s = os.path.join(root, f)
            d = os.path.join(target_dir, f)
            if not os.path.exists(d) or os.path.getsize(d) < os.path.getsize(s):
                shutil.move(s, d)
                moved += 1
    return moved


def normalize(archive, manifest_path, verbose=True):
    with open(manifest_path) as f:
        manifest = json.load(f)

    report = []
    for idx, course in enumerate(manifest):
        cname = course.get('name', f'course_{idx+1}')
        pkgs = course.get('packages', [])
        canon_course = f"{idx+1:02d}_{slugify(cname)}"

        prefix = f"{idx+1:02d}_"
        cands = [d for d in os.listdir(archive)
                 if d.startswith(prefix)
                 and os.path.isdir(os.path.join(archive, d))
                 and not os.path.islink(os.path.join(archive, d))]
        if not cands:
            continue

        canon_path = os.path.join(archive, canon_course)
        os.makedirs(canon_path, exist_ok=True)

        for c in cands:
            cpath = os.path.join(archive, c)
            if cpath == canon_path:
                continue
            if not os.listdir(cpath):
                shutil.rmtree(cpath, ignore_errors=True)
                continue
            merge_tree(cpath, canon_path)
            shutil.rmtree(cpath, ignore_errors=True)
            report.append(f"course {idx+1:02d}: merged '{c}' -> '{canon_course}'")

        if len(pkgs) <= 1:
            for sub in list(os.listdir(canon_path)):
                sp = os.path.join(canon_path, sub)
                if os.path.isdir(sp) and re.match(r'^\d\d_', sub):
                    merge_tree(sp, canon_path)
                    shutil.rmtree(sp, ignore_errors=True)
                    report.append(f"course {idx+1:02d}: flattened stray package dir '{sub}'")
            continue

        for p_idx, pkg in enumerate(pkgs):
            title = pkg.get('title', f'package_{p_idx+1}')
            canon_pkg = f"{p_idx+1:02d}_{slugify(title)}"
            canon_pkg_path = os.path.join(canon_path, canon_pkg)
            os.makedirs(canon_pkg_path, exist_ok=True)

            pprefix = f"{p_idx+1:02d}_"
            for sub in list(os.listdir(canon_path)):
                sp = os.path.join(canon_path, sub)
                if not os.path.isdir(sp) or not sub.startswith(pprefix):
                    continue
                if os.path.islink(sp):
                    # shared-module link: intentionally points at ../shared, leave it alone
                    continue
                if sp == canon_pkg_path:
                    continue
                merge_tree(sp, canon_pkg_path)
                shutil.rmtree(sp, ignore_errors=True)
                report.append(f"course {idx+1:02d} pkg {p_idx+1}: merged '{sub}' -> '{canon_pkg}'")

    if verbose:
        for line in report:
            print(line)
        print(f"\n{len(report)} folder(s) normalized.")
    return report


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description="Normalize archive folders and merge duplicates.")
    ap.add_argument('--archive', required=True)
    ap.add_argument('--manifest', required=True)
    args = ap.parse_args()
    normalize(args.archive, args.manifest)
