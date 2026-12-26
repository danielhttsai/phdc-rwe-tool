"""Tests for the SCCS method (sccs_gen / sccs_core / sccs_assumptions / sccs_ml)."""
from __future__ import annotations

import numpy as np

import sccs_gen
import sccs_core
import sccs_assumptions


def test_conditional_poisson_recovers_irr():
    df = sccs_gen.generate()
    r = sccs_core.full_sccs(df, true_irr=sccs_gen.TRUE_IRR)
    assert abs(r["irr"] - r["true_irr"]) < 0.3
    assert r["ci"][0] < r["true_irr"] < r["ci"][1]


def test_immune_to_timefixed_confounding():
    # SCCS line is flat across healthy-vaccinee strength; naive drifts away
    g = sccs_core._HV_GRID
    assert all(abs(s - g["true_irr"]) < 0.1 for s in g["sccs"])
    lo = sccs_core.sccs_interactive(0.0); hi = sccs_core.sccs_interactive(1.5)
    assert abs(hi["sccs"] - g["true_irr"]) < 0.1            # SCCS unmoved
    assert hi["naive"] < lo["naive"] - 1.0                  # naive dragged down by selection


def test_risk_window_is_small_slice():
    df = sccs_gen.generate()
    r = sccs_core.full_sccs(df)
    # the risk window is only a small fraction of each person's observation
    assert r["pt_risk"] < r["pt_base"]
    assert r["n_risk"] >= 50


def test_assumptions_shape():
    df = sccs_gen.generate()
    out = sccs_assumptions.run_dashboard(df)
    ids = [c["id"] for c in out["checks"]]
    assert ids == ["C1", "C2", "C3", "C4", "C5"]
    for c in out["checks"]:
        assert c["status"] in ("green", "amber", "red", "info")
        assert c["title"] and c["headline"] and c["plain"]
    c5 = [c for c in out["checks"] if c["id"] == "C5"][0]
    assert c5["status"] == "info"


def test_bilingual_interpretation_differs():
    df = sccs_gen.generate()
    zh = sccs_core.full_sccs(df, lang="zh")["interpretation"]
    en = sccs_core.full_sccs(df, lang="en")["interpretation"]
    assert zh != en and len(zh) > 20 and len(en) > 20


def test_ml_demo_real_sklearn_finds_subgroup():
    import sccs_ml
    m = sccs_ml.self_matched_demo()
    # the forest-flagged high-risk subgroup IRR is well above the pooled IRR and the rest
    assert m["irr_high"] > m["pooled_irr"] + 1.0
    assert m["irr_high"] > m["irr_low"] + 1.0
    assert m["auc_rf"] > 0.55
    assert len(m["importance"]) == 3


def test_sccs_exact_half_open_windows():
    import pandas as pd
    df = pd.DataFrame({"obs_start": [0], "obs_end": [365], "vacc_day": [100], "event_day": [101]})
    for days in (1, 28):
        risk, base, event = sccs_core._intervals(df, days)
        assert (risk[0], base[0], event[0]) == (days, 365-days, 1)
    df.loc[0, "event_day"] = 128
    assert sccs_core._intervals(df, 28)[2][0] == 1
    df.loc[0, "event_day"] = 129
    assert sccs_core._intervals(df, 28)[2][0] == 0


def test_sccs_conditional_not_pooled_and_nonestimable():
    import pandas as pd
    df = pd.DataFrame({"pid": [0, 1], "obs_start": [0, 0], "obs_end": [90, 600],
                       "vacc_day": [79, 199], "event_day": [80, 0]})
    result = sccs_core.full_sccs(df, risk_days=400)
    assert np.isclose(result["irr"], 2.0)
    assert np.isclose(result["information"], .32)
    df.loc[1, "event_day"] = 200
    result = sccs_core.full_sccs(df, risk_days=400)
    assert result["fit_status"] == "separation_high" and result["irr"] is None
    dashboard = sccs_assumptions.run_dashboard(df, risk_days=400)
    assert dashboard["checks"][-1]["status"] == "red"


def test_sccs_source_truth_and_diagnostic_window():
    import pandas as pd
    df = pd.DataFrame({"pid": range(5), "obs_start": [0]*5, "obs_end": [365]*5,
                       "v": [100]*5, "e": [101, 107, 108, 128, 129]})
    for days, expected in ((7, (2, 3)), (28, (4, 1))):
        mapped, n, truth, kind = sccs_core.prepare_request(df, days, "v", "e", built_in=False)
        result = sccs_core.full_sccs(mapped, n, truth)
        dash = sccs_assumptions.run_dashboard(mapped, risk_days=n)
        assert truth is None and kind == "upload"
        assert (result["n_risk"], result["n_base"]) == expected
        assert (dash["n_risk"], dash["n_base"], dash["risk_days"]) == (*expected, days)
    builtin = sccs_gen.generate()
    assert sccs_core.prepare_request(builtin, 7, "vacc_day", "event_day", True)[2] is None
    assert sccs_core.prepare_request(builtin, 28, "vacc_day", "event_day", True)[2] == 3


def test_ml_fixed_window_and_undefined_groups():
    import sccs_ml
    v = np.arange(-65, 431)
    expected = [sum(x+1 <= d <= x+56 for d in range(365)) for x in v]
    assert np.array_equal(sccs_ml._risk_person_time(v, 365, 56), expected)
    try:
        sccs_ml._fixed_person_time(np.array([30, 309]), 365, 56)
    except ValueError:
        pass
    else:
        raise AssertionError("Clipped window must fail the fixed-duration demo")
    for y in (np.array([0, 0]), np.array([1, 1])):
        g = sccs_ml._group_summary(np.array([True, True]), np.array([56, 56]), np.array([309, 309]), y)
        assert g["irr"] is None and g["n"] == 2
