# Experiments

Signals and model changes that were tested and the result, including ones that did not help. A signal joins a
spec only if it improves the walk-forward backtest. Every experiment can be rerun from its script.

## 1. Hiring difficulty from JOLTS (2026-10-07): not adopted

**Question (office hours, Oct 6):** which public data best proxies hiring difficulty in the target sector?

**Setup.** The labor state is read only from average hourly earnings (BLS CES), which measure the price of
labor, not how hard it is to hire. We tested the standard hiring-difficulty measures from the BLS Job Openings
and Labor Turnover Survey (monthly, via FRED), one industry per twin:

| Twin | Quits rate | Job openings rate |
|---|---|---|
| CMG | `JTS7200QUR` (accommodation and food services) | `JTS7200JOR` |
| DAL | `JTU480099QUR` (transportation, warehousing, utilities; not seasonally adjusted) | `JTU480099JOR` |

Each series feeds the labor state with sign +1 (a tighter market means more labor pressure), confidence 0.4,
a 60-day half-life, and a year-over-year difference, which also removes the seasonality of the unadjusted
series. Walk-forward from 2017Q1 with the scorecard's exclusions (CMG 2020Q1–2021Q4, DAL 2020Q1–2022Q4).
Script: `scripts/experiments/jolts_labor.py`.

**Result.** Labor feeds only the margin KPIs, so revenue, comps and transactions are unchanged.

| KPI | Measure | Wages only | + quits | + openings | + both |
|---|---|---|---|---|---|
| CMG restaurant-level margin (30 q) | MAE | 1.77 | 1.73 | 1.79 | 1.76 |
| | CRPS skill vs last quarter | −0.09 | −0.10 | −0.08 | −0.10 |
| DAL operating margin (26 q) | MAE | **2.43** | 2.49 | 2.58 | 2.61 |
| | CRPS skill vs last quarter | **+0.36** | +0.36 | +0.35 | +0.35 |

**Reading.** No variant helps beyond noise, and DAL gets slightly worse. Three likely reasons:

1. Industry-wide hiring conditions are not company-specific. Chipotle and Delta manage labor cost through
   staffing and contracts that an industry quits rate does not see.
2. JOLTS moves with wage growth, which the state already uses, so it adds little new information.
3. With 26–30 scored quarters, a weak extra signal mostly adds estimation noise. This is the
   few-observations problem raised in office hours, and why the model stays simple.

**Decision.** JOLTS is not added to any spec. The better candidates are company-level postings data:
- Chipotle's own careers sitemap is already a low-confidence labor signal.
- Indeed Hiring Lab's public postings index by occupation is too short for a quarterly backtest: it starts
  in 2020, and COVID quarters are excluded.

## 2. LLM onboarding v1 (2026-10-18): adopted for coverage, not for accuracy

**Question.** Does an LLM reading the 10-K build a better twin than the rules-only factory?

**Setup.** `onboarding/llm.py` with prompt `prompts/onboard_spec_v1.md`, model `claude-sonnet-5-5`. The model
reads the latest 10-K and proposes a pack, extra driver series, extra XBRL KPIs, edge priors and operating
metrics, each with a quote from the filing. Code drops anything whose quote is not in the 10-K, whose series
cannot be fetched, whose XBRL concept lacks 16 quarters of history or is no longer reported, or whose state or KPI
is unknown. We ran it on four tickers that already have rules-only twins, one per industry, and rescored the
rules-only specs on the same day's data. Walk-forward from 2017Q1 with the scorecard's exclusions. Rerun with
`python scripts/make_twin.py UAL MAR SBUX TGT --llm --out specs/experiments/llm --scorecard docs/llm_onboarding_scorecard.md`.

**Result on the KPIs both versions share** (CRPS skill vs last quarter; positive is better):

| Twin | Revenue growth, rules | Revenue growth, + LLM | Op margin, rules | Op margin, + LLM |
|---|---|---|---|---|
| UAL (26 q) | +0.45 | +0.44 | +0.52 | +0.53 |
| MAR (26 q) | −0.07 | **−0.13** | +0.20 | +0.20 |
| SBUX (26/29 q) | +0.06 | +0.06 | +0.55 | **+0.58** (MAE 2.00 → 1.78) |
| TGT (31 q) | +0.02 | +0.02 | +0.01 | +0.01 |

**New KPIs the LLM added** (skill vs last quarter): UAL fuel share of revenue +0.37 and labor share +0.32;
TGT SG&A ratio +0.36 and cost-of-sales ratio +0.21; SBUX store operating expense −0.23 and product and
distribution cost −3.62 (MAE 4.34 against 0.62 for "last quarter", 21 quarters). All numbers in this section were
rescored 2026-10-19 after the release-timing fix (`provenance.md`); the shared-KPI cells moved by at most 0.06
and the reading below is unchanged.

**Reading.**
1. On the default KPIs the LLM changes almost nothing: its edge priors mostly confirm the pack defaults, and
   its extra drivers are weak signals. MAR revenue got slightly worse. We do not claim an accuracy gain.
2. Its value is coverage. It onboards companies no pack covers (Carnival, SIC 4400, has no pack; the model chose
   `hotels` and added airfares and jet fuel, with quotes), and it finds company-relevant KPIs that the
   twin forecasts better than naive (UAL, TGT).
3. It still needs review. On SBUX it listed two fallback concepts of different scope for one KPI, and one new
   KPI forecasts far worse than naive. New KPIs are therefore kept out of the portfolio scorecard until a person
   has checked them; `<ticker>.onboarding.json` lists every proposal, its quote and why rejected ones were dropped.
4. Hindsight: the model reads today's 10-K, and the backtest scores the resulting structure on earlier quarters,
   the same caveat as the pack choice. Its instructions forbid using known outcomes, but that cannot be verified.

**Decision.** Adopted as `make_twin.py --llm` for new tickers. Specs in `specs/experiments/llm/` stay out of the
portfolio. Carnival (`specs/auto/ccl.yaml`) is the first LLM-onboarded twin.

## 3. Publisher sources instead of FRED, stage 1 (2026-11-28): adopted

**Why.** FRED's terms forbid storing its content, which the raw-first rule requires, and using it to train ML
systems. The publishers' data is public domain. Stage 1 moves the nine series that BLS and EIA publish directly
(`adapters/series_moves.yaml`); Census (stage 2) and FHFA in place of Case-Shiller (stage 3) follow.

**Parity.** Every common period matched within 0.1%: exactly for all BLS series, 99.9% of days for WTI (one
day differs: FRED 101.91, EIA 96.34 on 2026-10-14). EIA lacks 8 trading days that FRED has. BLS, like FRED,
has no October 2025 CPI or average prices (not published during the shutdown).

**Backtest, all 18 twins, same data and seeds, before and after the rename.** 27 of 40 KPIs beat "last quarter"
before and after; mean 80%-interval coverage 0.858 both times. 21 KPIs moved, none by more than 0.025
MAE. The largest: DAL operating margin 2.36 → 2.39 (worse), MCD operating margin 3.50 → 3.48, HLT operating
margin 2.16 → 2.14 (better). The differences come from BLS monthly data being dated 40 days after month
end instead of FRED's 45, and from the few days where EIA and FRED differ. CMG did not change at all: its forecast dates do not fall in those five days.

**Decision.** Adopted. The daily job fetches the nine series from BLS (one batched query a day) and EIA (one
request per series). Old FRED rows stay in the database; specs no longer use them.

## 4. Do the airline sensors earn their keep? Ablation (2026-11-28)

**Question** (raised by an outside review). United's twin gives substantial prior weight to last year's margin.
Is its advantage over naive forecasts the sensors, or just its lag and seasonal structure?

**Method.** `scripts/ablation.py` scores each airline twin three ways with the portfolio scorecard's
walk-forward (same test quarters, same exclusions, 2,000 paths, same seed): the spec as written, the spec with
every signal removed (only the KPI structure is left), and the spec minus one signal at a time. Skill =
1 - CRPS(full) / CRPS(variant) on the same quarters; positive means the removed sensors helped. p is a
two-sided sign-flip permutation test on per-quarter CRPS differences. 27 test quarters (21 for DAL adjusted
revenue).

| Twin | Op margin: sensors' skill (p), quarters full better | Op margin CRPS: full / no sensors / seasonal | Revenue: sensors' skill (p) |
|---|---|---|---|
| UAL | +0.21 (0.001), 20/27 | 1.59 / 2.00 / 2.15 | +0.07 (0.024) |
| DAL | +0.17 (0.001), 23/27 | 2.34 / 2.82 / 2.31 | +0.08 (0.17); adjusted +0.02 (0.29) |
| AAL | +0.13 (0.052), 19/27 | 2.00 / 2.31 / 3.07 | +0.07 (0.048) |
| LUV | -0.11 (0.28), 14/27 | 3.02 / 2.71 / 2.17 | +0.03 (0.45) |

**By sensor (leave one out).** Jet fuel carries the margin result: DAL +0.14 (p 0.001), UAL +0.15 (0.046),
AAL +0.10 (0.17). Airfare CPI helps revenue a little: AAL +0.09 (0.006), UAL +0.05 (0.07). Airline wages help
DAL and UAL margins slightly and hurt Southwest's (-0.09, p 0.03). TSA throughput is detectable but tiny
(about +0.01): it is one national series, the same for every airline. News tone (GDELT) and Wikipedia
pageviews contribute about zero everywhere.

**Reading.**
1. United's margin advantage is not its structure: structure alone (2.00) is about as good as a seasonal
   forecast (2.15); the sensors bring it to 1.59.
2. The sensor that works is jet fuel, a public market price that analysts already model, and airlines guide
   fuel cost per gallon. Beating naive forecasts with it says little about beating consensus. What remains
   testable is timing: fuel's move after analysts last revised. That is the hypothesis pre-registered in
   `docs/preregistration/airline_margins_v1.md`.
3. Southwest's sensors hurt. The generic airline pack treats fuel and wages alike for every carrier;
   Southwest has historically hedged more fuel than its peers. Company economics belong in the spec. Not
   changed before the pre-registered test, so that test stays clean.
4. About 60 comparisons are reported here; a few p-values under 0.05 are expected by chance. The results to
   rely on are DAL and UAL margins (p 0.001) and fuel at DAL.
5. GDELT's daily rate-limit failures cost no measurable accuracy for these four twins.

**Decision.** Keep the airline sensors. Narrow the next study to fuel-driven operating margin against
consensus. Fixing GDELT moves down the list.
