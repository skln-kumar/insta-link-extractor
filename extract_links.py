#!/usr/bin/env python3
"""Extract website URLs from instaloader caption JSON files; dedup against existing Drive copy.

Usage: extract_links.py <metadata_dir> <links.tsv>

Reads instaloader post-metadata files (*.json and *.json.xz) under <metadata_dir>.
Appends new URLs to <links.tsv> as: url<TAB>profile<TAB>caption snippet.
"""
import json
import lzma
import pathlib
import re
import sys

URL_RE = re.compile(r"https?://[^\s\)\]]+")
TRIM_CHARS = ".,;:!?"


def caption_text(obj):
    """Pull the caption text out of one instaloader metadata object."""
    if not isinstance(obj, dict):
        return ""
    node = obj.get("node") if isinstance(obj.get("node"), dict) else obj
    # Current instaloader layout:
    # {"node": {"edge_media_to_caption": {"edges": [{"node": {"text": "..."}}]}}}
    edges = ((node.get("edge_media_to_caption") or {}).get("edges")) or []
    for edge in edges:
        text = ((edge or {}).get("node") or {}).get("text")
        if text:
            return text
    # Older / alternate layouts: captionText, caption, text (string or {"text": ...}).
    for key in ("captionText", "caption", "text"):
        val = node.get(key)
        if isinstance(val, str) and val:
            return val
        if isinstance(val, dict) and isinstance(val.get("text"), str):
            return val["text"]
    return ""


def iter_records(text):
    """Yield JSON objects from a file that may be one pretty JSON doc or JSON lines."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue
        return
    if isinstance(data, list):
        yield from data
    else:
        yield data


def read_text(path):
    if path.suffix == ".xz":
        with lzma.open(path, "rt", encoding="utf-8", errors="ignore") as f:
            return f.read()
    return path.read_text(encoding="utf-8", errors="ignore")


def main():
    if len(sys.argv) < 3:
        sys.exit("usage: extract_links.py <metadata_dir> <links.tsv>")
    root = pathlib.Path(sys.argv[1])
    dst = pathlib.Path(sys.argv[2])

    found = {}
    files = list(root.rglob("*.json")) + list(root.rglob("*.json.xz"))
    for p in sorted(set(files)):
        try:
            text = read_text(p)
        except OSError:
            continue
        profile = p.parent.name if p.parent != root else p.stem
        for record in iter_records(text):
            cap = caption_text(record)
            if not cap:
                continue
            for u in URL_RE.findall(cap):
                found.setdefault(u.rstrip(TRIM_CHARS), (profile, cap[:80]))

    existing = set()
    if dst.exists():
        for line in dst.read_text(encoding="utf-8", errors="ignore").splitlines():
            parts = line.split("\t")
            if parts and parts[0]:
                existing.add(parts[0])

    new = [(u, v[0], v[1].replace("\n", " ").replace("\t", " "))
           for u, v in found.items() if u not in existing]
    if not new:
        print(f"no new links ({len(found)} already known)")
        return
    with open(dst, "a", encoding="utf-8") as f:
        for u, profile, snippet in new:
            f.write(f"{u}\t{profile}\t{snippet}\n")
    print(f"added {len(new)} new links")


if __name__ == "__main__":
    main()
