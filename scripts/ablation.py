"""Do a twin's sensors earn their keep? Score the twin with and without them, quarter by quarter.

    python scripts/ablation.py specs/dal.yaml specs/auto/ual.yaml specs/auto/aal.yaml specs/auto/luv.yaml
    python scripts/ablation.py specs/cmg.yaml --json out.json

Variants, each scored by the same walk-forward as the portfolio scorecard (scripts/make_twin.py):
  full        the spec as written
  no_sensors  every signal removed: what is left is the KPI structure (lags, seasonal terms, anchors)
  -<series>   the spec minus one signal (leave one out)

For each KPI the report gives mean CRPS and MAE per variant, and for each variant against `full` the
paired CRPS skill (1 - CRPS_full / CRPS_variant on the same quarters: positive means the sensors help),
how many quarters the full twin scored better, and a two-sided sign-flip permutation p-value on the
per-quarter CRPS differences. Same seed for every variant, so simulation noise mostly cancels.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.evaluation.backtest import TWIN, walk_forward  # noqa: E402
from engine.spec import load_spec  # noqa: E402
from scripts.make_twin import SCORE_EXCLUDE, TEST_FROM  # noqa: E402
from storage import db  # noqa: E402

N_PATHS = 2000


def sign_flip_p(d: np.ndarray, draws: int = 200_000, seed: int = 0) -> float:
    """Two-sided p-value for mean(d) = 0 under random sign flips (exact when n <= 16)."""
    n, obs = len(d), abs(d.mean())
    if n == 0:
        return float("nan")
    if n <= 16:
        signs = ((np.arange(2**n)[:, None] >> np.arange(n)) & 1) * 2 - 1
    else:
        signs = np.random.default_rng(seed).choice([-1, 1], size=(draws, n))
    return float(np.mean(np.abs((signs * d).mean(axis=1)) >= obs - 1e-12))


def score_rows(rspec, obs, gt, ext, test) -> dict[tuple[str, str], dict]:
    """(kpi, model) -> {period: (crps, abs error)} for the twin and each baseline."""
    card = walk_forward(rspec, obs, gt, ext, test_periods=test, n_paths=N_PATHS)
    out: dict[tuple[str, str], dict] = {}
    for r in card.rows:
        out.setdefault((r.kpi, r.model), {})[r.period] = (r.crps, abs(r.point - r.actual))
    return out


def ablate(path: Path, conn) -> dict:
    rspec = load_spec(path, ROOT / "templates")
    obs = db.load_observations(conn, [s.series for s in rspec.signals])
    gt = db.load_ground_truth(conn, rspec.ticker)
    ext = db.load_external(conn, rspec.ticker)
    skip = SCORE_EXCLUDE | rspec.excluded_periods
    test = [p for p in sorted({g.period for g in gt}) if p >= TEST_FROM and p not in skip]

    variants = {"full": rspec, "no_sensors": dataclasses.replace(rspec, signals=[])}
    for s in rspec.signals:
        variants[f"-{s.series}"] = dataclasses.replace(rspec, signals=[x for x in rspec.signals if x is not s])
    scored = {name: score_rows(v, obs, gt, ext, test) for name, v in variants.items()}
    baselines = sorted({m for (k, m) in scored["full"] if m != TWIN})

    report = {"ticker": rspec.ticker, "spec": str(path), "test_quarters": len(test), "kpis": {}}
    for kpi in rspec.kpis:
        full = scored["full"].get((kpi, TWIN))
        if not full:
            continue
        rows = {}
        for name in list(variants) + baselines:
            other = scored[name].get((kpi, TWIN)) if name in variants else scored["full"].get((kpi, name))
            if not other:
                continue
            common = sorted(set(full) & set(other))
            f = np.array([full[p][0] for p in common])
            o = np.array([other[p][0] for p in common])
            rows[name] = {
                "n": len(common),
                "crps": float(o.mean()),
                "mae": float(np.mean([other[p][1] for p in common])),
                "skill_of_full": None if name == "full" or o.sum() == 0 else float(1 - f.sum() / o.sum()),
                "full_better": None if name == "full" else int(np.sum(f < o - 1e-12)),
                "p": None if name == "full" else sign_flip_p(o - f),
            }
        report["kpis"][kpi] = rows
    return report


def fmt(v, spec):
    return "-" if v is None else format(v, spec)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    conn = db.connect()
    reports = []
    for s in args.specs:
        rep = ablate(Path(s), conn)
        reports.append(rep)
        print(f"\n## {rep['ticker']} ({rep['test_quarters']} test quarters)")
        for kpi, rows in rep["kpis"].items():
            print(f"\n{kpi}\n  {'variant':40s} {'n':>3s} {'CRPS':>6s} {'MAE':>6s} {'full skill':>10s} {'full wins':>9s} {'p':>6s}")
            for name, r in rows.items():
                wins = "-" if r["full_better"] is None else f"{r['full_better']}/{r['n']}"
                print(f"  {name:40s} {r['n']:3d} {r['crps']:6.2f} {r['mae']:6.2f} {fmt(r['skill_of_full'], '+.2f'):>10s} "
                      f"{wins:>9s} {fmt(r['p'], '.3f'):>6s}")
    if args.json:
        Path(args.json).write_text(json.dumps(reports, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
