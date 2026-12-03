#!/usr/bin/env python3
"""
Shared module store for extracted LMS archives.

Problem: the same SCORM package appears in several learning paths (e.g. Architecture
Basics is in both the Frontend and DevOps plans). Storing it once per plan wastes
hundreds of MB and duplicates maintenance.

Solution: modules that occur in more than one learning path live once in
``<archive-root>/shared/<slug>/`` and every learning path holds a *link* to that
neutral pool. No learning path ever points at another learning path, so plans stay
independent peers.

Identity rule:
  * primary key  = the content-addressed Docebo package id embedded in the SCORM URL
                   (``.../scorm/<40-hex>/scormcontent/index.html``)
  * verification = sha256 over (relative path, size) of every file in the module

Link strategies, tried in order:
  1. directory symlink            - macOS, Linux, Windows with Developer Mode/admin
  2. directory junction (Windows) - ``mklink /J``, no admin required, NTFS local only
  3. copy                         - last resort, with a warning

Usage:
    python3 shared_store.py --archive-root <dir> [--dry-run] [--link-mode auto]
    python3 shared_store.py --archive-root <dir> --verify
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

SHARED_DIRNAME = 'shared'
JUNK_FILES = {'.DS_Store', 'Thumbs.db', 'desktop.ini', '.registry.json'}
REGISTRY_NAME = '.registry.json'
META_NAME = '.module.json'


def slugify(name):
    s = re.sub(r'[^a-z0-9]+', '_', str(name).lower()).strip('_')
    return s or 'untitled'


def module_slug(name):
    """Shared-pool slug: canonical slug with any leading NN_ ordinal removed."""
    return re.sub(r'^\d+_', '', slugify(name))


def package_key(scorm_url):
    m = re.search(r'/scorm/([0-9a-fA-F]{16,})/', scorm_url or '')
    return m.group(1).lower() if m else None


def dir_hash(path, exclude=(META_NAME,)):
    """Fast content fingerprint: sha256 over (relpath, size) of every file."""
    h = hashlib.sha256()
    for dirpath, _dirnames, filenames in os.walk(path):
        for fn in sorted(filenames):
            if fn in exclude or fn in JUNK_FILES:
                continue
            p = os.path.join(dirpath, fn)
            if os.path.islink(p) or not os.path.isfile(p):
                continue
            rel = os.path.relpath(p, path)
            h.update(rel.encode('utf-8'))
            h.update(b'\0')
            h.update(str(os.path.getsize(p)).encode('ascii'))
            h.update(b'\n')
    return h.hexdigest()


def is_link(path):
    if os.path.islink(path):
        return True
    try:
        return os.path.isdir(path) and bool(os.readlink(path))
    except (OSError, AttributeError, NotImplementedError):
        return False


def remove_path(path):
    if os.path.islink(path):
        os.unlink(path)
    elif os.path.isdir(path):
        shutil.rmtree(path)
    elif os.path.exists(path):
        os.remove(path)


def _dir_size(path):
    total = 0
    for dp, _dn, fns in os.walk(path):
        for f in fns:
            p = os.path.join(dp, f)
            if os.path.isfile(p) and not os.path.islink(p) and f not in JUNK_FILES:
                total += os.path.getsize(p)
    return total


def _make_symlink(target_abs, link_path):
    os.makedirs(os.path.dirname(link_path), exist_ok=True)
    os.symlink(os.path.relpath(target_abs, os.path.dirname(link_path) or '.'),
               link_path, target_is_directory=True)


def _make_junction(target_abs, link_path):
    os.makedirs(os.path.dirname(link_path), exist_ok=True)
    res = subprocess.run(['cmd', '/c', 'mklink', '/J', link_path, target_abs],
                         capture_output=True, text=True)
    if res.returncode != 0:
        raise OSError(f"junction failed: {res.stderr.strip() or res.stdout.strip()}")


def link_dir(target_abs, link_path, mode='auto'):
    """Create a link at link_path pointing at target_abs; returns the strategy used."""
    target_abs = os.path.abspath(target_abs)
    link_path = os.path.abspath(link_path)

    if os.path.exists(link_path) or os.path.islink(link_path):
        remove_path(link_path)
    os.makedirs(os.path.dirname(link_path), exist_ok=True)

    if mode == 'copy':
        shutil.copytree(target_abs, link_path)
        return 'copy'

    if mode in ('auto', 'symlink'):
        try:
            _make_symlink(target_abs, link_path)
            return 'symlink'
        except (OSError, NotImplementedError) as e:
            if mode == 'symlink':
                raise
            print(f"    [LINK] symlink unavailable ({e}); trying junction")

    if mode in ('auto', 'junction') and sys.platform.startswith('win'):
        try:
            _make_junction(target_abs, link_path)
            return 'junction'
        except OSError as e:
            if mode == 'junction':
                raise
            print(f"    [LINK] junction unavailable ({e}); falling back to copy")

    print("    [LINK] WARNING: link not supported here, copying instead (no space saved).")
    shutil.copytree(target_abs, link_path)
    return 'copy'


def read_meta(module_dir):
    p = os.path.join(module_dir, META_NAME)
    if os.path.isfile(p):
        try:
            return json.load(open(p, encoding='utf-8'))
        except Exception:
            return {}
    return {}


def write_meta(module_dir, meta):
    p = os.path.join(module_dir, META_NAME)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(meta, f, indent=2, sort_keys=True)


def registry_path(archive_root):
    return os.path.join(archive_root, SHARED_DIRNAME, REGISTRY_NAME)


def load_registry(archive_root):
    p = registry_path(archive_root)
    if os.path.isfile(p):
        try:
            return json.load(open(p, encoding='utf-8'))
        except Exception:
            pass
    return {'version': 1, 'modules': {}}


def save_registry(archive_root, reg):
    p = registry_path(archive_root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(reg, f, indent=2, sort_keys=True)


def _course_dirs(plan_dir):
    return sorted(d for d in os.listdir(plan_dir)
                  if re.match(r'^\d\d_', d) and os.path.isdir(os.path.join(plan_dir, d))
                  and not os.path.islink(os.path.join(plan_dir, d)))


def _is_module_dir(path):
    if not os.path.isdir(path) or os.path.islink(path):
        return False
    return any(f.endswith('.md') for f in os.listdir(path))


def scan_modules(archive_root):
    """Find every module directory in every learning path under archive_root."""
    found = []
    for plan in sorted(os.listdir(archive_root)):
        plan_dir = os.path.join(archive_root, plan)
        if plan == SHARED_DIRNAME or not os.path.isdir(plan_dir) or os.path.islink(plan_dir):
            continue
        for course in _course_dirs(plan_dir):
            cpath = os.path.join(plan_dir, course)
            subs = sorted(d for d in os.listdir(cpath)
                          if re.match(r'^\d\d_', d) and os.path.isdir(os.path.join(cpath, d)))
            module_dirs = ([os.path.join(cpath, s) for s in subs]
                           if subs and any(_is_module_dir(os.path.join(cpath, s)) for s in subs)
                           else [cpath])
            for mdir in module_dirs:
                if not _is_module_dir(mdir):
                    continue
                meta = read_meta(mdir)
                found.append({
                    'plan': plan,
                    'course': course,
                    'abs_path': mdir,
                    'rel_path': os.path.relpath(mdir, archive_root),
                    'slug': module_slug(os.path.basename(mdir)),
                    'key': meta.get('package_key'),
                    'hash': None,
                    'meta': meta,
                })
    return found


def relocate_all(archive_root, dry_run=True, link_mode='auto', verbose=True):
    """Move modules that appear in >1 learning path into shared/ and link them."""
    archive_root = os.path.abspath(archive_root)
    shared_root = os.path.join(archive_root, SHARED_DIRNAME)
    modules = scan_modules(archive_root)
    report = []

    for m in modules:
        m['hash'] = dir_hash(m['abs_path'])

    groups = {}
    for m in modules:
        ident = m['key'] or m['slug']
        groups.setdefault((ident, m['hash']), []).append(m)

    reg = load_registry(archive_root)

    for (ident, h), members in sorted(groups.items()):
        if len(members) < 2:
            continue

        slug = members[0]['slug']
        target = os.path.join(shared_root, slug)
        total = sum(_dir_size(m['abs_path']) for m in members)

        if dry_run:
            keep = _dir_size(members[0]['abs_path'])
            report.append(
                f"[DRY-RUN] {slug}: {len(members)} copies "
                f"({', '.join(m['plan'] for m in members)}) -> {SHARED_DIRNAME}/{slug} "
                f"(duplicated bytes: {total}, reclaimable: {total - keep})"
            )
            continue

        members.sort(key=lambda m: _dir_size(m['abs_path']), reverse=True)
        canonical = members[0]

        os.makedirs(shared_root, exist_ok=True)
        if os.path.exists(target):
            remove_path(target)
        shutil.move(canonical['abs_path'], target)

        meta = canonical['meta'] or {}
        meta.update({
            'package_key': ident if not ident.startswith('hash:') else None,
            'content_hash': h,
            'referenced_by': sorted({m['plan'] for m in members}),
            'shared': True,
        })
        write_meta(target, meta)

        used_modes = set()
        for m in members:
            used_modes.add(link_dir(target, m['abs_path'], mode=link_mode))

        reg['modules'][ident] = {
            'slug': slug,
            'path': f"{SHARED_DIRNAME}/{slug}",
            'content_hash': h,
            'referenced_by': meta['referenced_by'],
        }
        report.append(
            f"{slug}: {len(members)} copies -> {SHARED_DIRNAME}/{slug} "
            f"(links: {','.join(sorted(used_modes))})"
        )

    if not dry_run:
        save_registry(archive_root, reg)

    if verbose:
        for line in report:
            print(line)
        print(f"\n{len(report)} module group(s) {'would be ' if dry_run else ''}relocated.")
    return report


def materialize(archive_root, plan, verbose=True):
    """Replace linked modules of one plan with real copies (for zipping/sharing)."""
    archive_root = os.path.abspath(archive_root)
    plan_dir = os.path.join(archive_root, plan)
    if not os.path.isdir(plan_dir):
        raise SystemExit(f"plan not found: {plan_dir}")

    restored = 0
    for dirpath, dirnames, _fns in os.walk(plan_dir):
        for d in list(dirnames):
            p = os.path.join(dirpath, d)
            if is_link(p):
                real = os.path.realpath(p)
                remove_path(p)
                shutil.copytree(real, p)
                restored += 1
                dirnames.remove(d)
    if verbose:
        print(f"[MATERIALIZE] {plan}: {restored} linked module(s) replaced with real copies.")
    return restored


def verify(archive_root, verbose=True):
    """Report broken links under archive_root."""
    archive_root = os.path.abspath(archive_root)
    broken = []
    for root, dirnames, _f in os.walk(archive_root):
        for d in dirnames:
            p = os.path.join(root, d)
            if is_link(p) and not os.path.exists(p):
                broken.append(os.path.relpath(p, archive_root))

    if verbose:
        print(f"broken links: {len(broken)}")
        for b in broken:
            print('  ', b)
    return broken


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description='Shared module store utilities.')
    ap.add_argument('--archive-root', required=True)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--link-mode', default='auto', choices=['auto', 'symlink', 'junction', 'copy'])
    ap.add_argument('--verify', action='store_true')
    a = ap.parse_args()
    if a.verify:
        verify(a.archive_root)
    else:
        relocate_all(a.archive_root, dry_run=a.dry_run, link_mode=a.link_mode)
