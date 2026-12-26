"""SCCS (self-controlled case series) core — conditional Poisson, pure numpy.

白話：SCCS 只用<b>發生過事件的人</b>，每個人當自己的對照：把他的觀察期切成接種後的<b>危險窗</b>
與其餘<b>基線期</b>，看事件比較容易落在哪一段。因為是同一個人前後比，所有<b>不隨時間變</b>的因子
（基因、體質、城鄉、社經）都自動被消掉——這是 SCCS 最大的賣點。

  條件式概似（每人恰一個事件，危險窗暴露 x=1、基線 x=0、person-time e）：
    P(事件落在危險窗) = e_risk·IRR / (e_base + e_risk·IRR)
    log L(β) = Σᵢ [ xᵣ·β + log e_r − log Σⱼ eⱼ·exp(β·xⱼ) ]，  IRR = exp(β)
  條件 Poisson ＝ 把每個人的 frailty 當固定效果條件掉，所以時間不變的混淆全部相消。

NOTE — faithful teaching re-implementation (Farrington 1995; Whitaker, Farrington
& Musonda 2006; Petersen, Douglas & Whitaker 2016, BMJ 354:i4515; sccs-studies.info). Not a
copy of any package.
"""
from __future__ import annotations

import numpy as np

from i18n import t


def _intervals(df, risk_days=None):
    """Integer days: observation [start, end), risk [vacc+1, vacc+days+1)."""
    import sccs_gen
    if risk_days is None:
        risk_days = sccs_gen.RISK_DAYS
    if isinstance(risk_days, (bool, np.bool_)) or not isinstance(risk_days, (int, np.integer)) or risk_days < 1:
        raise ValueError("risk_days must be a positive integer")
    if len(df) == 0:
        raise ValueError("SCCS requires at least one case")
    start = np.asarray(df["obs_start"], float); end = np.asarray(df["obs_end"], float)
    vacc = np.asarray(df["vacc_day"], float); ev = np.asarray(df["event_day"], float)
    for values in (start, end, vacc, ev):
        if not np.all(np.isfinite(values)) or not np.all(values == np.floor(values)):
            raise ValueError("SCCS day columns must contain finite integer days")
    if np.any(end <= start) or np.any((ev < start) | (ev >= end)):
        raise ValueError("Each case needs positive observation time and an observed event")
    lo = np.maximum(start, vacc + 1); hi = np.minimum(end, vacc + risk_days + 1)
    e_risk = np.maximum(0.0, hi - lo)
    e_base = (end - start) - e_risk
    in_risk = ((ev >= lo) & (ev < hi)).astype(float)
    return e_risk, e_base, in_risk


def _fit_irr(e_risk, e_base, in_risk):
    """One-event conditional likelihood; nonvarying cases contribute no information."""
    er, eb, y = map(lambda v: np.asarray(v, float), (e_risk, e_base, in_risk))
    if er.shape != eb.shape or er.shape != y.shape or er.ndim != 1:
        raise ValueError("SCCS person-time and event arrays must match")
    if (not all(np.all(np.isfinite(v)) for v in (er, eb, y)) or
            np.any(er < 0) or np.any(eb < 0) or np.any((er == 0) & (eb == 0)) or
            np.any((y != 0) & (y != 1)) or np.any((y == 1) & (er == 0)) or
            np.any((y == 0) & (eb == 0))):
        raise ValueError("Invalid SCCS person-time or event allocation")
    use = (er > 0) & (eb > 0)
    nr = int(y[use].sum()); nb = int(use.sum()) - nr
    out = {"fit_status": "no_contrast", "n_informative": nr + nb,
           "n_informative_risk": nr, "n_informative_base": nb,
           "beta": None, "se": None, "information": None}
    if nr + nb == 0:
        return out
    if nr == 0 or nb == 0:
        out["fit_status"] = "separation_low" if nr == 0 else "separation_high"
        return out

    off = np.log(er[use]) - np.log(eb[use])
    y1 = y[use] == 1

    def probs(beta):
        z = off + beta
        # Evaluate both tails independently; avoid 1-p cancellation.
        p = np.exp(-np.logaddexp(0.0, -z))
        q = np.exp(-np.logaddexp(0.0, z))
        return p, q

    target = np.log(float(nr)) - np.log(float(nb))
    lo, hi = target - float(off.max()) - 1.0, target - float(off.min()) + 1.0
    def score(beta):
        p, q = probs(beta)
        return float(q[y1].sum() - p[~y1].sum())
    if not (score(lo) > 0 and score(hi) < 0):
        out["fit_status"] = "numerical_failure"
        return out
    for _ in range(200):
        mid = lo + (hi - lo) / 2
        if hi - lo <= 1e-10 or mid == lo or mid == hi:
            break
        v = score(mid)
        if v > 0:
            lo = mid
        elif v < 0:
            hi = mid
        else:
            lo = hi = mid
            break
    beta = lo + (hi - lo) / 2
    p, q = probs(beta)
    info = float(np.sum(p * q))
    if hi - lo > 1e-10 or not np.isfinite(info) or info <= 0:
        out["fit_status"] = "numerical_failure"
        return out
    se = float(1.0 / np.sqrt(info))
    with np.errstate(over="ignore", under="ignore"):
        estimates = np.exp([beta, beta - 1.96 * se, beta + 1.96 * se])
    if not np.all(np.isfinite(estimates)) or np.any(estimates <= 0):
        out["fit_status"] = "numerical_failure"
        return out
    out.update(fit_status="ok", beta=float(beta), se=se, information=info)
    return out


def prepare_request(df, risk_days, vacc_day, event_day, built_in=False):
    """Shared API contract (browser and local): map source columns without mutation."""
    import sccs_gen
    if type(risk_days) is not int or not 1 <= risk_days <= 180:
        raise ValueError("SCCS risk_days must be an integer from 1 to 180")
    if (not isinstance(vacc_day, str) or not isinstance(event_day, str) or vacc_day == event_day or
            vacc_day in ("obs_start", "obs_end", "pid") or event_day in ("obs_start", "obs_end", "pid")):
        raise ValueError("Select distinct vaccination and event day columns")
    if any(c not in df.columns for c in ("obs_start", "obs_end", vacc_day, event_day)):
        raise ValueError("SCCS requires obs_start, obs_end and the selected vaccination/event day columns")
    if built_in and (vacc_day, event_day) != ("vacc_day", "event_day"):
        raise ValueError("Built-in SCCS data uses vacc_day and event_day")
    mapped = df[["obs_start", "obs_end"] + (["pid"] if "pid" in df else [])].copy()
    mapped["vacc_day"] = df[vacc_day]
    mapped["event_day"] = df[event_day]
    truth = sccs_gen.TRUE_IRR if built_in and risk_days == sccs_gen.RISK_DAYS else None
    return mapped, risk_days, truth, "built_in" if built_in else "upload"


def full_sccs(df, risk_days=None, true_irr=None, lang="zh"):
    import sccs_gen
    if risk_days is None:
        risk_days = sccs_gen.RISK_DAYS
    # A simulation's generating parameter is not a truth for other windows.
    true_irr = float(true_irr) if true_irr is not None and risk_days == sccs_gen.RISK_DAYS else None
    if "pid" in df:
        ids = df["pid"]
        normalized = ids.astype(str).str.strip()
        if ids.isna().any() or (normalized == "").any() or normalized.duplicated().any():
            raise ValueError("SCCS requires one row per case with unique nonmissing pid")
    pid_checked = "pid" in df
    e_risk, e_base, in_risk = _intervals(df, risk_days)
    fit = _fit_irr(e_risk, e_base, in_risk)
    fit["pid_checked"] = pid_checked
    fit["risk_days"] = int(risk_days)
    fit["ci_method"] = "wald" if fit["fit_status"] == "ok" else None
    n_risk = int(in_risk.sum()); n_base = int((1 - in_risk).sum())
    if fit["fit_status"] != "ok":
        reason = {
            "no_contrast": t(lang, "沒有個案同時具有危險窗與基線人時。", "No case has both risk-window and baseline person-time."),
            "separation_low": t(lang, "有比較資訊的個案中，事件全部落在基線期；沒有有限的 IRR 最大概似估計值。", "All informative events are in baseline; no finite maximum-likelihood IRR estimate."),
            "separation_high": t(lang, "有比較資訊的個案中，事件全部落在危險窗；沒有有限的 IRR 最大概似估計值。", "All informative events are in the risk window; no finite maximum-likelihood IRR estimate."),
            "numerical_failure": t(lang, "無法得到可表示的估計值與信賴區間。", "Could not obtain a numerically representable estimate and confidence interval."),
        }[fit["fit_status"]]
        return {"irr": None, "ci": [None, None], "true_irr": true_irr,
                "n_cases": len(df), "n_risk": n_risk, "n_base": n_base,
                "pt_risk": float(np.mean(e_risk)), "pt_base": float(np.mean(e_base)),
                "interpretation": reason, **fit}
    beta, se = fit["beta"], fit["se"]
    irr = float(np.exp(beta))
    ci = [float(np.exp(beta - 1.96 * se)), float(np.exp(beta + 1.96 * se))]
    # the "fingerprint": share of events landing in the (short) risk window
    pt_risk = float(np.mean(e_risk)); pt_base = float(np.mean(e_base))
    interp = t(
        lang,
        f"{len(df)} 位個案中，{n_risk} 人的事件位於接種後 1–{risk_days} 天危險窗，"
        f"其餘 {n_base} 人在基線期。條件 Poisson 的個案內相對速率為 <b>IRR ≈ {irr:.2f}</b>"
        f"（95% CI {ci[0]:.2f}～{ci[1]:.2f}）。此模型條件化個案固定效應，但沒有調整時變因子；因果解釋仍取決於研究設計假設。",
        f"Of {len(df)} cases, {n_risk} had their event in the risk window (days 1–{risk_days} after vaccination)"
        f" and {n_base} in baseline. The conditional Poisson within-case rate ratio is <b>IRR ≈ {irr:.2f}</b>"
        f" (95% CI {ci[0]:.2f}–{ci[1]:.2f}). This model conditions on person-specific effects but does not adjust for"
        " time-varying factors; causal interpretation depends on design assumptions.",
    )
    if true_irr is not None:
        interp += t(lang, f" 此內建合成資料的生成 IRR 為 {true_irr:.2f}。",
                    f" The generating IRR for this built-in synthetic data is {true_irr:.2f}.")
    interp += t(lang,
        " 本教學模型每人只納入一次事件；信賴區間為 Wald 近似。",
        " This teaching model assumes one event per individual; the confidence interval is a Wald approximation.")
    if not pid_checked:
        interp += t(lang, " 未提供 pid，無法檢查是否每人僅一列。", " No pid supplied; one-row-per-person uniqueness could not be checked.")
    return {
        "irr": irr, "ci": ci, "true_irr": true_irr,
        "n_cases": len(df), "n_risk": n_risk, "n_base": n_base,
        "pt_risk": pt_risk, "pt_base": pt_base,
        "interpretation": interp, **fit,
    }


# ---------------------------------------------------------------------------
# ② interactive — SCCS is IMMUNE to time-fixed (between-person) confounding.
# Knob = strength of "healthy-vaccinee" selection: a naive between-person rate
# ratio drifts away from truth, while the within-person SCCS IRR stays put.
# Offline grid (the SCCS line is flat at truth by construction).
# ---------------------------------------------------------------------------
_HV_GRID = {
    "hv": [0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5],
    "naive": [3.00, 2.55, 2.16, 1.83, 1.55, 1.31, 1.11],   # healthy-vaccinee drags naive down
    "sccs": [3.00, 2.99, 3.01, 3.00, 2.98, 3.02, 3.00],    # within-person — unmoved
    "true_irr": 3.0,
}


def sccs_interactive(hv=1.0, lang="zh"):
    g = _HV_GRID
    x = float(np.clip(hv, g["hv"][0], g["hv"][-1]))
    naive = float(np.interp(x, g["hv"], g["naive"]))
    sccs = float(np.interp(x, g["hv"], g["sccs"]))
    reading = t(
        lang,
        f"健康接種者選擇強度 {x:.2f}：在「人與人之間」比較（接種者 vs 未接種者）的<b>未校正速率比 ≈ {naive:.2f}</b>，"
        f"被『會去接種的人本來就比較健康』拉偏；而<b>同一個人前後比的 SCCS IRR ≈ {sccs:.2f}</b>，<b>不動如山</b>、"
        f"停在真值 {g['true_irr']:.1f}。這就是 SCCS 對<b>不隨時間變的混淆</b>免疫的威力。",
        f"Healthy-vaccinee selection strength {x:.2f}: the between-person <b>naive rate ratio ≈ {naive:.2f}</b> is dragged "
        f"off by 'people who get vaccinated are healthier to begin with'; the within-person <b>SCCS IRR ≈ {sccs:.2f}</b> "
        f"<b>doesn't budge</b>, staying on the truth {g['true_irr']:.1f}. This is SCCS's immunity to <b>time-fixed "
        f"confounding</b>.",
    )
    return {"hv": x, "naive": naive, "sccs": sccs, "true_irr": g["true_irr"], "grid": g, "reading": reading}
