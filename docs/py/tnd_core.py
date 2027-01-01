"""Test-Negative Design (TND) core — pure numpy.

Descriptive 1 − OR among tested positive cases and negative controls.
Negative tests do not establish another pathogen. A causal VE interpretation
requires appropriate eligibility, control illness, testing and confounding
assumptions; conditioning on testing alone is insufficient (Jackson & Nelson
2013; Sullivan et al. 2016). Synthetic teaching data only.
"""
from __future__ import annotations

import numpy as np

from i18n import t


def _logit_fit(X, y, iters=40):
    beta = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-(X @ beta)))
        W = p * (1 - p) + 1e-9
        H = (X * W[:, None]).T @ X + 1e-8 * np.eye(X.shape[1])
        step = np.linalg.solve(H, X.T @ (y - p))
        beta = beta + step
        if np.max(np.abs(step)) < 1e-9:
            break
    return beta


class TndInputError(ValueError):
    """Inputs cannot identify the requested descriptive 2×2 contrast."""


def _column(df, key, lang):
    try:
        v = np.asarray(df[key])
    except (KeyError, TypeError, ValueError, OverflowError):
        raise TndInputError(t(lang, f"需要欄位 {key}。", f"Column {key} is required.")) from None
    if v.ndim != 1:
        raise TndInputError(t(lang, f"欄位 {key} 必須為單一向量。", f"Column {key} must be a single vector."))
    return v


def _binary(v, key, lang):
    try:
        if np.iscomplexobj(v):
            raise ValueError("complex value")
        x = np.asarray(v, float)
    except (TypeError, ValueError, OverflowError):
        raise TndInputError(t(lang, f"{key} 必須為 0/1，請修正資料。",
                              f"{key} must contain only 0/1; correct the data.")) from None
    if x.ndim != 1 or not np.isfinite(x).all() or not np.isin(x, (0, 1)).all():
        raise TndInputError(t(lang, f"{key} 有缺失、非有限值或非 0/1；請修正資料。",
                              f"{key} contains missing, nonfinite or nonbinary values; correct the data."))
    return x


def _tested_data(df, lang="zh"):
    tested = _binary(_column(df, "tested", lang), "tested", lang)
    vacc_raw, case_raw = _column(df, "vaccinated", lang), _column(df, "case", lang)
    if tested.shape != vacc_raw.shape or tested.shape != case_raw.shape:
        raise TndInputError(t(lang, "tested、vaccinated、case 列數必須一致。",
                              "tested, vaccinated and case must have matching row counts."))
    m = tested == 1
    if not m.any():
        raise TndInputError(t(lang, "沒有受檢者，無法估計 TND。",
                              "No tested rows; TND is not estimable."))
    # Test result and exposure are needed only among the tested for the TND;
    # do not turn untested records into negative controls or drop bad tested rows.
    ct = _binary(case_raw[m], "case (tested=1)", lang)
    Vt = _binary(vacc_raw[m], "vaccinated (tested=1)", lang)
    if np.unique(ct).size != 2:
        raise TndInputError(t(lang, "受檢者必須同時有陽性病例與陰性對照。",
                              "Both test-positive cases and test-negative controls are required."))
    if np.unique(Vt).size != 2:
        raise TndInputError(t(lang, "受檢者必須同時有接種與未接種者，無接種對比不能估計。",
                              "Both vaccinated and unvaccinated tested rows are required; no vaccination contrast."))
    return m, ct, Vt, vacc_raw


def _raw_cells(case, vacc):
    return tuple(int(np.sum((case == y) & (vacc == v))) for y, v in ((1, 1), (1, 0), (0, 1), (0, 0)))


def _logor(case, vacc):
    """Existing add-0.5-to-all-cells log-OR and approximate Wald SE."""
    raw = _raw_cells(case, vacc)
    a, b, c, d = (n + 0.5 for n in raw)
    logor = np.log((a * d) / (b * c))
    se = np.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    return logor, se, raw


def _population_comparison(df, m, ct, vacc_raw, lang):
    """Optional synthetic-cohort illustration, not an adjusted estimator."""
    # Require supplied latent target-infection status for the ENTIRE cohort.
    # The test result is not a substitute; the comparison must not double count
    # any test-positive case as a member of the population non-case pool.
    if not (~m).any():
        return None, t(lang, "僅有受檢者，無法呈現一般族群對照。",
                       "Only tested rows: a population-control comparison is unavailable.")
    try:
        infected = _binary(_column(df, "infected", lang), "infected", lang)
        V = _binary(vacc_raw, "vaccinated", lang)
    except TndInputError:
        return None, t(lang, "一般族群對照需全世代的 infected（合成真實感染）與 vaccinated 均為完整 0/1。",
                       "The population-control illustration requires complete binary infected (synthetic latent infection) and vaccinated in the full cohort.")
    if infected.shape != m.shape:
        return None, t(lang, "infected 列數與世代不一致。", "infected must match the cohort row count.")
    case_idx = m.copy()
    case_idx[m] = ct == 1
    ctrl_pool = infected == 0
    if (case_idx & ctrl_pool).any():
        return None, t(lang, "陽性病例與 infected=0 對照池重疊，無法呈現一般族群比較。",
                       "Detected cases overlap the infected=0 control pool; no population-control comparison.")
    if not (ctrl_pool & ~m).any():
        return None, t(lang, "缺乏未受檢的一般族群非病例。", "No untested population non-cases are available.")
    cc_v = np.concatenate([V[case_idx], V[ctrl_pool]])
    cc_y = np.concatenate([np.ones(int(case_idx.sum())), np.zeros(int(ctrl_pool.sum()))])
    if np.unique(cc_y).size != 2 or np.unique(cc_v).size != 2:
        return None, t(lang, "一般族群比較缺乏病例、對照或接種對比。",
                       "The population-control comparison lacks case/control or vaccination contrast.")
    logor, _, raw = _logor(cc_y, cc_v)
    note = None
    if min(raw) < 5:
        note = t(lang, "一般族群比較有格數少於 5，僅供稀疏資料示範。",
                 "A population-control cell has fewer than 5 rows; sparse-data illustration only.")
    return 1.0 - float(np.exp(logor)), note


def full_tnd(df, ve=None, lang="zh"):
    # ve is supplied explicitly ONLY by the known built-in generator route.
    # In the generator exp(beta_v)=1-ve is a target-infection odds multiplier,
    # not a population risk ratio; an uploaded dataset has no known reference.
    m, ct, Vt, vacc_raw = _tested_data(df, lang)
    logor_t, se_t, tab = _logor(ct, Vt)
    or_t = float(np.exp(logor_t))
    ve_tnd = 1.0 - or_t
    lo_t, hi_t = 1.0 - float(np.exp(logor_t + 1.96 * se_t)), 1.0 - float(np.exp(logor_t - 1.96 * se_t))
    ve_naive, naive_note = _population_comparison(df, m, ct, vacc_raw, lang)
    min_cell = min(tab)
    warning = None
    if min_cell == 0:
        warning = t(lang, "有空格：僅為加 0.5 的稀疏資料描述性估計，不是可靠的未校正估計。",
                    "A cell is empty: this is a sparse-data, add-0.5 descriptive estimate, not a reliable uncorrected estimate.")
    elif min_cell < 5:
        warning = t(lang, "有格數少於 5；估計可能不精確，請檢查信賴區間。",
                    "A cell contains fewer than 5 rows; estimates may be imprecise. Check the interval.")
    interp = t(
        lang,
        f"受檢者中，陽性病例對陰性對照的未調整接種 OR（四格皆加 0.5）為 {or_t:.3g}，"
        f"1 − OR = {ve_tnd*100:.1f}%（近似 95% CI {lo_t*100:.1f}%～{hi_t*100:.1f}%）。"
        "唯有在 TND 的納入、無未控制混淆、檢驗與對照疾病等相關假設成立時，才可解讀為疫苗效力；不能從資料證明這些假設。",
        f"Among the tested, the unadjusted vaccination OR comparing test-positive cases with test-negative controls "
        f"(0.5 added to each cell) is {or_t:.3g}; 1 − OR = {ve_tnd*100:.1f}% "
        f"(approximate 95% CI {lo_t*100:.1f}%–{hi_t*100:.1f}%). "
        "Interpret as vaccine effectiveness only under the relevant TND eligibility, no uncontrolled confounding, test and control-disease assumptions; the data cannot establish those assumptions.",
    )
    if warning:
        interp += " " + warning
    return {
        "ve_naive": ve_naive, "naive_unavailable": naive_note if ve_naive is None else None,
        "naive_warning": naive_note if ve_naive is not None else None,
        "ve_tnd": ve_tnd, "or_tnd": or_t, "ci_tnd": [lo_t, hi_t],
        "ve_true": None if ve is None else float(ve), "n_tested": int(m.sum()),
        "n_case": int(np.sum(ct == 1)), "n_control": int(np.sum(ct == 0)),
        "table": {"vax_case": tab[0], "vax_ctrl": tab[2],
                  "unvax_case": tab[1], "unvax_ctrl": tab[3]},
        "min_cell": min_cell, "warning": warning, "interpretation": interp,
    }


# ---------------------------------------------------------------------------
# ② interactive — care-seeking-confounding strength knob. As care-seeking drives
# vaccination & testing more, the naive VE drifts off while the TND VE holds.
# Offline-precomputed grid (via _recompute_grid()).
# ---------------------------------------------------------------------------
_CS_X = [0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5]


def _recompute_grid(n=200000):
    import tnd_gen
    out = {"cs": _CS_X, "naive": [], "tnd": [], "true": tnd_gen.VE_TRUE}
    for cs in out["cs"]:
        df = tnd_gen.generate(seed=303, n=n, cseek=cs)
        r = full_tnd(df, ve=tnd_gen.VE_TRUE)
        out["naive"].append(round(r["ve_naive"], 3))
        out["tnd"].append(round(r["ve_tnd"], 3))
    return out


# precomputed via _recompute_grid(): naive VE sinks as care-seeking strengthens; TND holds at truth.
_GRID = {
    "cs": [0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5],
    "naive": [0.606, 0.537, 0.478, 0.41, 0.344, 0.299, 0.259],
    "tnd": [0.597, 0.593, 0.596, 0.595, 0.594, 0.596, 0.596],
    "true": 0.6,
}


def tnd_interactive(cseek=1.0, lang="zh"):
    g = _GRID
    x = float(np.clip(cseek, g["cs"][0], g["cs"][-1]))
    naive = float(np.interp(x, g["cs"], g["naive"]))
    tnd = float(np.interp(x, g["cs"], g["tnd"]))
    reading = t(
        lang,
        f"此固定合成情境中，就醫傾向對受檢影響 {x:.2f}：一般族群對照 1 − OR ≈ {naive*100:.0f}%，"
        f"TND 1 − OR ≈ {tnd*100:.0f}%，模擬勝算尺度參考 {g['true']*100:.0f}%。此表列情境接近參考值不代表一般 TND 必無偏。",
        f"In this fixed synthetic scenario, care-seeking-to-testing strength {x:.2f}: population-control 1 − OR ≈ {naive*100:.0f}%; "
        f"TND 1 − OR ≈ {tnd*100:.0f}%; simulated odds-scale reference {g['true']*100:.0f}%. "
        "Near-reference performance in this grid is not a universal guarantee of unbiased TND estimates.",
    )
    return {"cseek": x, "naive": naive, "tnd": tnd, "true": g["true"], "grid": g, "reading": reading}
