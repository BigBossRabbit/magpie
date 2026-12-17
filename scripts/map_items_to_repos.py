#!/usr/bin/env python3
"""map_items_to_repos.py — map normalized Instagram saved posts into the
shared pipeline's ``mapped_items.json`` schema, so the categorize / assess /
generate / ledger stages run unchanged.

Schema mapping (per saved post):

  name             <- slug of the caption (fallback: instagram-<shortcode>)
  description      <- the caption text
  topics           <- hashtags found in the caption
  html_url         <- the post URL (built from the shortcode when absent)
  owner            <- {login: <author>}
  stargazers_count <- 0 (Instagram does not expose a like count here)
  _saved_id        <- the stable shortcode (ledger + review identity)
  _saved_at        <- saved_at when present
  _kind            <- saved | liked

Reads <data-dir>/saved_items.json, writes <data-dir>/mapped_items.json
(default data dir: the repo's data/; see the paths module — the plugin layer
maps into its plugin-data dir).
"""
import argparse
import json
import re
import sys
from pathlib import Path

# The data-dir seam. Flat sibling import, standalone-style.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from magpie_paths import resolve_data_dir, add_data_dir_arg

HASHTAG_RE = re.compile(r"#([A-Za-z0-9_]+)")
PLATFORM = "instagram"


def slugify(text, fallback="item"):
    """Turn arbitrary text into a safe slug."""
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text or "").strip("-").lower()
    return s[:80] or fallback


def map_item(it):
    """Map ONE normalized saved item into the shared item schema."""
    sid = str(it.get("id") or "")
    caption = re.sub(r"\s+", " ", (it.get("caption") or it.get("text") or "")).strip()
    author = (it.get("author") or "").strip()

    name = slugify(caption, f"instagram-{sid}")
    description = caption[:1000] or (
        f"An Instagram post saved by the user"
        + (f" (@{author})" if author else "")
        + f" — {sid}")

    topics = sorted({h.lower() for h in HASHTAG_RE.findall(caption)})[:12]

    url = it.get("url") or f"https://www.instagram.com/p/{sid}/"
    return {
        "id": f"{PLATFORM}:{sid}",
        "name": name,
        "description": description,
        "language": None,
        "topics": topics,
        "html_url": url,
        "owner": {"login": author or "unknown"},
        "stargazers_count": 0,
        "_saved_id": sid,
        "_saved_at": it.get("saved_at"),
        "_kind": it.get("kind") or "saved",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="map_items_to_repos",
        description="Map saved_items.json into the mapped_items.json schema.")
    add_data_dir_arg(parser)
    args = parser.parse_args(argv)

    input_file = resolve_data_dir(args.data_dir) / "saved_items.json"
    output_file = resolve_data_dir(args.data_dir) / "mapped_items.json"

    if not input_file.exists():
        sys.exit(f"ERROR: {input_file} not found.")
    with open(input_file, encoding="utf-8") as f:
        items = json.load(f)

    mapped = [map_item(it) for it in items]
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(mapped, f, indent=2, ensure_ascii=False)

    print(f"[map_items_to_repos] Mapped {len(mapped)} saved items -> "
          f"{output_file}")
    print(f"[map_items_to_repos] (target schema: mapped_items.json, "
          f"{len(mapped)} items)")


if __name__ == "__main__":
    main()
