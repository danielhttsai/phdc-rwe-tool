"""Synthetic SCCS-inspired event-location classification, not a clinical risk model.

Fixed positive person-time in each period makes the two-bin conditional
probability equivalent to a simple rate-ratio model. The held-out subgroup
exercise illustrates heterogeneity, not a reproduction of Xu et al. (2022,
doi:10.1002/sim.9426) or an individualized treatment decision rule.
"""
from __future__ import annotations

import numpy as np
from i18n import t


def _risk_person_time(vacc, obs, risk):
    """Number of observed integer days intersecting days 1..risk after vaccination."""
    return np.maximum(0, np.minimum(obs, vacc + risk + 1) - np.maximum(0, vacc + 1))


def _fixed_person_time(vacc, obs, risk):
    e_risk = _risk_person_time(vacc, obs, risk)
    e_base = obs - e_risk
    # Fail closed if the teaching generator changes: the aggregate rate ratio
    # below equals the conditional estimate only with these common durations.
    if risk <= 0 or obs <= risk or not (np.all(e_risk == risk) and np.all(e_base == obs - risk)):
        raise ValueError("This synthetic demo requires identical positive risk and baseline person-time.")
    return e_risk, e_base


def _group_summary(mask, e_risk, e_base, in_risk):
    """Descriptive held-out group estimate; common fixed person-time only."""
    n = int(mask.sum())
    er, eb = float(e_risk[mask].sum()), float(e_base[mask].sum())
    nr = int(in_risk[mask].sum())
    nb = n - nr
    irr = (nr / er) / (nb / eb) if er > 0 and eb > 0 and nr > 0 and nb > 0 else None
    return {"n": n, "n_risk": nr, "n_base": nb, "risk_time": er, "baseline_time": eb,
            "irr": round(float(irr), 2) if irr is not None else None}


def self_matched_demo(seed=31, lang="zh"):
    """Predict event location conditional on one event, using synthetic cases only."""
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import roc_auc_score

    rng = np.random.default_rng(seed)
    n = 6000
    OBS, RISK = 365.0, 56.0
    age = rng.integers(18, 85, n).astype(float)
    male = rng.integers(0, 2, n).astype(float)
    biomarker = rng.normal(0, 1, n)
    vacc = rng.integers(30, OBS - 90, n).astype(float)
    e_risk, e_base = _fixed_person_time(vacc, OBS, RISK)
    # Known heterogeneity of the simulated event-location probabilities.
    high = ((age < 40) & (male == 1)).astype(float)
    irr_i = np.where(high == 1, 9.0, 1.2)
    p_risk = (e_risk * irr_i) / (e_base + e_risk * irr_i)
    in_risk = (rng.random(n) < p_risk).astype(int)

    X = np.column_stack([age, male, biomarker])
    ntr = int(0.7 * n)
    idx = rng.permutation(n)
    tr, te = idx[:ntr], idx[ntr:]
    if np.unique(in_risk[tr]).size < 2:
        raise ValueError("Training data need both event locations.")
    rf = RandomForestClassifier(n_estimators=400, max_depth=7, min_samples_leaf=12,
                                random_state=seed).fit(X[tr], in_risk[tr])
    threshold = float(np.quantile(rf.predict_proba(X[tr])[:, 1], 0.80))
    score = rf.predict_proba(X[te])[:, 1]
    flag = score >= threshold
    auc_rf = float(roc_auc_score(in_risk[te], score)) if np.unique(in_risk[te]).size == 2 else None
    # All displayed rates use the same held-out case set; no training labels enter.
    gr = [_group_summary(mask, e_risk[te], e_base[te], in_risk[te])
          for mask in (np.ones(len(te), bool), flag, ~flag)]
    pooled, irr_hi, irr_lo = (g["irr"] for g in gr)
    nflag = int(flag.sum())
    flagged_fraction = nflag / len(te)
    imp = rf.feature_importances_
    feat = [t(lang, "年齡", "age"), t(lang, "性別", "sex"), t(lang, "生物標記", "biomarker")]
    importance = [{"name": feat[i], "value": round(float(imp[i]), 3)} for i in range(3)]

    def fmt(v, digits=2):
        return t(lang, "無法估計", "not estimable") if v is None else f"{v:.{digits}f}"

    return {
        "key": "self_matched",
        "title": t(lang, "合成病例：事件位置的機器學習與異質性",
                   "Synthetic cases: ML and event-location heterogeneity"),
        "auc_rf": round(auc_rf, 3) if auc_rf is not None else None,
        "pooled_irr": pooled, "irr_high": irr_hi, "irr_low": irr_lo,
        "n_train": len(tr), "n_test": len(te), "n_flagged": nflag,
        "flagged_fraction": flagged_fraction, "threshold": threshold,
        "risk_days": int(RISK), "baseline_days": int(OBS - RISK), "groups": gr,
        "bars": {"labels": [t(lang, "留出樣本整體", "held-out overall"),
                            t(lang, "留出樣本標記組", "held-out flagged"),
                            t(lang, "留出樣本其餘", "held-out remainder")],
                 "values": [pooled, irr_hi, irr_lo]},
        "importance": importance,
        "plain": t(lang,
            "合成病例每人固定危險窗 56 天、基線 309 天。每人模擬一次事件落於哪一期，並設定異質性；"
            "隨機森林只用訓練資料配適，在訓練分數第 80 百分位設定門檻，再於留出樣本比較事件位置與 IRR。"
            "相同固定人時才可用此處聚合速率比。這不是個人絕對風險、臨床決策規則或 Xu 等方法的實作。",
            "Each synthetic case has 56 risk days and 309 baseline days. The single event's period is simulated with heterogeneous IRRs. "
            "The forest and 80th-percentile score threshold use training data only; event-location prediction and subgroup IRRs use held-out cases. "
            "The aggregate rate ratio is valid here because period lengths are identical across cases. "
            "This is not absolute individual risk, a clinical decision rule or an implementation of Xu et al."),
        "reading": t(lang,
            f"留出樣本 {len(te)} 人，標記 {nflag} 人（{flagged_fraction:.1%}，留出分數分布與同分可使比例不等於 20%）。"
            f"整體 IRR {fmt(pooled)}；標記組 {fmt(irr_hi)}，其餘 {fmt(irr_lo)}。事件落在危險窗的 AUC {fmt(auc_rf,3)}。"
            "單次合成示範，非臨床個人風險。",
            f"Held-out cases: {len(te)}; flagged {nflag} ({flagged_fraction:.1%}; test-score distribution and ties can affect the fraction; it need not be 20%). "
            f"Overall IRR {fmt(pooled)}; flagged {fmt(irr_hi)}, remainder {fmt(irr_lo)}. Event-in-risk-window AUC {fmt(auc_rf,3)}. "
            "One synthetic run, not clinical individual risk."),
    }
