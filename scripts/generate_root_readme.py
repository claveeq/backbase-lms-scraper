#!/usr/bin/env python3
"""
Build the master README.md index for an extracted learning path.
Resolves folder names from what is actually on disk (matched by numeric prefix),
so it never drifts from the canonical slug scheme. Modules that are symlinks into
`shared/` are badged with an arrow.

Usage:
    python3 generate_root_readme.py --archive <dir> --manifest <learning_plan_manifest.json>
"""

import argparse
import json
import os
import re


def slugify(name):
    return re.sub(r'[^a-z0-9]+', '_', str(name).lower()).strip('_') or 'untitled'


def build(archive, manifest_path):
    with open(manifest_path) as f:
        manifest = json.load(f)

    has_shared = any(os.path.islink(os.path.join(dp, d))
                     for dp, dns, _f in os.walk(archive) for d in dns)
    legend = ("\n*\u2197 shared = module stored once in `shared/` and linked (not duplicated).*\n"
              if has_shared else "")

    lines = ["# Learning Path Archive\n",
             legend,
             "Offline Markdown archive: lessons, diagrams, videos, quizzes and attachments.\n",
             "## Courses\n"]

    for idx, course in enumerate(manifest):
        cname = course.get('name', f'Course {idx+1}')
        pkgs = course.get('packages', [])
        prefix = f"{idx+1:02d}_"
        cands = sorted(d for d in os.listdir(archive)
                       if d.startswith(prefix) and os.path.isdir(os.path.join(archive, d)))
        cdir = cands[0] if cands else f"{idx+1:02d}_{slugify(cname)}"

        lines.append(f"### {idx+1:02d}. {cname}")
        if len(pkgs) > 1:
            for p_idx, pkg in enumerate(pkgs):
                pprefix = f"{p_idx+1:02d}_"
                pcands = sorted(d for d in os.listdir(os.path.join(archive, cdir))
                                if d.startswith(pprefix) and os.path.isdir(os.path.join(archive, cdir, d)))
                pdir = pcands[0] if pcands else f"{pprefix}{slugify(pkg.get('title'))}"
                badge = " *\u2197 shared*" if os.path.islink(os.path.join(archive, cdir, pdir)) else ""
                lines.append(f"- [{pkg.get('title')}](./{cdir}/{pdir}/README.md){badge}")
        else:
            badge = " *\u2197 shared*" if os.path.islink(os.path.join(archive, cdir)) else ""
            lines.append(f"- [{cname}](./{cdir}/README.md){badge}")
        lines.append("")

    out = os.path.join(archive, 'README.md')
    with open(out, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines) + "\n")
    print(f"Wrote {out}")


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description="Build the archive README index.")
    ap.add_argument('--archive', required=True)
    ap.add_argument('--manifest', required=True)
    a = ap.parse_args()
    build(a.archive, a.manifest)
