#!/usr/bin/env python
"""Check the links of every tracked .md file. Standard library only, no model calls.

    python scripts/check_links.py              # relative links and anchors, then external URLs (needs network)
    python scripts/check_links.py --offline    # relative links and anchors only

Relative links must point to an existing file or folder (and an existing heading when they have an anchor).
External URLs must answer with a status below 400 (one retry). Exit code 1 when anything fails.
"""

from __future__ import annotations

import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"(?<!\!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)|!\[[^\]]*\]\(([^)\s]+)\)")
SKIP_HOSTS = ("github.com/elizabethfuentes12/token-optimization-sample",)  # this repo's own URL exists only once it is public


def md_files() -> list[Path]:
    out = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    return [ROOT / p for p in out]


def slug(heading: str) -> str:
    s = re.sub(r"[`*_]", "", heading.strip().lower())
    s = re.sub(r"[^\w\- ]", "", s)
    return s.replace(" ", "-")


def anchors(path: Path) -> set[str]:
    text = re.sub(r"```.*?```", "", path.read_text(), flags=re.S)
    return {slug(m.group(1)) for m in re.finditer(r"(?m)^#{1,6}\s+(.*)$", text)}


def check_url(url: str) -> str | None:
    err = "unknown"
    for _ in (1, 2):  # retry once
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (link check)"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                if r.status < 400:
                    return None
                err = f"HTTP {r.status}"
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}"
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            err = str(e)[:80]
    return err


def main() -> int:
    offline = "--offline" in sys.argv
    bad, urls = [], {}
    for f in md_files():
        text = re.sub(r"```.*?```", "", f.read_text(), flags=re.S)
        for m in LINK.finditer(text):
            target = m.group(1) or m.group(2)
            if target.startswith(("http://", "https://")):
                urls.setdefault(target, []).append(f)
            elif target.startswith(("mailto:", "#")) and not target.startswith("#"):
                continue
            else:
                path_part, _, frag = target.partition("#")
                dest = f if not path_part else (f.parent / path_part).resolve()
                if not dest.exists():
                    bad.append(f"{f.relative_to(ROOT)}: missing {target}")
                elif frag and dest.suffix == ".md" and slug(frag) not in anchors(dest):
                    bad.append(f"{f.relative_to(ROOT)}: missing anchor {target}")
    if not offline:
        for url, files in sorted(urls.items()):
            if any(h in url for h in SKIP_HOSTS):
                continue
            err = check_url(url)
            if err:
                bad.append(f"{files[0].relative_to(ROOT)}: {url} -> {err}")
    print(f"checked {len(md_files())} files, {len(urls)} external URLs" + (" (skipped)" if offline else ""))
    for b in bad:
        print("FAIL", b)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
