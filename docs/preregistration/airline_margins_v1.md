# Pre-registration: airline operating margins against consensus (v1)

**Status: DRAFT, not sealed.** This file becomes binding once its SHA-256 hash is timestamped with
OpenTimestamps (`python scripts/ots.py stamp docs/preregistration/airline_margins_v1.md`). The seal must
happen before (a) any analyst consensus data for the four airlines below is downloaded or viewed and (b) the
first forward event, Delta's 2026Q4 release (expected about 2027-01-08). Target: sealed by 2026-12-28.

Drafted 2026-11-28. As of drafting, the project's database holds no consensus figures for DAL, UAL, AAL or LUV
(only Delta's own guidance), and no one working on the project has looked at consensus history for them.

## 1. Why this test

The ablation of 2026-11-28 (`docs/experiments.md`, section 4) found that the airline twins' sensors improve
operating-margin forecasts at DAL, UAL and AAL over the same twins without sensors, almost entirely through
the jet-fuel price, and hurt them at Southwest. Jet fuel is public and analysts model it. The open question is
whether the twin knows anything that consensus does not, and whether that is in the stock price.

## 2. Hypotheses

**H1, primary (information beyond consensus).** For DAL, UAL and AAL pooled, the twin's disagreement with
consensus predicts the consensus surprise:
`gap = twin median margin - consensus margin` and `surprise = reported margin - consensus margin`
(both basis-adjusted, section 4). Test: Spearman rank correlation of gap with surprise, one-sided
(greater than 0), permutation p-value from 100,000 shuffles of surprises within each airline.
**H1 holds if p < 0.05 on the historical sample.** This is the only primary test; everything else is secondary.

**H2, secondary (mechanism: fuel timing).** The part of the gap explained by the change in Gulf Coast jet
fuel between the consensus date and the decision time predicts the surprise. Measured by re-running the twin
with fuel observations cut off at the consensus date (all else equal) and correlating
`twin(decision time) - twin(fuel at consensus date)` with the surprise.

**H3, secondary (returns).** A larger signed gap predicts a larger airline-adjusted announcement return,
net of costs (section 5).

**Control.** Southwest (LUV) is scored by the same rules and reported separately. Expected in advance:
no information beyond consensus (its sensors hurt in the ablation). LUV is not in the H1 pool.

## 3. Frozen model

- Specs as of the commit that adds the sealed version of this file (with its `.ots`), by `spec_hash`
  (engine/spec.py):
  - DAL `specs/dal.yaml` `4a6ea686c50dfc0632155b4731e47a5bc068e774b0b67e54d0896c42bc8198cb`
  - UAL `specs/auto/ual.yaml` `c400fceb7c3534ac347da2ddd4eb8b0f49ee17ed2bf42d1665037de3d6f8875e`
  - AAL `specs/auto/aal.yaml` `5c4ebee9ea86e2e6bb3b34ddb4bd6fa104ad0be34df77758ecc7ab6c4d8c2372`
  - LUV `specs/auto/luv.yaml` `fe22e32136b45e50eee4255881b0af666344b549b40d3db1f2daebda16e13fc4`
- Engine, adapters and scripts as of the same commit. No retuning of specs, priors or signals for this test. A
  Southwest model with fuel hedging may be built later; it is a different model and is reported separately.
- Bug fixes that do not depend on outcomes (for example, scoring against first-reported values) are
  allowed; each is logged in section 8 with its date, and results are shown with and without it.

## 4. Definitions

- **KPI.** GAAP operating margin: `OperatingIncomeLoss` / total operating revenue, from XBRL, as in each spec.
- **Actual.** The first-reported value for the quarter, never a later restatement.
- **Release time.** The EDGAR acceptance time of the earnings 8-K. Events whose release time is only
  known from the 10-Q filing-date fallback are quarantined: excluded from all tests and listed.
- **Decision time.** The last regular-session close (16:00 New York) before the release. The twin uses only
  observations with `available_at` at or before it.
- **Consensus.** I/B/E/S (via WRDS, research use only) mean estimate for the fiscal quarter in the latest
  summary statistics computed before the decision time. Consensus margin = consensus operating income
  (EBIT) / consensus revenue (I/B/E/S measure `SAL`). The consensus date is that statistic's computation date.
- **Which operating-income measure.** I/B/E/S may carry more than one measure that means operating income or
  EBIT. The one used is decided before any estimate value is read: `scripts/wrds_airlines.py --list-measures`
  prints only measure codes, definitions and estimate counts; the measure defined as operating income or EBIT
  with the most quarterly estimates across the four airlines in the sample period is used for all of them.
- **Basis adjustment.** I/B/E/S operating income is on the analysts' ("street") basis, not GAAP. For each
  airline and quarter, `basis = mean(GAAP margin - I/B/E/S-basis actual margin)` over the 8 prior quarters
  reported before the decision time (at least 4 required, otherwise the event is excluded). Consensus margin
  is shifted by `basis` before computing gap and surprise.
- **Coverage gate.** If I/B/E/S lacks operating income or revenue consensus for an airline in more than a
  third of sample quarters, that airline is dropped from the historical test and reported as not testable.
  If fewer than 40 pooled events remain, H1 is not testable historically and is decided on forward events only.

## 5. Sample and returns

- **Historical.** Fiscal quarters 2017Q1-2026Q3, excluding 2020Q1-2022Q4 (the travel regime break the specs
  already exclude), all four airlines. About 27 quarters each.
- **Forward.** Every release from 2027-01-01 to 2027-07-31 (2026Q4, 2027Q1, 2027Q2; about 12 events
  including LUV). From 5 days before each expected release until the release, the daily job seals a fresh
  twin forecast (hashed and timestamped; `forecasts/decision_seals.yaml`). The forward forecast for an event is
  the latest seal made at or before the decision time. If none exists (the job did not run), the event is
  reported as missing, not replaced. Results are reported after each season, but no decision is taken before
  the end of July 2027.
- **Return window.** From the decision-time close to the first regular-session close after the release.
- **Abnormal return.** Stock return minus the equal-weighted return of the other three airlines in the
  same window. CRSP daily returns via WRDS (research use only).
- **Position rule (H3).** Long if basis-adjusted gap > 0, short if < 0, equal size per event.
  Costs: 10 basis points per side plus half the closing bid-ask spread (CRSP), on the stock and on the hedge.
- **Reported for H3:** mean and median net abnormal return per event, hit rate, worst event, share of total
  profit from the best event, and every result with each airline left out in turn.

## 6. Secondary accuracy comparisons (same events)

Absolute error of: twin median; consensus (basis-adjusted); consensus plus its trailing 8-quarter bias;
seasonal naive; the twin with no sensors. Distributional scores (CRPS) for the twin, and for consensus
with an uncertainty band estimated only from its own prior errors.

## 7. Decision rules

- **H1 holds and forward events agree in sign:** proceed to one paper-trading season, then small real money.
- **H1 holds, H3 flat:** evidence for a research product (better margin estimates), not a trading signal.
- **H1 fails:** stop the airline-alpha line. Publish the result. Narrower ideas (regional-carrier contracts,
  fuel hedging) are new hypotheses with their own pre-registration.
- Every event in the sample is published, including missing-data and low-conviction ones.

## 8. Deviations

Any change after sealing is listed here with date, reason, and whether it could depend on outcomes.

- (none)
