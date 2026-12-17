---
name: magpie
description: "Turn your Instagram saved posts into reusable Hermes skills."
version: 1.0.0
author: "BigBossRabbit"
platforms: [darwin, linux, windows]
license: MIT
tags: [instagram, saved, bookmarks, skills, automation, export]
---

# Magpie

Turn the posts you saved (and liked) on Instagram into reusable Hermes AI
skills — no Instagram/Meta app, no access token, no browser automation in the
plugin.

**Data-in.** The plugin takes saved-item DATA: an inline `items` array the
agent collected with Hermes's own browser tool, or a file you point it at —
an Instagram "Download your information" `saved_posts.json` export, a
`saved_items.json` array, or a text file of post URLs. The plugin never
touches Instagram, a browser profile or a cookie store.

## When to Use

- You want your saved Instagram posts turned into runnable Hermes skills.
- You need a refreshed skill library from new saves on a schedule.
- You want a local pipeline that never asks you to register a Meta app.

## What it does

1. **Import** — `magpie_import` loads the saved items (file or inline).
2. **Map** — each item becomes a skill identity (name, description, topics).
3. **Categorize** — weighted keyword matching into the fixed domain set
   (15 domains: the 12 shared with ReapX plus Food & Cooking, Home & DIY,
   Creative & Design).
4. **Assess** — two tracks: worth integrating into your own makeup, and
   business-opportunity value.
5. **Generate** — Jinja2 renders `SKILL.md` files; registration is opt-in
   (`register_generated_skills`).

Everything is incremental: a persistent seen-ledger means a post you already
processed is never processed again.

## Input shapes

Normalized item schema (`saved_items.json` or inline `items`):

```json
{
  "id": "CxAbCdEfGhI",
  "url": "https://www.instagram.com/p/CxAbCdEfGhI/",
  "author": "creator_name",
  "caption": "post caption…",
  "saved_at": "2026-11-01T09:00:00Z",
  "kind": "saved"
}
```

Accepted files when you pass `path`:

- **Instagram export** — `saved_posts.json` from "Download your information"
  (JSON): the `saved_saved_media` wrapper with `string_map_data`, the newer
  `label_values` (URL / Caption / Username) shape, and `string_list_data`
  variants all parse.
- **saved_items.json** — the normalized array above (or an object with an
  `items` / `saved_posts` / `saved_media` array).
- **Plain text** — one Instagram post URL per line.

## Prerequisites

- Python 3.11+ and `jinja2` (installed by Hermes for the plugin path:
  `pip install -r requirements.txt` for the standalone path).
- No Instagram account connection, no API key, no OAuth client.

## How to Run

Install the plugin and ask the agent to refresh your skill library from your
Instagram saves — it calls `magpie_import`. Or, from the repo (standalone
engine, no Hermes):

```bash
cat > ./data/saved_items.json <<'JSON'
[{"id": "CxAbCdEfGhI", "author": "creator_name", "caption": "Example #tag"}]
JSON
python3 scripts/map_items_to_repos.py --data-dir ./data
python3 scripts/categorize_repos.py ./data/new_items.json ./data/categorized_items.json
python3 scripts/assess_repos.py ./data/new_items.json ./data/opportunities.json
python3 scripts/generate_skills.py ./data/categorized_items.json ./generated_skills --template plugin_skill.md.j2
```

## Security Notes

- **No network calls of its own** — no HTTP client in the plugin, no
  telemetry. Optional LLM enrichment goes through the Hermes host (`ctx.llm`)
  with host-owned credentials; `enrich: rules` disables it.
- **Reads only the file you point it at** (or `import_dir/saved_items.json`).
- **No stored credentials.**
- **Nothing is uploaded** (except the optional LLM enrichment).
- All runtime data lives under `plugin-data/magpie/`; nothing personal is
  committed.

## Troubleshooting

- **"import_not_found"** → the `path` you passed does not exist.
- **"import_invalid"** → the file is not one of the accepted shapes (an
  export record with no post link, an empty array, an item with no id/url).
- **0 new items** → the seen-ledger already has every item; nothing was
  reprocessed.
- **Skills not loadable** → `register_generated_skills` is off by default;
  read `magpie_review` first, then turn it on.

## Pitfalls

- Older JSON exports carry **only the link, account and timestamp** — no
  caption. Use inline items (captions) when you want rich topics.
- Meta renames export folders between versions — search the unzipped folder
  for `saved_posts`.
- The ledger keys on the post shortcode, so re-exporting the same list is
  safe.

## Lineage

Derived from [reapx](https://github.com/BigBossRabbit/reapx) (same owner) —
different transport (Instagram export adapters: saved_posts.json /
string_map_data / label_values / string_list_data), an Instagram mapper, and
three extra content domains.
