"""schemas.py — the three registered tool schemas.

Every handler returns a JSON string always and never raises (tools.py). The
``description`` fields are how the model decides when to use a tool.

The arg surface is a DELIBERATE allowlist: settings (enrich, llm_max_items,
import_dir, generate_limit, register_generated_skills) are the user's and are
read from the plugin config only. A call may pass per-call DATA (path/items)
and the two per-call knobs that can only narrow the configured run
(generate_limit, dry_run).
"""
from __future__ import annotations

IMPORT = {
    "name": "magpie_import",
    "description": (
        "Turn Instagram saved posts (and liked posts) into ready-to-load "
        "Hermes skills. Takes the items as DATA — either an inline `items` "
        "array (the agent reads instagram.com's Saved list with its own "
        "browser tool, with the user's consent, and passes the items in) or a "
        "`path` to a file: an Instagram 'Download your information' "
        "saved_posts.json export, a saved_items.json array, or a plain text "
        "list of post URLs ([{id, url, author, caption, saved_at, kind}]). "
        "The plugin itself never touches Instagram, a browser profile or a "
        "cookie store. Then, INCREMENTALLY (a persistent seen-ledger): maps "
        "each NEW item to a skill schema, categorizes it into one of the "
        "fixed domains, runs a two-track assessment (worth integrating into "
        "the user's own makeup / business-opportunity value), and generates "
        "skill files that `magpie_review` lists (registered namespaced as "
        "magpie:<name> only when the register_generated_skills setting "
        "is on). Use when the user mentions their Instagram saved posts, "
        "saving things on Instagram, or refreshing their skill library from "
        "Instagram."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "path":  {"type": "string",
                      "description": "Path to the saved-items input: an "
                                     "Instagram saved_posts.json export, a "
                                     "saved_items.json array ([{id, url, "
                                     "author, caption, saved_at, kind}]), or a "
                                     "text file of post URLs. Required unless "
                                     "items is given; falls back to the "
                                     "import_dir setting."},
            "items": {"type": "array", "items": {"type": "object"},
                      "description": "Inline saved-items array (same schema) — "
                                     "what the agent collected itself. Use "
                                     "instead of path (path wins if both are "
                                     "given)."},
            "generate_limit": {"type": "integer", "minimum": 0,
                               "description": "Per-call cap on skills generated "
                                              "per category; may only LOWER the "
                                              "generate_limit setting, never "
                                              "raise it. 0 = assess only."},
            "dry_run": {"type": "boolean", "default": False,
                        "description": "Load + diff + enrich only; no "
                                       "generation, no ledger update, nothing "
                                       "registered."},
        },
        "required": [],
    },
}

STATUS = {
    "name": "magpie_status",
    "description": (
        "Read-only Magpie status: last run, ledger counts (total seen "
        "/ new last run), skills generated + registered (namespaced names), "
        "last two-track assessment counts, LLM enrichment state (engine used, "
        "items, errors), and pending review items. Use before/after a run, or "
        "whenever the user asks what Magpie has done or what skills "
        "it gave them."
    ),
    "parameters": {"type": "object", "properties": {}, "required": []},
}

REVIEW = {
    "name": "magpie_review",
    "description": (
        "Review what the last run produced, item by item: each new saved post "
        "with its caption text, category, two-track assessment "
        "(integrate-into-makeup / business-opportunity + rationale), and the "
        "generated skill (namespaced name + frontmatter head). Supports "
        "since/category/opportunity filters. This is the human-in-the-loop "
        "surface of the two-track assessment — LLM-derived opportunities land "
        "here, never silently in the ledger. Read this before turning "
        "register_generated_skills on: skill bodies come from other people's "
        "post captions."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "since":      {"type": "string", "description": "ISO datetime; review items "
                                "first seen after this (default: last run)."},
            "category":   {"type": "string", "description": "One of the fixed domain keys."},
            "opportunities_only": {"type": "boolean", "default": False},
            "include_skill_md":   {"type": "boolean", "default": False,
                                   "description": "Include each generated SKILL.md's "
                                                  "first 40 lines."},
        },
        "required": [],
    },
}

ALL = {s["name"]: s for s in (IMPORT, STATUS, REVIEW)}
