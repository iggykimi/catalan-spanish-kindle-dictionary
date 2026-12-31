#!/usr/bin/env python3
"""Download the data pinned in sources.lock.json and verify each SHA-256.

Usage:
  python fetch.py                 # data the dictionary is built from
  python fetch.py --evaluation    # also the corpora coverage.py measures with
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
LOCK = HERE / "sources.lock.json"
DEFAULT_WORK = HERE / "work"


def source_path(work: pathlib.Path, name: str) -> pathlib.Path:
    """Where the file of a locked source lives. The hash is in the name, so
    changing the lock can never silently reuse the previous edition."""
    for group in json.loads(LOCK.read_text(encoding="utf-8")).values():
        if name in group:
            entry = group[name]
            file_name = entry["url"].rsplit("/", 1)[1]
            return work / "sources" / f"{name}-{entry['sha256'][:12]}-{file_name}"
    raise KeyError(f"{name} is not in {LOCK.name}")


def fetch(work: pathlib.Path, group: str) -> None:
    for name, entry in json.loads(LOCK.read_text(encoding="utf-8")).get(group, {}).items():
        path = source_path(work, name)
        if path.exists():
            data = path.read_bytes()
        else:
            print(f"[fetch] {name} {entry['version']}")
            request = urllib.request.Request(entry["url"], headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=120) as response:
                data = response.read()
        digest = hashlib.sha256(data).hexdigest()
        if digest != entry["sha256"]:
            sys.exit(f"[fetch] {name}: SHA-256 is {digest}, the lock says {entry['sha256']}")
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        print(f"[fetch] {name}: ok ({len(data):,} bytes)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", type=pathlib.Path, default=DEFAULT_WORK)
    ap.add_argument("--evaluation", action="store_true")
    args = ap.parse_args()
    fetch(args.work, "sources")
    if args.evaluation:
        fetch(args.work, "evaluation")


if __name__ == "__main__":
    main()
