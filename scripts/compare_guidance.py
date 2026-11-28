"""Twin against management guidance, three ways, on the same quarters.

    python scripts/compare_guidance.py specs/dal.yaml

1. Distribution vs point (the scorecard's comparison): twin CRPS against the guidance midpoint's absolute
   error. CRPS reduces to absolute error for a point forecast, so this is a fair proper-score comparison,
   but it does not say whose central estimate was closer.
2. Point vs point: twin median against guidance midpoint, absolute error.
3. Distribution vs distribution: guidance given an uncertainty band and a bias correction estimated only
   from its own earlier errors (quarters released before the forecast), scored by CRPS.

p-values: two-sided sign-flip permutation on per-quarter score differences (scripts/ablation.py).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.evaluation.backtest import TWIN, walk_forward  # noqa: E402
from engine.evaluation.metrics import crps_gaussian  # noqa: E402
from engine.spec import load_spec  # noqa: E402
from scripts.ablation import sign_flip_p  # noqa: E402
from scripts.make_twin import test_periods  # noqa: E402
from storage import db  # noqa: E402

MIN_PRIOR = 4  # guidance errors needed before a band and bias can be estimated


def compare(path: Path, conn) -> None:
    rspec = load_spec(path, ROOT / "templates")
    gt = db.load_ground_truth(conn, rspec.ticker)
    test, _ = test_periods(rspec, gt)
    card = walk_forward(rspec, db.load_observations(conn, [s.series for s in rspec.signals]), gt,
                        db.load_external(conn, rspec.ticker), test_periods=test, n_paths=2000)
    by = {(r.kpi, r.period, r.model): r for r in card.rows}
    print(f"## {rspec.ticker}")
    for kpi in rspec.kpis:
        quarters = sorted(p for (k, p, m) in by if k == kpi and m == "guidance" and (kpi, p, TWIN) in by)
        if not quarters:
            continue
        twin = [by[(kpi, p, TWIN)] for p in quarters]
        guid = [by[(kpi, p, "guidance")] for p in quarters]
        t_crps = np.array([r.crps for r in twin])
        g_abs = np.array([abs(g.point - g.actual) for g in guid])
        t_abs = np.array([abs(r.point - r.actual) for r in twin])
        print(f"\n{kpi}: {len(quarters)} guided quarters ({quarters[0]}..{quarters[-1]})")
        print(f"  1. twin CRPS vs guidance abs error: {t_crps.mean():.2f} vs {g_abs.mean():.2f}, "
              f"twin better {int(np.sum(t_crps < g_abs))}/{len(quarters)}, p {sign_flip_p(g_abs - t_crps):.3f}")
        print(f"  2. twin median vs guidance midpoint, abs error: {t_abs.mean():.2f} vs {g_abs.mean():.2f}, "
              f"twin closer {int(np.sum(t_abs < g_abs))}/{len(quarters)}, p {sign_flip_p(g_abs - t_abs):.3f}")
        # 3. Guidance with a band and bias from its own earlier errors, known before each forecast.
        rows = []
        for r, g in zip(twin, guid):
            prior = [g2.actual - g2.point for r2, g2 in zip(twin, guid) if by[(kpi, g2.period, TWIN)].as_of < r.as_of
                     and r2.period < r.period]
            if len(prior) < MIN_PRIOR:
                continue
            bias, sd = float(np.mean(prior)), float(np.std(prior, ddof=1))
            rows.append((r.crps, crps_gaussian(g.point + bias, sd, g.actual), abs(g.point + bias - g.actual), r.period))
        if rows:
            t, gb, gbabs, ps = map(np.array, zip(*rows))
            print(f"  3. twin CRPS vs bias-corrected guidance with band (from {MIN_PRIOR}+ prior errors): "
                  f"{t.mean():.2f} vs {gb.mean():.2f}, twin better {int(np.sum(t < gb))}/{len(rows)}, "
                  f"p {sign_flip_p(gb - t):.3f}  ({ps[0]}..{ps[-1]}; corrected midpoint abs error {gbabs.mean():.2f})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="+")
    args = ap.parse_args()
    conn = db.connect()
    for s in args.specs:
        compare(Path(s), conn)


if __name__ == "__main__":
    main()
