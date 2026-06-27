# Task 4 Report: SQLite Store For Durable Artifacts

- Added `tests/test_store.py` exactly with the two required tests (`test_store_round_trips_holdings`, `test_store_round_trips_brief`) using current contracts from `src/mi_platform/models.py`.
- Added `src/mi_platform/store.py` implementing `MarketStore` with:
  - `initialize()`
  - `save_holdings()` / `list_holdings()`
  - `save_sources()` / `list_sources()`
  - `save_committee_reviews()`
  - `save_recommendations()` / `list_recommendations()`
  - `save_weekly_brief()`
  - `latest_weekly_brief()`
  - `list_weekly_briefs()`
- Step 2 failure check was observed as expected after adding tests: `ModuleNotFoundError: No module named 'mi_platform.store'`.
- Passed verification:
  - `source .venv311/bin/activate && pytest tests/test_store.py -v` → `2 passed`
  - `source .venv311/bin/activate && pytest -q` → `13 passed`
- Self-review notes:
  - Implementation matches the brief’s SQL schema and persist/load strategy (`model_dump_json` + JSON loads + `model_validate`).
  - No behavioral changes were made outside the new store/test files.
  - I did not run linting due `ruff` not being installed in `.venv311` (command unavailable), but tests are green and scope is narrow.

## Follow-up fix (durability correction)

- Updated `Recommendation` contract to include durable `id: str` while retaining `ticker`.
- Updated store contract for recommendations:
  - `recommendations` table now uses `id text primary key`.
  - Added `ticker text not null` column for queryability.
  - `save_recommendations()` now inserts by `id`, preserving multiple recommendations per ticker.
  - `list_recommendations()` now orders deterministically by `ticker asc, id asc`.
- Added a dedicated store test:
  - `test_store_allows_multiple_recommendations_for_same_ticker` verifies two recommendations for `NVDA` with ids `rec-nvda-1` and `rec-nvda-2` both persist and list distinctly.
- Updated `test_models.py`, `.superpowers/sdd/task-4-brief.md`, and `docs/superpowers/plans/2026-06-26-market-intelligence-dashboard-implementation.md` to use explicit recommendation IDs (including brief `recommendation_ids` lists).
- Re-verified:
  - `source .venv311/bin/activate && pytest tests/test_models.py tests/test_store.py -v` → `7 passed`.
  - `source .venv311/bin/activate && pytest -q` → `14 passed`.

## Follow-up fix (stable ids across runs)

- Updated implementation plan snippet in `docs/superpowers/plans/2026-06-26-market-intelligence-dashboard-implementation.md` to use run/review-specific recommendation IDs:
  - `id=f"rec-{committee_review_id}-{candidate.ticker.lower()}"`
  - replaced legacy `id=f"rec-{candidate.ticker.lower()}-base"` pattern.
- Confirmed `.superpowers/sdd/task-*.md` contains no remaining stale review of this snippet (no Task 6/8 brief files present in current tree).
- Added optional deterministic ordering hardening:
  - `list_sources()` now orders by `retrieved_at desc, id desc`.
  - `latest_weekly_brief()` / `list_weekly_briefs()` now order by `generated_at desc, id desc`.
- Re-verified post-edit:
  - `source .venv311/bin/activate && pytest tests/test_models.py tests/test_store.py -v` → `7 passed`.

## Follow-up fix (recommendation schema migration)

- Updated `src/mi_platform/store.py` with recommendation table migration logic in `initialize()`:
  - Added `_ensure_recommendations_table(connection)` helper.
  - Creates current schema when table is missing: `id text primary key, ticker text not null, payload text not null`.
  - Detects legacy `recommendations` schema without `id`, migrates rows from old `(ticker, payload)` rows into a new current-schema table, and replaces the old table.
  - Migration injects missing payload fields:
    - `id` as `rec-migrated-{ticker.lower()}`
    - `ticker` when missing
    - `best_counterargument` placeholder (`Legacy payloads do not include a best counterargument.`)
- `list_holdings()` now orders by `ticker asc` for deterministic listing.
- Added tests:
  - `test_store_migrates_legacy_recommendations_table` validates old-schema migration and retained recommendation fields with migrated ID.
  - `test_list_holdings_is_ordered_by_ticker` validates deterministic ticker ordering.
- Re-verified:
  - `source .venv311/bin/activate && pytest tests/test_store.py -v` → `5 passed`.
  - `source .venv311/bin/activate && pytest tests/test_models.py tests/test_store.py -v` → `9 passed`.

## Follow-up fix (legacy weekly brief migration mapping)

- Extended recommendation migration in `src/mi_platform/store.py` to rebuild recommendation IDs referenced by legacy briefs:
  - `_ensure_recommendations_table(connection)` now returns a `ticker -> migrated recommendation id` map while migrating old `(ticker, payload)` rows.
  - Added `_migrate_weekly_briefs_recommendation_ids(connection, ticker_to_recommendation_id)` called from `initialize()` to remap legacy `recommendation_ids` values like `["NVDA"]` to `["rec-migrated-nvda"]` after recommendation migration.
  - Existing non-matching `recommendation_ids` entries are preserved.
  - Clarified injected legacy `best_counterargument` text to:
    - `"Legacy recommendation did not include a best counterargument."`
- Added regression test `test_store_migrates_recommendation_ids_in_legacy_weekly_briefs` in `tests/test_store.py`:
  - creates an old `recommendations` table and old `weekly_briefs` payload with `recommendation_ids=["NVDA"]`,
  - calls `store.initialize()`,
  - verifies migrated recommendation id is `rec-migrated-nvda`,
  - verifies latest brief rewrites to `recommendation_ids == ["rec-migrated-nvda"]`.
- Re-verified:
  - `source .venv311/bin/activate && pytest tests/test_store.py -v` → `6 passed`.
  - `source .venv311/bin/activate && pytest tests/test_models.py tests/test_store.py -v` → `10 passed`.

## Follow-up fix (staged-upgrade legacy ID compatibility)

- Fixed a remaining migration gap in `src/mi_platform/store.py`:
  - `initialize()` now always builds a ticker-to-recommendation-id map from the current `recommendations` table, even after legacy migration has already been applied.
  - Added deterministic selection for multiple recommendations per ticker in `_build_ticker_recommendation_id_map()`:
    - chooses lexicographically smallest id, with `rec-migrated-` ids preferred first when present.
  - `initialize()` always calls `_migrate_weekly_briefs_recommendation_ids()` when the mapping is non-empty, so stale `recommendation_ids` from older briefs (e.g., `["NVDA"]`) are repaired in staged-upgrade cases.
- Added regression test `test_store_rewrites_recommendation_ids_from_current_schema_recommendations`:
  - creates a current-schema `recommendations` row (`rec-migrated-nvda` / `NVDA`),
  - creates a legacy weekly brief with `recommendation_ids=["NVDA"]`,
  - verifies post-`initialize()` brief contains `["rec-migrated-nvda"]`.
- Tightened deterministic holdings order test by asserting a sorted ticker expectation directly: `sorted(["MRVL","AAPL","NVDA"])`.
- Re-verified:
  - `source .venv311/bin/activate && pytest tests/test_store.py -v` → `7 passed`.
  - `source .venv311/bin/activate && pytest tests/test_models.py tests/test_store.py -v` → `11 passed`.

## Follow-up fix (ambiguous recommendation remap + holdings sort order)

- Updated `src/mi_platform/store.py` for safe remapping and deterministic holdings order:
  - `_build_ticker_recommendation_id_map()` now maps a ticker only when unambiguous:
    - if any `rec-migrated-*` id exists, it prefers the lexicographically smallest migrated id;
    - else only maps tickers with exactly one recommendation id;
    - otherwise leaves ticker unmapped so legacy `recommendation_ids` like `"NVDA"` are not silently rewritten.
  - `list_holdings()` now relies on a persisted `sort_order` and orders by `sort_order asc, ticker asc`.
  - Added holdings schema migration in `initialize()`:
    - `sort_order integer not null` is part of holdings schema;
    - `_ensure_holdings_table()` migrates old holdings tables missing `sort_order` by copying rows in current rowid order and assigning deterministic sort positions.
  - `save_holdings()` now stores `sort_order` using input order.
- Added regression tests in `tests/test_store.py`:
  - `test_store_does_not_remap_ambiguous_ticker_recommendation_ids` verifies two non-migrated NVDA recommendations leave `"NVDA"` unchanged in legacy brief IDs.
  - `test_list_holdings_is_ordered_by_ticker` validates seeded save/list preserves order `["MRVL","AAPL","NVDA"]`.
  - `test_list_holdings_preserves_save_order` validates saving `[MRVL, NVDA]` returns `["MRVL", "NVDA"]`.
- Updated `src/mi_platform/store.py`/task docs for holdings schema/order and removed stale rowid assumptions in:
  - `.superpowers/sdd/task-4-brief.md`
  - `docs/superpowers/plans/2026-06-26-market-intelligence-dashboard-implementation.md`
- Re-verified:
  - `source .venv311/bin/activate && pytest tests/test_store.py -v` → `9 passed`.
  - `source .venv311/bin/activate && pytest tests/test_models.py tests/test_store.py -v` → `13 passed`.

## Follow-up fix (holdings snapshot replacement)

- Updated `src/mi_platform/store.py` `save_holdings()` to replace the whole holdings snapshot on each call:
  - deletes all rows from `holdings` before inserting the provided list.
  - writes `sort_order` based on input sequence when inserting.
  - supports empty input by clearing all holdings.
- Added regression test `test_save_holdings_replaces_existing_snapshot`:
  - saves `[MRVL, NVDA]`, then saves `[AAPL]`,
  - verifies `list_holdings()` returns only `["AAPL"]`.
- Re-verified:
  - `source .venv311/bin/activate && pytest tests/test_store.py -v` → `10 passed`.
  - `source .venv311/bin/activate && pytest tests/test_models.py tests/test_store.py -v` → `14 passed`.
