# Market Intelligence Dashboard Design

Date: 2026-06-26
Status: Approved for implementation planning

## Objective

Build a local market intelligence dashboard that helps the user grow personal wealth through medium- and short-term investing decisions. The system should reduce impulsive, news-driven mistakes while preserving the user's preference for aggressive growth, AI, technology, and emerging-theme investments.

The first version focuses on a weekly decision brief with suggested allocation moves, conviction ranks, source citations, and adversarial analysis. It is decision support only: the user makes all final buy, sell, and allocation decisions.

## User Profile And Constraints

- Original rough estimate: current investable assets are roughly `$16k` in stocks and about `$3k` liquid cash; expected incoming capital about `$20k`.
- Screenshot-seeded source-of-truth baseline:
  - Visible holdings current value (all captured rows): `$13,073.27`.
  - Money market cash: `$3,006.53`.
  - Total screenshot account value (holdings + cash): `$16,079.80`.
  - Incoming capital expectation: about `$20,000`.
- Portfolio row weights in the screenshot currently sum to `81.76%`, which is approximately consistent with the cash row around `18.70%` when recomputed from the visible total (`16,079.80`).
- The user often buys based on articles, Hacker News, product interest, or general belief in a company or theme.
- The user does little fundamental research today and wants the platform to add that missing discipline.
- The user is comfortable with aggressive investing and concentration, but does not want obviously weak or poorly researched trades.
- The system should require minimal ongoing work from the user.
- V1 should use free or low-cost data sources first.
- The platform should be backend-first, with durable data contracts and reproducible brief artifacts.

## Initial Portfolio Seed

Seed the portfolio manually from the supplied screenshots. Values are approximate and intended for allocation intelligence, not brokerage-grade accounting.

Cash:

- Money market cash: about `$3,006.53`
- Incoming capital: about `$20,000`

Holdings:

- `MRVL` - Marvell Technology
- `ALAB` - Astera Labs
- `NVDA` - Nvidia
- `SERV` - Serve Robotics
- `NBIS` - Nebius Group
- `NU` - Nu Holdings
- `MU` - Micron Technology
- `SPCX` - SPAC and New Issue ETF
- `LLY` - Eli Lilly
- `AVGO` - Broadcom
- `GOOGL` - Alphabet
- `RDDT` - Reddit
- `META` - Meta Platforms
- `VGT` - Vanguard Information Technology ETF
- `RKLB` - Rocket Lab
- `IONQ` - IonQ
- `ASTS` - AST SpaceMobile
- `CRM` - Salesforce
- `AXON` - Axon Enterprise
- `AMZN` - Amazon
- `OKLO` - Oklo
- `CRWV` - CoreWeave
- `SPY` - SPDR S&P 500 ETF
- `SPOT` - Spotify
- `SFM` - Sprouts Farmers Market
- `VCX` - Fundrise Innovation Fund

The imported positions should include ticker, company name, shares if visible, current value if visible, portfolio weight if visible, average cost if visible, unrealized gain/loss if visible, and tags such as `ai`, `semis`, `space`, `robotics`, `fintech`, `mega-cap`, `software`, `biotech`, `consumer`, `etf`, or `speculative`.

## V1 Product Shape

V1 is a backend-first local web dashboard. It should open to the latest brief and require very little user interaction.

The primary workflow is:

1. User opens the dashboard.
2. User clicks `Generate Brief`.
3. Backend snapshots portfolio and cash.
4. Backend collects free/low-cost signals.
5. Backend scores candidates.
6. Backend runs an adversarial AI committee.
7. Backend produces suggested allocation moves and conviction ranks.
8. Dashboard renders the latest brief with compact recommendations and expandable evidence.

Manual generation comes first. The backend data model should allow a scheduler to run the same pipeline later without changing the brief format.

## Architecture

### Portfolio Store

The portfolio store owns user-entered holdings, cash, incoming capital, rough cost/current value, tags, thesis notes, and data freshness. It must tolerate imperfect data and should flag stale or missing fields instead of failing a run.

### Research Pipeline

The research pipeline gathers public and low-cost signals for current holdings, adjacent themes, and a small outside-radar discovery set. It stores source items before AI analysis so every brief can be inspected and reproduced.

### Scoring Engine

The scoring engine computes rule-based scores before the AI committee runs. Scores provide rails for the model and reduce pure-vibes recommendations.

Scoring dimensions:

- Medium-term thesis quality
- Short-term momentum and timing
- Catalyst strength
- Source quality
- Novelty
- Valuation sanity
- Portfolio fit
- Concentration risk
- Speculative risk
- Missing evidence penalty

### Committee Engine

The committee engine runs multiple structured analyst roles over each important holding and candidate idea:

- Bull analyst: strongest add/hold case.
- Bear analyst: strongest critique, including valuation, crowding, fragility, and timing.
- Portfolio allocator: sizing, concentration, correlation, cash deployment, and trim/sell implications.
- Final chair: reconciles the debate into action, conviction, suggested allocation, and evidence gaps.

The committee output must be structured JSON-compatible data, not only prose.

### Dashboard And API

The dashboard is a view over backend artifacts. It should not own the investment logic. It should read current portfolio state, brief history, source items, committee reviews, and recommendations through local API endpoints or file-backed loaders.

## Data Model

### Holding

Fields:

- `ticker`
- `company_name`
- `asset_type`
- `shares`
- `current_value`
- `portfolio_weight`
- `avg_cost`
- `unrealized_gain_loss`
- `tags`
- `thesis_notes`
- `data_source`
- `updated_at`

### Capital Plan

Fields:

- `cash_available`
- `incoming_capital`
- `deployable_total`
- `reserved_cash`
- `max_single_position_weight`
- `max_speculative_position_weight`
- `created_at`
- `updated_at`

Initial guardrails:

- Aggressive but bounded.
- Max single stock target around 15-20% of investable assets.
- Max speculative single-name target around 5-8% unless explicitly overridden by the user.
- Staged entries preferred for volatile names or uncertain timing.

### Source Item

Fields:

- `id`
- `url`
- `title`
- `publisher`
- `author`
- `published_at`
- `retrieved_at`
- `tickers`
- `themes`
- `source_type`
- `credibility_score`
- `novelty_score`
- `raw_excerpt`
- `summary`
- `relevance_reason`

### Candidate Idea

Fields:

- `ticker`
- `company_name`
- `origin`
- `themes`
- `related_holdings`
- `source_item_ids`
- `freshness_score`
- `initial_score`
- `status`

Origins:

- `portfolio`
- `adjacent_theme`
- `outside_radar`

### Committee Review

Fields:

- `candidate_id`
- `bull_case`
- `bear_case`
- `allocator_view`
- `final_chair_view`
- `evidence_source_ids`
- `missing_evidence`
- `confidence`
- `created_at`

### Recommendation

Fields:

- `ticker`
- `action`
- `conviction`
- `current_weight`
- `target_weight`
- `suggested_dollar_move`
- `staged_entry_plan`
- `main_reason`
- `main_risk`
- `catalyst_window`
- `source_item_ids`
- `committee_review_id`

Supported actions:

- `buy`
- `add`
- `hold`
- `trim`
- `sell`
- `watch`
- `avoid`

### Weekly Brief

Fields:

- `id`
- `generated_at`
- `portfolio_snapshot`
- `capital_plan_snapshot`
- `source_item_ids`
- `candidate_ids`
- `committee_review_ids`
- `recommendation_ids`
- `summary`
- `status`

## Source Strategy

Start with free and low-cost sources. Paid feeds can be added later through the same source item interface.

Initial source categories:

- Public market data for prices, relative movement, and basic valuation.
- Company investor relations pages.
- SEC filings and press releases.
- Earnings dates and public earnings material where available.
- News/RSS/search results for holdings and themes.
- Hacker News and selected technical/product communities.
- Reddit or public investing/community sources where quality can be filtered.
- Founder/operator blogs and product launch feeds.
- IPO and new-issue calendars.

The source system should prefer traceability over breadth in v1. A smaller number of well-linked sources is better than a large opaque summary.

## Candidate Universe

Use a curated core plus outside radar:

- Current portfolio holdings always included for monitoring.
- Adjacent themes include AI infrastructure, semiconductors, robotics, space, nuclear/energy, fintech, software, biotech/pharma, and major platform companies.
- Outside radar includes a small weekly set of IPOs, unusual momentum names, undercovered companies, or companies gaining attention in technical/operator communities.

The brief should avoid flooding the user. A typical run should produce:

- 5-10 portfolio recommendations or status changes.
- 3-6 deploy/trim/sell decisions worth considering.
- 3-5 watchlist or outside-radar ideas.

## Recommendation Philosophy

The system should optimize for a blended horizon:

- Medium-term thesis is primary: 3-12 month catalysts, business momentum, product cycles, estimate revisions, and valuation sanity.
- Short-term timing is secondary: 2-8 week momentum, news flow, entry risk, earnings timing, and catalyst proximity.

The output should be direct enough to be useful:

- Suggested allocation moves are allowed.
- Trim and sell recommendations are allowed.
- Conviction ranks are required.
- Recommendations must cite evidence and include the best counterargument.
- The system should explicitly say when it lacks enough evidence.

## Dashboard UX

The dashboard should be digestible and require minimal work from the user.

Home screen:

- Opens to the latest brief.
- Shows one primary `Generate Brief` action.
- Leads with `What should I do with my money this week?`
- Groups recommendations into `Deploy New Cash`, `Trim / Sell Candidates`, `Hold / Add Candidates`, and `Watchlist`.

Recommendation cards:

- Action
- Ticker
- Conviction
- Suggested dollar move
- Why now
- Main risk
- Source count

Expanded card details:

- Bull case
- Bear case
- Allocator view
- Final chair rationale
- Cited sources
- Missing evidence
- Catalyst warnings
- Staged entry plan

Secondary screens:

- Portfolio editor for manual updates.
- Brief history.
- Source library.
- Candidate/watchlist view.

The UI should keep deep research available but tucked behind expansion. The normal weekly read should take 5-10 minutes.

## Error Handling And Data Freshness

- Missing optional holding fields should degrade gracefully.
- Failed source connectors should be recorded with an error state and should not fail the entire brief.
- The dashboard should identify stale portfolio data and ask for refresh only when needed.
- The committee should not cite sources that were not stored as source items.
- Recommendations with weak evidence should be marked as lower confidence or watch-only.

## Testing And Verification

Backend verification should focus on:

- Portfolio seed loads correctly.
- Capital plan computes deployable cash correctly.
- Guardrails cap suggested allocations.
- Source items retain citation metadata.
- Candidate filtering limits noise.
- Committee outputs conform to the structured schema.
- Recommendation actions are valid.
- Brief generation persists durable artifacts.
- Dashboard can render the latest brief and historical brief data.

Because this is investment decision support, tests should especially cover the allocation guardrails and evidence traceability.

## Out Of Scope For V1

- Brokerage authentication.
- Trade execution.
- Daily alerting.
- Tax-lot optimization.
- Wash-sale logic.
- Full portfolio accounting.
- Paid market data subscriptions.
- Mobile push notifications.
- Fully autonomous buy/sell decisions.
- Legal or regulated financial-advisor workflow.

## Success Criteria

V1 is successful if:

- The user can open a local dashboard and generate a weekly brief.
- The brief is readable in 5-10 minutes.
- The brief recommends concrete allocation moves with conviction ranks.
- The system can recommend buys, adds, holds, trims, sells, watches, and avoids.
- Each recommendation has at least one cited source or clearly states that evidence is missing.
- The committee includes both bullish and bearish reasoning.
- The allocator respects aggressive but bounded guardrails.
- Brief artifacts are saved durably and can be inspected later.
- The user only needs to update holdings manually when they materially change.
