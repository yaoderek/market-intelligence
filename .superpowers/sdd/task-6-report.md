# Task 6 Report: Scoring And Allocation Guardrails

- Added `tests/test_scoring.py` with the brief’s TDD tests:
  - `test_score_penalizes_missing_sources`
  - `test_recommendation_respects_speculative_cap`
  - `test_recommendation_can_add_high_quality_core_holding`
- Added `src/mi_platform/scoring.py` implementing:
  - `score_candidate(...) -> ScoreBreakdown` with source-weighted quality/novelty, thesis/timing/catalyst/valuation/profile scoring, and clamp behavior.
  - `recommend_action(...) -> Recommendation` with speculative-cap/quality-based action gating and suggested dollar move.
- Preserved current model contracts from `mi_platform.models`:
  - `CandidateIdea`, `Holding`, `CapitalPlan`, `SourceItem`, `Recommendation`, `ScoreBreakdown`, `SourceType`, `Action`.
- Aligned the recommendation id to be review-run-specific and non-ticker-only by using:
  - `id=f"rec-{committee_review_id}-{candidate.id.lower()}"`
- Focused verification sequence:
  - Initial `pytest tests/test_scoring.py -v` failed with expected `ModuleNotFoundError: No module named 'mi_platform.scoring'`.
  - Final focused run: `pytest tests/test_scoring.py -v` → `3 passed`.
  - Full regression run: `pytest -q` → `26 passed`.
- Self-review notes:
  - `scoring.py` is isolated and does not alter prior task implementations.
  - No secret material or credentials were added or touched.
  - `_clamp`, scoring constants, and action logic match the brief intent with small adjustment for unique recommendation IDs and existing recommendation schema.

## Fixup Pass: Watch Guardrails And Evidence Narratives

- Implemented `recommend_action(..., sources: list[SourceItem], ...)` and updated tests/call sites to pass the evidence set into recommendation generation.
- Added explicit WATCH handling for thin evidence:
  - Triggers when fewer than 2 matching sources, low source quality, or strong missing-evidence penalty.
  - WATCH preserves current allocation, sets suggested dollar move to `0.0`, and uses staged text directing additional evidence gathering.
- Improved recommendation narratives to surface evidence:
  - `main_reason` now includes concise evidence snippets (`source_type`, `publisher`, `title`).
  - `best_counterargument` now includes weak-score dimensions and explicitly flags weak evidence when applicable.
- Added regression coverage for:
  - `test_recommendation_returns_watch_when_evidence_is_thin`
  - `test_recommendation_surfaces_source_titles_and_publishers`
  - `test_recommendation_handles_missing_holding_weight`
- Updated documentation snippets to match the new signature:
  - `.superpowers/sdd/task-6-brief.md`
  - `docs/superpowers/plans/2026-06-26-market-intelligence-dashboard-implementation.md`
- Updated verification:
  - `pytest tests/test_scoring.py -v` → `6 passed`
  - `pytest tests -v` → `29 passed`

## Fixup Pass: Overweight Trim Priority / Non-Held SELL Guard

- Corrected decision ordering in `recommend_action(...)`:
  - Compute `current_weight` and `cap` first.
  - If `current_weight > cap`, return `Action.TRIM` to `target_weight=cap` (even when evidence is thin), staged plan now says to trim to guardrail and wait for evidence before adding.
  - Prevent `Action.SELL` when there is no holding by routing non-held poor-score candidates to `Action.AVOID`/`Action.WATCH`.
- Hardened evidence tests:
  - `test_recommendation_returns_watch_when_evidence_is_thin` now uses a one-source (thin-evidence but non-poor) candidate so the expected action is `WATCH`.
  - `test_recommendation_does_not_sell_non_held_poor_candidate` now ensures a genuinely poor score (`themes=[]`) and verifies `Action.AVOID`.
- Updated `tests/test_scoring.py`, `src/mi_platform/scoring.py`.
- Verification in this pass:
  - `pytest tests/test_scoring.py -v` → `8 passed`
  - `pytest tests -v` → `31 passed`

## Fixup Pass: Action-Aligned Evidence Narrative And Holding-Tag Cap Classification

- Prevented evidence wording from hardcoding WATCH:
  - Introduced action-aware narrative text in `recommend_action(...)` so thin-evidence language matches the chosen action (`WATCH`, `TRIM`, `SELL`, `AVOID`, etc.) and never says “recommending WATCH” for non-watch actions.
- Updated cap classification inputs in `recommend_action(...)` to use `set(candidate.themes) | set(holding.tags if holding else [])`, ensuring speculative holdings can still hit the 8% cap when candidate themes are sparse.
- Added/updated tests:
  - `test_recommendation_trims_overweight_when_evidence_is_thin` now asserts trim wording references trim/guardrail and does not contain “recommending WATCH”.
  - `test_recommendation_trims_speculative_overweight_using_holding_tags` verifies a speculative holding with empty candidate themes still trims to 8.0%.
- Verification in this pass:
  - `pytest tests/test_scoring.py -v` → `9 passed`
  - `pytest tests -v` → `32 passed`
