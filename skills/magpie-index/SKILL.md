---
name: magpie-index
description: "Magpie index: the skills the plugin generated and how to open them."
---

# Magpie — index

This plugin turns your **Instagram saved posts** (and liked posts) into
generated Hermes skills, incrementally, from saved-item DATA only.

## The three tools

| Tool | Use it for |
|---|---|
| `magpie_import` | Run the pipeline: `items` (inline array) or `path` (Instagram `saved_posts.json` export, `saved_items.json`, or a text file of post URLs). No args = read `import_dir/saved_items.json`. |
| `magpie_status` | Read-only state: last run, ledger counts, generated + registered skills, pending review items. |
| `magpie_review` | Read-only, item by item: caption head, category, two-track assessment, the generated skill. Read before registering. |

## How generated skills are named

Each generated skill is registered namespaced as `magpie:<name>` and is
listed by `magpie_status` / `magpie_review`. Load one with:

```
skill_view("magpie:<name>")
```

Registration is off by default (`register_generated_skills: false`): the files
are written and reviewable first. A plugin reload re-registers everything
generated before it from the plugin registry.

## Where things live

- Imported item set, ledger, generated skills, assessment output:
  `<hermes home>/plugin-data/magpie/`
- Settings (Desktop → Plugins → magpie): `import_dir`, `enrich`
  (`llm` | `rules`), `llm_max_items`, `generate_limit`,
  `register_generated_skills`.

## Input schema reminder

```json
[{"id": "CxAbCdEfGhI", "url": "https://www.instagram.com/p/CxAbCdEfGhI/",
  "author": "creator_name", "caption": "post caption…",
  "saved_at": "2026-11-01T09:00:00Z", "kind": "saved"}]
```

Instagram's "Download your information" JSON (`saved_posts.json`) works as
`path` directly — the `saved_saved_media` / `string_map_data` and the newer
`label_values` shapes both parse.
