"""Forecasts are scored against the first-reported figure; fallback-dated releases are quarantined."""

from datetime import datetime, timezone

from adapters.edgar import release_time_known
from engine.estimation.calibration import first_by_period, latest_by_period
from engine.observation import GroundTruth


def gt(value, day, ref="SEC 0001-26-1 ex99.htm"):
    return GroundTruth("ZZZ", "2026Q3", "kpi", value, datetime(2026, 10, day, tzinfo=timezone.utc), ref, 0.99, False)


def test_first_reported_wins_over_restatement():
    rows = [gt(5.2, 30), gt(5.0, 20)]  # restated later to 5.2
    assert first_by_period(rows, "ZZZ", "kpi")["2026Q3"].value == 5.0
    assert latest_by_period(rows, "ZZZ", "kpi")["2026Q3"].value == 5.2  # training keeps the latest known


def test_release_time_known():
    assert release_time_known(gt(1, 1, "SEC XBRL accn:1 Revenues vs 1 released 8-K accn:2 | url"))
    assert not release_time_known(gt(1, 1, "SEC XBRL accn:1 Revenues vs 1 | url"))  # filing-date fallback
    assert release_time_known(gt(1, 1, "SEC 0001058090-26-000103 ex991.htm"))  # earnings release text
