"""SCCS assumption checks C1–C5 (Farrington; Whitaker, Farrington & Musonda 2006;
Petersen, Douglas & Whitaker 2016; sccs-studies.info). Most are design assumptions and
untestable from data alone (blue info cards); the numerical check concerns
within-case estimability, not proof of design validity.

Each check returns {id, title, status, headline, plain, term, metrics:[...]};
run_dashboard returns {"checks": [...]}.
"""
from __future__ import annotations

import numpy as np

import sccs_core
from i18n import t


def run_dashboard(df, lang="zh", risk_days=None):
    res = sccs_core.full_sccs(df, risk_days=risk_days, lang=lang)
    return {"risk_days": res["risk_days"], "n_cases": res["n_cases"], "n_risk": res["n_risk"],
            "n_base": res["n_base"], "fit_status": res["fit_status"], "checks": [
        _c1_event_exposure(lang),
        _c2_event_observation(res, lang),
        _c3_risk_window(lang),
        _c4_timevarying(lang),
        _c5_counts(res, lang),
    ]}


def _c1_event_exposure(lang="zh"):
    return {
        "id": "C1",
        "title": t(lang, "事件會不會改變『之後的暴露』？（SCCS 最關鍵假設）",
                   "Does the event change FUTURE exposure? (SCCS's key assumption)"),
        "status": "info",
        "headline": t(lang, "SCCS 要求『發生事件』不影響日後接種／用藥的機率；否則暴露與事件的時間關係被扭曲。",
                      "SCCS requires that having the event does not change the probability of later exposure; otherwise the exposure–event timing is distorted."),
        "plain": t(
            lang,
            "SCCS 把每個人的事件位置（危險窗 vs 基線）拿來估 IRR，前提是<b>暴露的時點不被事件本身影響</b>。"
            "若得了這個病之後就<b>不會再接種</b>（或醫師會避免再開某藥），暴露就被事件「往前推」，IRR 會偏。"
            "對這種情形，有<b>事件相依暴露</b>的修正版 SCCS（Farrington 等）。",
            "SCCS uses where each person's event falls (risk vs baseline) to estimate the IRR, assuming <b>exposure timing "
            "is not affected by the event itself</b>. If having the disease means you <b>won't be vaccinated again</b> (or a "
            "clinician avoids re-prescribing), exposure is pushed before the event and the IRR is biased. For this there is "
            "an <b>event-dependent-exposure</b> modified SCCS (Farrington et al.).",
        ),
        "term": t(lang, "事件相依暴露＝「先發病、再決定要不要暴露」的情形：例如得了這個病之後就不敢再接種、或醫師避免再開這藥，於是暴露被事件「往前推」，IRR 就被扭曲了。修正版 SCCS＝專門替這種情形設計的算法，會把「事件改變了之後暴露機率」這件事一起納入模型來校正。",
                  "Event-dependent exposure = when getting the event changes whether you get exposed afterwards — e.g. after this disease you avoid being vaccinated again, or a clinician avoids re-prescribing, so exposure gets pushed before the event and the IRR is distorted. Modified SCCS = a version built for exactly this case; it folds 'the event changed the chance of later exposure' into the model to correct for it."),
        "metrics": [],
    }


def _c2_event_observation(res, lang="zh"):
    return {
        "id": "C2",
        "title": t(lang, "事件會不會中斷或改變觀察期？",
                   "Does the event curtail or otherwise change observation?"),
        "status": "info",
        "headline": t(lang, "標準 SCCS 假設事件不影響觀察期的長度；罕見或可復發事件並不保證此假設成立。",
                      "Standard SCCS assumes observation length is not affected by the event; rarity or recurrence does not guarantee this."),
        "plain": t(lang,
            "若事件導致觀察提前終止（例如死亡或失去追蹤），事件後的潛在觀察時間可能被截斷。應查核觀察期的形成機制，依情境考慮<b>事件相依觀察期</b>的 SCCS 延伸方法。",
            "If the event leads to earlier observation end (e.g. death or loss to follow-up), potential post-event time can be truncated. Examine how observation periods are defined and consider an <b>event-dependent observation</b> SCCS extension when appropriate."),
        "term": t(lang,
            "這與復發事件彼此獨立、或非復發事件足夠罕見的假設不同。本例每人只有一次事件；不能從病例資料判斷母群事件是否罕見，也不能僅靠分割人時修正事件相依觀察。",
            "This is distinct from independent recurrence or sufficiently rare non-recurrent events. This example has one event per person; case-only data cannot establish event rarity in the source population, and splitting person-time alone does not correct event-dependent observation."),
        "metrics": [],
    }


def _c3_risk_window(lang="zh"):
    return {
        "id": "C3",
        "title": t(lang, "危險窗選得對嗎？（暴露要短暫、窗長正確）",
                   "Is the risk window right? (transient exposure, correct window length)"),
        "status": "info",
        "headline": t(lang, "暴露要是『短暫』的，且危險窗要涵蓋真正升高風險的那段；窗選錯會稀釋或扭曲 IRR。",
                      "Exposure must be transient and the risk window must cover the truly elevated period; a wrong window dilutes or distorts the IRR."),
        "plain": t(
            lang,
            "SCCS 適合<b>短暫</b>的暴露（如一劑疫苗、一個療程）。<b>危險窗</b>的長度與位置是關鍵設計選擇：太短會"
            "漏掉部分升高風險、太長會把基線時間混進去而<b>稀釋</b> IRR。最好對不同窗長做敏感度分析，也可把窗再"
            "切成數段看風險隨時間的形狀。",
            "SCCS suits a <b>transient</b> exposure (a vaccine dose, a course of a drug). The <b>risk window</b>'s length and "
            "position are key design choices: too short misses part of the elevated risk, too long mixes in baseline time and "
            "<b>dilutes</b> the IRR. Run a sensitivity analysis over window lengths, and consider splitting the window to see "
            "the shape of risk over time.",
        ),
        "term": t(lang, "危險窗＝暴露之後「風險真的升高」的那一段時間（例如打完疫苗後的 1～14 天），SCCS 就是比較事件落在這段、還是落在其他平常時間。暴露相關區間＝跟暴露有關、要特別標出來的時段，可能還包含暴露當下或前後的緩衝期。窗長敏感度＝把危險窗設長一點、短一點各算一次，看結論會不會跟著大變；若很敏感，代表答案很看你怎麼框這個窗，要保守看待。",
                  "Risk window = the stretch of time right after exposure when risk is genuinely elevated (say days 1–14 after a vaccine); SCCS compares whether events land in this stretch versus ordinary time. Exposure-related interval = the period flagged as tied to the exposure, which may also include the moment of exposure or a buffer around it. Window-length sensitivity = re-running with a longer and a shorter window to see if the conclusion swings; if it's very sensitive, the answer depends heavily on how you draw the window and should be read cautiously."),
        "metrics": [],
    }


def _c4_timevarying(lang="zh"):
    return {
        "id": "C4",
        "title": t(lang, "隨時間變的因子（年齡、季節）處理了嗎？",
                   "Are time-varying factors (age, season) handled?"),
        "status": "info",
        "headline": t(lang, "時間不變的因子自動相消；但隨時間變的（年齡、季節、流行）要用切分區間調整。",
                      "Time-fixed factors cancel automatically; time-varying ones (age, season, epidemics) must be adjusted by splitting time into intervals."),
        "plain": t(
            lang,
            "SCCS 自動消掉<b>不隨時間變</b>的混淆（這是它的賣點）。但<b>會隨時間變</b>的因子——年齡（基線風險隨年齡升）、"
            "季節、流行高峰——若同時和暴露時點相關，就會偏。做法是把每個人的觀察期再<b>切成年齡層／季節段</b>，"
            "在條件 Poisson 裡一起估，把它們的時間效果分離出來。",
            "SCCS automatically removes <b>time-fixed</b> confounding (its selling point). But <b>time-varying</b> factors — "
            "age (baseline risk rises with age), season, epidemic peaks — bias the estimate if they also track exposure "
            "timing. The fix is to further <b>split each person's time into age/season bands</b> and estimate them jointly in "
            "the conditional Poisson, separating out their time effects.",
        ),
        "term": t(lang, "時變共變項＝會「隨時間改變」的背景因子，例如年齡、季節、流行高峰——它在觀察期內不是固定值，若又剛好和暴露時點同步，就會混進去害 IRR 偏掉。年齡分層＝把每個人的觀察期再切成幾個年齡段（如 0～1 歲、1～2 歲），讓模型分開估各段的基線風險，把年齡的影響扣掉。半參數 SCCS（樣條年齡效果）＝不硬性假設年齡風險是某條固定曲線，而是讓資料自己彎出一條平滑曲線（樣條）來描述風險隨年齡的形狀，更貼近真實。",
                  "Time-varying covariate = a background factor that changes over time — age, season, an epidemic peak — that isn't constant during follow-up, and if it happens to move in step with exposure timing it leaks in and biases the IRR. Age stratification = splitting each person's follow-up into age bands (say 0–1 yr, 1–2 yr) so the model estimates baseline risk separately in each and subtracts out the age effect. Semiparametric SCCS (spline age effects) = instead of forcing the age-risk curve to a fixed shape, it lets the data bend a smooth curve (a spline) to describe how risk varies with age, fitting reality more closely."),
        "metrics": [],
    }


def _c5_counts(res, lang="zh"):
    nr, nb = res["n_informative_risk"], res["n_informative_base"]
    metrics = [
        {"name": t(lang, "有比較資訊的事件：危險窗 / 基線", "informative events: risk / baseline"),
         "value": f"{nr} / {nb}", "note": ""},
        {"name": t(lang, "有比較資訊的個案 / 總個案", "informative cases / all cases"),
         "value": f"{res['n_informative']} / {res['n_cases']}", "note": ""},
    ]
    if res["fit_status"] == "ok":
        status, head = "info", t(lang, "可得到有限估計值；請檢視信賴區間及資訊量。",
                                 "A finite estimate exists; inspect the confidence interval and information.")
        metrics.append({"name": t(lang, "條件式資訊量", "conditional information"),
                        "value": f"{res['information']:.4g}", "note": ""})
        metrics.append({"name": t(lang, "log IRR 標準誤", "log IRR standard error"),
                        "value": f"{res['se']:.4g}", "note": ""})
    else:
        status, head = "red", res["interpretation"]
    return {
        "id": "C5",
        "title": t(lang, "IRR 是否可估計？（個案內比較資訊）", "Is the IRR estimable? (within-case information)"),
        "status": status, "headline": head,
        "plain": t(lang,
            "只有同時具有危險窗與基線人時的個案才提供估計資訊。若這些個案的事件全在同一時期，無有限最大概似估計值；沒有兩期人時的個案則無比較資訊。事件總數本身不能保證精確度。",
            "Only cases with both risk and baseline person-time inform the estimate. If all their events occur in one period, there is no finite maximum-likelihood estimate. Cases with only one period contribute no contrast. Event counts alone do not guarantee precision."),
        "term": t(lang, "條件式資訊量為概似函數曲率，與 log IRR 標準誤相關。可估計不等於符合研究設計假設。",
                  "Conditional information is the curvature of the likelihood and determines the log-IRR standard error. Estimability does not establish that the study design assumptions hold."),
        "metrics": metrics,
    }
