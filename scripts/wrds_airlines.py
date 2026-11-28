"""Pull I/B/E/S consensus and CRSP returns for the pre-registered airline test (research use only).

    pip install wrds                                       # once; asks for your WRDS login on first connect
    python scripts/wrds_airlines.py --list-measures        # step 1: measure codes and counts only, no values
    python scripts/wrds_airlines.py --measures SAL,<code>  # step 2: the data, after the measure is chosen

Refuses to run unless docs/preregistration/airline_margins_v1.md is sealed (its .ots exists) and unchanged
since sealing: the pre-registration says no consensus data is downloaded before then.

WRDS data is licensed for academic research. Everything is written under CHUI_DATA_DIR/wrds/<date>/ (outside
the repository, never committed or published); only aggregate test results are published. Saved as pulled
(raw first), with the query text beside each file.

Table and column names follow WRDS's I/B/E/S and CRSP layouts as documented by WRDS; check them on the first
run (--list-measures fails fast if a name is wrong, before any estimate is read).
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adapters.http import data_root  # noqa: E402

PREREG = ROOT / "docs" / "preregistration" / "airline_margins_v1.md"
TICKERS = ("DAL", "UAL", "AAL", "LUV")  # official tickers; I/B/E/S has its own ticker codes
START, END = "2016-01-01", "2026-12-31"


def require_sealed() -> None:
    ots = PREREG.with_name(PREREG.name + ".ots")
    if not ots.exists():
        sys.exit(f"refusing: {PREREG.relative_to(ROOT)} is not sealed yet "
                 f"(run: python scripts/ots.py stamp {PREREG.relative_to(ROOT)})")
    digest = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    info = subprocess.run([sys.executable, str(ROOT / "scripts" / "ots.py"), "info", str(ots)],
                          capture_output=True, text=True)
    if digest not in (info.stdout + info.stderr):
        sys.exit("refusing: the pre-registration changed after it was sealed. Log the change in its section 8 "
                 "and seal a new version.")


def save(df, name: str, sql: str, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / f"{name}.csv", index=False)
    (out / f"{name}.sql").write_text(sql.strip() + "\n", encoding="utf-8")
    print(f"  {name}: {len(df)} rows -> {out / name}.csv")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list-measures", action="store_true")
    ap.add_argument("--measures", default=None, help="comma-separated I/B/E/S measure codes, e.g. SAL,<code>")
    args = ap.parse_args()
    require_sealed()
    import wrds  # noqa: PLC0415  (only needed once sealed)

    db = wrds.Connection()
    out = data_root() / "wrds" / date.today().isoformat()
    tick = {"tickers": TICKERS}

    sql = "SELECT DISTINCT ticker, oftic, cname, cusip FROM ibes.idsum WHERE oftic IN %(tickers)s"
    ids = db.raw_sql(sql, params=tick)
    save(ids, "ibes_ids", sql, out)
    codes = tuple(sorted(set(ids["ticker"])))

    if args.list_measures:
        sql = """SELECT measure, COUNT(*) AS n_estimates, COUNT(DISTINCT fpedats) AS n_quarters
                 FROM ibes.statsumu_xepsus
                 WHERE ticker IN %(codes)s AND fiscalp = 'QTR' AND fpedats BETWEEN %(start)s AND %(end)s
                 GROUP BY measure ORDER BY n_estimates DESC"""
        save(db.raw_sql(sql, params={"codes": codes, "start": START, "end": END}), "ibes_measure_counts", sql, out)
        print("Pick the operating-income measure by the rule in the pre-registration (section 4), then rerun with "
              "--measures SAL,<code>.")
        return
    if not args.measures:
        sys.exit("give --measures (after --list-measures)")
    measures = tuple(m.strip() for m in args.measures.split(","))

    q = {"codes": codes, "measures": measures, "start": START, "end": END}
    sql = """SELECT ticker, statpers, measure, fiscalp, fpi, fpedats, numest, meanest, medest, stdev
             FROM ibes.statsumu_xepsus
             WHERE ticker IN %(codes)s AND measure IN %(measures)s AND fiscalp = 'QTR'
               AND fpedats BETWEEN %(start)s AND %(end)s"""
    save(db.raw_sql(sql, params=q), "ibes_consensus", sql, out)  # monthly summary: robustness check only
    # Per-analyst estimates: the primary consensus is rebuilt from these as of each decision time
    # (pre-registration section 4). fpi 6-9 are the quarterly horizons.
    sql = """SELECT ticker, estimator, analys, measure, fpi, fpedats, value, anndats, anntims, actdats, revdats
             FROM ibes.det_xepsus
             WHERE ticker IN %(codes)s AND measure IN %(measures)s AND fpi IN ('6', '7', '8', '9')
               AND fpedats BETWEEN %(start)s AND %(end)s"""
    save(db.raw_sql(sql, params=q), "ibes_detail", sql, out)
    sql = """SELECT ticker, measure, pends, pdicity, anndats, anntims, value
             FROM ibes.actu_xepsus
             WHERE ticker IN %(codes)s AND measure IN %(measures)s AND pdicity = 'QTR'
               AND pends BETWEEN %(start)s AND %(end)s"""
    save(db.raw_sql(sql, params=q), "ibes_actuals", sql, out)

    sql = """SELECT DISTINCT permno, ticker, comnam, namedt, nameenddt FROM crsp.stocknames
             WHERE ticker IN %(tickers)s AND nameenddt >= %(start)s"""
    names = db.raw_sql(sql, params=tick | {"start": START})
    save(names, "crsp_names", sql, out)
    sql = """SELECT permno, date, ret, prc, bid, ask, vol FROM crsp.dsf
             WHERE permno IN %(permnos)s AND date BETWEEN %(start)s AND %(end)s"""
    save(db.raw_sql(sql, params={"permnos": tuple(int(p) for p in set(names["permno"])), "start": START, "end": END}),
         "crsp_daily", sql, out)
    sql = "SELECT date, vwretd FROM crsp.dsi WHERE date BETWEEN %(start)s AND %(end)s"
    save(db.raw_sql(sql, params={"start": START, "end": END}), "crsp_market", sql, out)


if __name__ == "__main__":
    main()
