![Magpie banner](assets/magpie-banner.svg)

# Magpie

**Magpie — harvest what you saved on Instagram.**
Turns your **Instagram saved posts** (and liked posts) into reusable,
ready-to-load Hermes skills — locally, with no Instagram/Meta app, no access
token and no paid API.

**Magpie** is a standalone plugin: it takes saved-item **data** (Instagram's `saved_posts.json` export, a `saved_items.json` array, a text list of post URLs, or inline items collected by the agent's own browser tool),
maps each item into a skill identity, categorizes it into 15 domains, runs a
two-track assessment, and generates ready-to-load skills.

```
saved posts in → map → categorize → two-track assess → generate →
magpie_review → skill_view("magpie:<name>")
```

---

## What it does

| Tool | What it does |
|---|---|
| `magpie_import` | **The pipeline** (the one way in): takes the saved items as DATA — inline `items` or a `path` to an export / saved_items JSON / URL list — and maps, categorizes, assesses and generates skills, incrementally (a persistent seen-ledger). |
| `magpie_status` | Read-only: last run, ledger counts, generated/registered skills, assessment + LLM-enrichment state, pending review items. |
| `magpie_review` | Read-only, item by item: the caption text, category, both assessment tracks, the generated skill. Everything LLM-shaped lands here for the human — never silently in the ledger. |

### Getting your saved posts out of Instagram (no API key)

1. Instagram → **Accounts Center** → *Your information and permissions* →
   **Export your information** → *Create export*.
2. Choose **Export to device**, pick **Saved** (or everything), and set the
   format to **JSON**.
3. Request — the archive usually arrives in minutes.
4. Unzip it and point the plugin at `saved_posts.json` (in
   `your_instagram_activity/saved/` on recent exports; Meta has renamed the
   folder between versions — search the unzipped folder for `saved_posts`).

The JSON export carries the post **link, the account name and the saved
timestamp**; newer exports also carry a **Caption**. When there is no caption,
the skill's identity and category come from the link/account alone — feed
inline items with captions (collected via the agent's browser tool) when you
want rich topics.

### The settings (Desktop → Plugins → magpie)

| Setting | Default | Meaning |
|---|---|---|
| `import_dir` | `""` | Directory `magpie_import` reads `saved_items.json` from when a call passes neither `path` nor `items`. Empty = no default. |
| `enrich` | `llm` | `llm` = map/categorize/assess run through the host LLM (`ctx.llm` — your active provider and model, **host-owned credentials, zero keys in this plugin**) with the deterministic rules engine as the bit-for-bit fallback; `rules` = zero LLM calls. |
| `llm_max_items` | `50` | Per-run cap on items sent for LLM enrichment (a token-spend guard). `0` disables. |
| `generate_limit` | `5` | Max skills per category per run. `0` = assess-only. A call may lower it, never raise it. |
| `register_generated_skills` | `false` | Register generated skills (`magpie:<name>`, loaded with `skill_view`). Off by default — review first, then turn it on; the reviewed skills register at the next plugin load. |

The settings are **the user's**: a tool call cannot change them
(`runtime.setting()` reads the plugin config only). Per call, the entire
argument surface is `path` / `items` (data), `generate_limit` (may only
lower the setting) and `dry_run` on the import tool; read-only filters on
review.

### Review, then register

`register_generated_skills` defaults to **false**: a run writes the skill
files, lists every one in `magpie_review` with its source item, and
stops there. Turn the setting on and the reviewed skills register at the
next plugin load — namespaced (`magpie:<name>`), loadable with
`skill_view` — and every skill generated while the setting stays on
registers at the end of its run. The CURRENT setting is the only gate on
the reload scan: while it is off, a reload registers NOTHING; switch it
back on and every reviewed skill in the registry registers again.

### The LLM layer (`ctx.llm`), and when there is no LLM

The rules engine (regex mapping, weighted-keyword categorizing, a two-track
assessor, Jinja2 generation) always runs. `ctx.llm` is an optional
**enrichment layer** over it: map (curated skill identity), categorize (the
LLM classifies what the keyword engine left `uncategorized`; a confident
disagreement is recorded as `llm_override` in `magpie_review`, never
applied), assess (keyword hits are the floor; LLM-derived Track-B hits land
in review only). Generate is never LLM. Zero override arguments are ever
passed; `task=` is only this plugin's own registered auxiliary task
(`magpie_enricher`). Every failure maps to the rules fallback — never a failure,
never a hang.

---

## What this plugin does on your machine (R13 disclosures)

> **In one sentence: the plugin takes saved-item data and never talks to
> Instagram.**
>
> - **Network calls:** **none of its own.** No HTTP client in this plugin
>   opens a socket — not to Instagram, not to Meta, not to any other site.
>   No telemetry, no usage reporting. The only network traffic it can cause
>   is the **optional LLM enrichment** (`enrich: llm`, the default): the
>   credentials — the plugin never sees or stores a key. Per stage, in
>   batches of 10, up to `llm_max_items` items (default 50):
>
>   - **map** — each item's `{id, text}`, where text is the item's mapped
>     description (the post caption, capped at 600 characters). This is
>     the only stage a dry run runs.
>   - **categorize** — `{id, name, description (400-char cap), topics}`.
>   - **assess** — `{id, name, description (400-char cap), topics}`.
>
>   What the text contains depends on your input: items that carry a
>   caption (a saved_items.json / inline item, or an export entry with a
>   caption) send that caption; a plain URL list carries only the post
>   URL/shortcode — no caption reaches the model. Set `enrich: rules` for
>   zero LLM calls.
>
>   **Dry runs** (`dry_run: true`) load, diff and run the map stage only,
>   then stop. Retained under `plugin-data/magpie/`:
>
>   - `saved_items.json` — the full normalized import (title/caption,
>     author and link for every item), written when the input loads;
>   - `mapped_items.json` — the mapped copy of that import, written by the
>     map stage;
>   - `new_items.json` — the new items, with any applied map overrides;
>   - `run_state.json` — the run summary (counts only).
>
>   The seen-ledger, the review rows, the registry and the skill files are
>   untouched — no generation, no registration, no ledger update.
> - **Reads outside the plugin's own data:** one file you point
>   `magpie_import` at (or `<import_dir>/saved_items.json` when the call
>   passes no path/items), plus its own `plugin-data/magpie/` store.
>   **No browser profile, no cookies/keychain, no `auth.json`, no `.env`,
>   no Instagram credentials.**
> - **Shell commands / processes:** none. No subprocess, no browser launch.
> - **Background processes:** none of the plugin's own. A run happens inside
>   a bounded tool call. The bundled Automation Blueprint
>   (`magpie:import`, a ready-made cron job you must explicitly
>   schedule) runs the same pipeline non-interactively from the `import_dir`
>   file.
> - **Stored credentials:** none.
> - **Data + writes:** everything lives in
>   `<hermes home>/plugin-data/magpie/` (survives updates, follows the
>   active profile): the imported item set, the seen-ledger, generated
>   skills, assessment output. Nothing is uploaded anywhere (except the
>   optional LLM enrichment above).
> - **Skill bodies** are rendered from other people's post captions — that
>   is why registration is opt-in.

---

## Part 2 — run the engine without Hermes (optional)

The same engine runs from the repo as plain scripts with a `--data-dir`:

```bash
# 1. put a normalized saved_items.json in a data dir
python3 scripts/map_items_to_repos.py --data-dir ./data
python3 scripts/categorize_repos.py ./data/new_items.json ./data/categorized_items.json
python3 scripts/assess_repos.py ./data/new_items.json ./data/opportunities.json
python3 scripts/generate_skills.py ./data/categorized_items.json ./generated_skills \
    --template plugin_skill.md.j2
python3 scripts/ledger.py report ./data/ledger.json
```

The plugin layer is the same code wired to the host: host-owned data dir,
host-owned LLM, handler-time `register_skill`, and the review store.

## Tests

```bash
pip install -r requirements.txt
python3 tests/test_plugin_surface.py
python3 tests/test_llm_fallback.py
python3 tests/test_settings.py
python3 tests/test_paths.py
python3 tests/test_instagram_export_import.py
python3 tests/test_ledger.py
python3 tests/test_grep_gate.py
python3 tests/test_harvest_driver.py   # needs a hermes checkout (HAVE_HERMES)
python3 tests/test_skills_out.py       # needs a hermes checkout (HAVE_HERMES)
bash tests/run_smoke.sh
```

## License

MIT — see [LICENSE](LICENSE).
