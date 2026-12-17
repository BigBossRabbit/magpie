"""export_import.py — the input layer for Magpie.

The plugin is data-in: it never talks to Instagram and never reads a browser
profile. Items arrive one of two ways:

  * ``items`` — an inline array the AGENT collected through the host's own
    browser tool (the host owns that consent and its own session), in the
    normalized ``saved_items`` schema;
  * ``path`` — a file the user points at. Three shapes are understood:
      - a normalized ``saved_items.json`` array (the documented schema);
      - Instagram's **"Download your information"** JSON export
        (``saved_posts.json``): the ``saved_saved_media`` wrapper with
        ``string_map_data`` entries — or the newer ``label_values`` shape
        (URL / Caption / Username) — and ``string_list_data`` variants;
      - a plain text file with one Instagram post URL per line.

Nothing is guessed silently: a file that yields no usable items raises
ImportValidationError, and every item is validated before it enters the
pipeline.

Normalized saved_items schema (one object per post):

    {
      "id": "CxAbCdEfGhI",          # required, the post shortcode
      "url": "https://www.instagram.com/p/CxAbCdEfGhI/",   # optional
      "author": "creator_name",      # optional
      "caption": "post caption…",     # optional; "text" is accepted as alias
      "saved_at": "2026-11-01T09:00:00Z",   # optional (ISO or unix seconds)
      "kind": "saved" | "liked"      # optional, default saved
    }
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SHORTCODE_RE = re.compile(r"instagram\.com/(?:[^/\s]+/)?(?:p|reel|tv)/([A-Za-z0-9_-]+)")
URL_RE = re.compile(r"https?://\S*instagram\.com/(?:p|reel|tv)/[A-Za-z0-9_-]+/?", re.I)
KINDS = ("saved", "liked")


class ImportValidationError(ValueError):
    """A saved-items input is not a usable Instagram saved-items payload."""


def _shortcode_from_url(url: str) -> str:
    m = SHORTCODE_RE.search(url or "")
    return m.group(1) if m else ""


def _str_field(item: dict, *names: str) -> str:
    for name in names:
        value = item.get(name)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def normalize_item(idx: int, item) -> dict:
    """Validate one saved post and return its normalized copy."""
    if not isinstance(item, dict):
        raise ImportValidationError(
            f"items[{idx}] must be an object, got {type(item).__name__}")
    raw_id = item.get("id")
    if isinstance(raw_id, int) and not isinstance(raw_id, bool):
        raw_id = str(raw_id)
    url = _str_field(item, "url", "link", "href")
    if raw_id is None or (isinstance(raw_id, str) and not raw_id.strip()):
        shortcode = _shortcode_from_url(url)
        if not shortcode:
            raise ImportValidationError(
                f"items[{idx}] needs an id (the post shortcode) or a post url")
        raw_id = shortcode
    if not isinstance(raw_id, str):
        raise ImportValidationError(f"items[{idx}].id must be a string")
    shortcode = raw_id.strip()
    caption = _str_field(item, "caption", "text")
    author = _str_field(item, "author", "username", "owner")
    kind = item.get("kind") or "saved"
    if not isinstance(kind, str) or kind.strip() not in KINDS:
        raise ImportValidationError(
            f"items[{idx}].kind must be one of {', '.join(KINDS)}")
    for field in ("author", "caption"):
        value = item.get(field)
        if value is not None and not isinstance(value, str):
            raise ImportValidationError(
                f"items[{idx}].{field} must be a string, got "
                f"{type(value).__name__}")
    saved_at = item.get("saved_at")
    if saved_at is not None and not isinstance(saved_at, (str, int, float)):
        raise ImportValidationError(
            f"items[{idx}].saved_at must be a string or number")
    return {
        "id": shortcode,
        "url": url or f"https://www.instagram.com/p/{shortcode}/",
        "author": author,
        "caption": caption,
        "saved_at": str(saved_at) if saved_at is not None else None,
        "kind": kind.strip(),
    }


# ── the Instagram "Download your information" export adapter ─────────────────

def _export_entries(data):
    """The entry list of an Instagram export (wrapper or bare list)."""
    if isinstance(data, dict):
        if isinstance(data.get("saved_saved_media"), list):
            return data["saved_saved_media"]
        for key in ("saved_media", "saved_posts", "items"):
            if isinstance(data.get(key), list):
                return data[key]
        for value in data.values():
            if isinstance(value, list) and value and all(
                    isinstance(x, dict) for x in value):
                return value
        return [data]
    if isinstance(data, list):
        return data
    raise ImportValidationError(
        f"expected a JSON array or object, got {type(data).__name__}")


def _is_canonical(entry: dict) -> bool:
    return ("id" in entry and "string_map_data" not in entry
            and "label_values" not in entry and "string_list_data" not in entry)


def _from_export_entry(idx: int, entry) -> dict:
    """Map ONE Instagram export record (any of the known shapes)."""
    if isinstance(entry, dict) and _is_canonical(entry):
        return normalize_item(idx, entry)
    if not isinstance(entry, dict):
        raise ImportValidationError(
            f"export entry[{idx}] must be an object")
    href = _str_field(entry, "href", "url", "link")
    caption = _str_field(entry, "caption", "text")
    author = _str_field(entry, "title", "author", "username")
    timestamp = entry.get("timestamp")
    smd = entry.get("string_map_data")
    if isinstance(smd, dict):
        for key, value in smd.items():
            if not isinstance(value, dict):
                continue
            low = str(key).lower()
            if not href and isinstance(value.get("href"), str) and value["href"]:
                href = value["href"]
            if timestamp is None and value.get("timestamp") is not None:
                timestamp = value.get("timestamp")
            if not caption and "caption" in low and isinstance(value.get("value"), str):
                caption = value["value"]
            if not author and ("username" in low or "owner" in low) \
                    and isinstance(value.get("value"), str) and value["value"]:
                author = value["value"]
    lvs = entry.get("label_values")
    if isinstance(lvs, list):
        for lv in lvs:
            if not isinstance(lv, dict):
                continue
            label = str(lv.get("label") or "").lower()
            value = lv.get("value") or lv.get("href") or ""
            if not isinstance(value, str):
                value = str(value)
            if not href and ("url" in label or "link" in label):
                href = lv.get("href") or value
            elif "caption" in label and value and not caption:
                caption = value
            elif ("username" in label or "user" in label) and value and not author:
                author = value
            elif "saved" in label and timestamp is None and entry.get("timestamp"):
                timestamp = entry.get("timestamp")
    sls = entry.get("string_list_data")
    if isinstance(sls, list):
        for value in sls:
            if not isinstance(value, dict):
                continue
            if not href and isinstance(value.get("href"), str):
                href = value["href"]
            if timestamp is None and value.get("timestamp") is not None:
                timestamp = value.get("timestamp")
    shortcode = _shortcode_from_url(href)
    if not shortcode:
        raise ImportValidationError(
            f"export entry[{idx}] has no Instagram post link (href)")
    return normalize_item(idx, {
        "id": shortcode,
        "url": href,
        "author": author,
        "caption": caption,
        "saved_at": timestamp,
        "kind": entry.get("kind") or "saved",
    })


def _parse_json(data) -> list:
    entries = _export_entries(data)
    if not entries:
        raise ImportValidationError("the export contains no saved posts")
    return [_from_export_entry(idx, entry) for idx, entry in enumerate(entries)]


def _parse_text_urls(text: str) -> list:
    urls = URL_RE.findall(text)
    items, seen = [], set()
    for url in urls:
        code = _shortcode_from_url(url)
        if not code or code in seen:
            continue
        seen.add(code)
        items.append(normalize_item(len(items), {
            "id": code, "url": url, "kind": "saved"}))
    if not items:
        raise ImportValidationError("no Instagram post URLs found in the file")
    return items


def load_file(path) -> list:
    """Load + validate any supported Instagram saved-items file."""
    file_path = Path(path).expanduser()
    if not file_path.is_file():
        raise ImportValidationError(f"import file not found: {file_path}")
    try:
        text = file_path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportValidationError(
            f"import file {file_path} is not UTF-8 text: {exc}") from exc
    if file_path.suffix.lower() == ".json":
        try:
            return _parse_json(json.loads(text))
        except json.JSONDecodeError as exc:
            raise ImportValidationError(
                f"import file {file_path} is not valid JSON: {exc}") from exc
    try:
        return _parse_json(json.loads(text))
    except json.JSONDecodeError:
        return _parse_text_urls(text)


def load(path=None, items=None) -> list:
    """Exactly one of path/items (path wins); a validated saved-items list."""
    if path:
        return load_file(path)
    if items is not None:
        if not isinstance(items, list):
            raise ImportValidationError(
                f"expected a JSON array of saved items, got "
                f"{type(items).__name__}")
        return [normalize_item(idx, it) for idx, it in enumerate(items)]
    raise ImportValidationError(
        "magpie_import needs a saved-items file (path) or an inline "
        "array (items)")
