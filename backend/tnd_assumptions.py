"""Test-Negative Design assumption checks C1–C5. The TND can reduce health-care-
seeking bias under conditions that are mostly design judgement (blue): an accurate test,
the vaccine not affecting the non-target illness, equal care-seeking given symptoms, and a
shared symptom profile. The testable support is having enough tested cases and controls.

Each check returns {id, title, status, headline, plain, term, metrics:[...]};
run_dashboard returns {"checks": [...]}.
"""
from __future__ import annotations

import numpy as np

from i18n import t
from tnd_core import _tested_data, _raw_cells


def run_dashboard(df, lang="zh"):
    m, ct, Vt, _ = _tested_data(df, lang)
    cells = _raw_cells(ct, Vt)
    checks = [
        _c1_test(lang),
        _c2_nontarget(lang),
        _c3_careseeking(lang),
        _c4_symptoms(lang),
        _c5_counts(cells, lang),
    ]
    return {"checks": checks}


def _c1_test(lang="zh"):
    return {
        "id": "C1",
        "title": t(lang, "檢驗準確（高敏感度／特異度，否則目標與非目標病原會錯分）",
                   "Accurate test (high sensitivity / specificity, else target vs non-target are misclassified)"),
        "status": "info",
        "headline": t(lang, "TND 靠檢驗把 case／control 分開；檢驗不準可能造成偏誤，方向不一定。",
                      "TND relies on the test to split cases from controls; an inaccurate test can bias the estimate, not necessarily toward the null."),
        "plain": t(
            lang,
            "TND 用<b>檢驗結果</b>定義 case（目標病原陽性）與 control（陰性）。若檢驗<b>敏感度／特異度不夠高</b>，會把真正的"
            "case 漏判為 control（或反之），造成<b>分類錯誤</b>，可能使 VE 向虛無或其他方向偏移；方向取決於錯分機制。實務：用高品質的"
            "PCR／分子檢驗、明確的檢驗適應症，並做不同檢驗定義的敏感度分析。",
            "TND uses the <b>test result</b> to define cases (target-positive) and controls (negative). If the test's <b>sensitivity / "
            "specificity is not high enough</b>, true cases are misclassified as controls (or vice versa), and this <b>misclassification</b> "
            "can bias VE in different directions depending on the misclassification mechanism. In practice: use a high-quality PCR / molecular assay, clear testing indications, "
            "and run sensitivity analyses across test definitions.",
        ),
        "term": t(lang, "敏感度＝檢驗抓得到真正有病的人的能力（敏感度低就會漏掉真 case）；特異度＝檢驗排得掉沒這病的人的能力（特異度低就會把別人誤判成 case）。分類錯誤＝因為這兩種不準，把 case 當成 control 或反之，組別就被混在一起。往虛無的偏誤只是一種可能；若錯分依接種而異等，方向不一定。",
                  "Sensitivity = the test's ability to catch people who truly have the disease (low sensitivity misses real cases); specificity = its ability to rule out people who don't (low specificity flags the wrong people as cases). Misclassification = because the test is imperfect, cases get counted as controls or vice versa, blurring the two groups. Bias toward the null is one possibility, not a guaranteed direction, especially when misclassification varies by vaccination status."),
        "metrics": [],
    }


def _c2_nontarget(lang="zh"):
    return {
        "id": "C2",
        "title": t(lang, "疫苗不影響「非目標病原」（即檢驗陰性的對照疾病）——關鍵、不可檢驗",
                   "The vaccine does not affect the non-target illness (the test-negative control disease) — key, untestable"),
        "status": "info",
        "headline": t(lang, "若疫苗也改變了對照疾病的就醫／發生，<b>對照被污染</b>，VE 會偏。",
                      "If the vaccine also changes the control illness (its occurrence or care-seeking), the <b>controls are contaminated</b> and VE is biased."),
        "plain": t(
            lang,
            "TND 的對照是符合共同納入條件且「<b>檢驗陰性</b>」的人；陰性不代表已確認其他病原。核心假設：<b>疫苗對這些非目標病原沒有影響</b>。若疫苗"
            "（或接種者的行為）也改變了非目標疾病的發生或就醫，對照組就被污染、OR 失準。例：流感疫苗若改變了 RSV 的"
            "就醫，TND 的 control 就不中性。這條<b>無法用資料證明</b>，要靠生物學與領域知識（Jackson & Nelson 2013）。",
            "TND controls are eligible people who tested <b>negative</b>; a negative test does not establish another pathogen. The core assumption is that the <b>vaccine has no "
            "effect on those non-target pathogens</b>. If the vaccine (or vaccinees' behaviour) also changes the occurrence or "
            "care-seeking for the control illness, the controls are contaminated and the OR is off. E.g. if an influenza vaccine changed "
            "RSV care-seeking, the TND control would not be neutral. This <b>cannot be proven from data</b> — it rests on biology and "
            "domain knowledge (Jackson & Nelson 2013).",
        ),
        "term": t(lang, "非目標疾病＝符合納入條件但目標病原檢驗陰性的對照疾病；病原可能未確認。對照疾病中性＝這個前提要求疫苗對這些其他病原完全沒影響，這樣對照組才能當成乾淨的比較基準。對照污染＝萬一疫苗也改變了這些其他病原的發生或就醫，對照組就不乾淨了，算出來的勝算比也跟著失真。",
                  "Non-target illness = the eligible control illness with a negative test for the target pathogen; its cause may be unconfirmed. Neutral control disease = the assumption that the vaccine has zero effect on these other pathogens, so the controls can serve as a clean comparison baseline. Control contamination = if the vaccine does change how often those other pathogens occur or send people to be tested, the control group is no longer clean and the odds ratio gets distorted."),
        "metrics": [],
    }


def _c3_careseeking(lang="zh"):
    return {
        "id": "C3",
        "title": t(lang, "檢驗者中，接種與就醫無差別關聯（TND 的命門，不可純檢驗）",
                   "Among the tested, no differential association between vaccination and care-seeking (the crux, largely untestable)"),
        "status": "info",
        "headline": t(lang, "兩組 <b>同樣都來檢驗</b> 只是設計基礎；就醫和檢驗選擇仍可能造成差異性偏誤。",
                      "Having cases and controls <b>all tested</b> is a design feature, not proof that care-seeking bias is removed; differential testing can still bias the comparison."),
        "plain": t(
            lang,
            "TND 嘗試減少<b>就醫傾向</b>偏誤的設計：case 與 control 都是「<b>因症狀就醫並接受檢驗</b>」的人。前提是——<b>在有症狀</b>"
            "之下，接種與否不會改變「來不來檢驗」。若接種者（例如更注意健康）症狀輕也更會來驗、或門檻不同，這層條件就破"
            "了、殘留偏誤。這也是為什麼 TND 限定在「<b>有相同就醫管道</b>」的人。可用因果 TND（IPW／g-comp，見 ⑤）對<b>已測</b>"
            "的就醫相關變項做調整。",
            "TND attempts to reduce <b>care-seeking</b> bias by enrolling  cases and controls are both people who <b>sought care and were tested</b>. "
            "The premise is that, <b>given symptoms</b>, vaccination does not change whether you get tested. If vaccinees (say, more "
            "health-conscious) seek testing at a lower threshold, this breaks and bias remains. That's why TND restricts to people with "
            "the <b>same access to testing</b>. A causal TND (IPW / g-computation, see ⑤) can adjust for <b>measured</b> care-seeking "
            "correlates.",
        ),
        "term": t(lang, "就醫傾向混淆＝有些人天生比較會去看病、比較會被檢驗，如果這種習慣又跟接種與否綁在一起，就會假裝成疫苗效果。檢驗門檻＝一個人要多不舒服才會去做檢驗的那條線；接種者若門檻不同（例如更謹慎、症狀很輕也去驗），兩組就不可比。條件在「有檢驗」上＝TND 只看「<b>已經來檢驗</b>」的人，藉此可能減少就醫傾向偏誤，但仍需要相關設計假設，例如有症狀時接種與否不影響來不來驗，否則偏誤還在。",
                  "Care-seeking confounding = some people are simply more inclined to see a doctor and get tested, and if that habit also tracks with whether they're vaccinated, it masquerades as a vaccine effect. Testing threshold = how sick a person has to feel before they go get tested; if vaccinees have a different threshold (e.g. more cautious, tested even when barely ill), the two groups aren't comparable. Conditioning on being tested = TND looks only at people who <b>actually came in and got tested</b>, which may reduce care-seeking bias under design assumptions, for example if, given symptoms, vaccination doesn't change whether you show up to be tested; otherwise bias remains."),
        "metrics": [],
    }


def _c4_symptoms(lang="zh"):
    return {
        "id": "C4",
        "title": t(lang, "目標與非目標疾病的症狀／就醫驅力相似（不可純檢驗）",
                   "Target and non-target illnesses have similar symptoms / drivers of care-seeking (largely untestable)"),
        "status": "info",
        "headline": t(lang, "對照要和 case「<b>因為一樣的症狀</b>」來檢驗，有助於減少差異性就醫偏誤，但仍須符合其他設計假設。",
                      "Controls must be tested <b>for the same kind of symptoms</b> as cases, to help reduce differential care-seeking bias; other design assumptions are still needed."),
        "plain": t(
            lang,
            "為了讓就醫傾向在 case／control 間抵銷，兩者最好是<b>因相似的臨床症候群</b>（如急性呼吸道感染）來就醫的。若對照"
            "疾病的症狀更輕／更重、就醫驅力不同，殘留偏誤就回來了。實務：用<b>共同的納入症狀定義</b>（例如 ILI／ARI），"
            "讓 case 與 control 來自同一就醫情境。",
            "For care-seeking to cancel between cases and controls, both should be tested <b>for a similar clinical syndrome</b> (e.g. "
            "acute respiratory infection). If the control illness is milder/severer with different care-seeking drivers, residual bias "
            "returns. In practice: use a <b>common eligibility symptom definition</b> (e.g. ILI / ARI) so cases and controls arise from "
            "the same care-seeking context.",
        ),
        "term": t(lang, "共同症狀定義（ILI／ARI）＝事先講好一套大家都符合的入選症狀（如類流感 ILI／急性呼吸道感染 ARI），case 與 control 都要因這套症狀來就醫才收。就醫情境＝兩組是在「同一種不舒服、同一種看病理由」下被收進來的。可比性＝因為來看病的理由一樣，那種「比較會去看病」的傾向在 case 與 control 之間大小相當，相除時才會抵銷掉。",
                  "Common symptom definition (ILI / ARI) = a pre-agreed set of qualifying symptoms everyone must meet (e.g. influenza-like illness or acute respiratory infection); cases and controls are enrolled only if they sought care for that same set. Care-seeking context = both groups are brought in under the same kind of illness and the same reason for seeing a doctor. Comparability = because the reason for the visit is the same, the tendency to seek care is roughly equal in cases and controls, so it cancels out when you take the ratio."),
        "metrics": [],
    }


def _c5_counts(cells, lang="zh"):
    a, b, c, d = cells
    n_case, n_ctrl = a+b, c+d
    m, min_cell = min(n_case, n_ctrl), min(cells)
    if min_cell == 0:
        status, head = "red", t(lang, "至少一格為 0；加 0.5 的稀疏資料估計須非常謹慎。",
                                "At least one cell is empty; interpret the add-0.5 sparse estimate very cautiously.")
    elif m < 60:
        status, head = "red", t(lang, "病例或對照數偏少；請檢查四格及近似信賴區間。",
                                "Few cases or controls; inspect all four cells and the approximate interval.")
    elif m < 200 or min_cell < 5:
        status, head = "amber", t(lang, "至少一格或一組人數偏少；請檢查近似信賴區間。",
                                  "At least one cell or group is thin; inspect the approximate interval.")
    else:
        status, head = "green", t(lang, "四格皆有觀察值，通過教學人數檢查；精度及設計假設仍須評估。",
                                  "All four cells have observations and pass this teaching count check; precision and design assumptions still need assessment.")
    return {
        "id": "C5",
        "title": t(lang, "受檢者的病例、對照及接種四格支撐（可檢驗）",
                   "Case/control and vaccination support in the tested 2×2 table (testable)"),
        "status": status, "headline": head,
        "plain": t(lang, "病例與對照兩組都必須有，且總體有接種與未接種對比。四格原始人數才是支撐；加 0.5 不會創造資訊。組別 60/200 與格數 5 為教學警示門檻，不是已驗證的精度或因果有效性準則。",
                   "Both case/control and vaccination contrasts must exist. The four observed cell counts are the support; adding 0.5 does not create information. Group cutoffs 60/200 and cell cutoff 5 are teaching heuristics, not validated precision or causal-validity criteria."),
        "term": t(lang, "四格是陽性/陰性與接種/未接種的交叉人數；請依近似信賴區間及疾病、檢驗、混淆等設計條件解讀。",
                  "The four cells cross positive/negative tests with vaccinated/unvaccinated status. Interpret with the approximate confidence interval and the disease, testing and confounding design assumptions."),
        "metrics": [
            {"name": t(lang, "目標陽性病例總數", "Positive cases"), "value": str(n_case), "note": ""},
            {"name": t(lang, "檢驗陰性對照總數", "Negative controls"), "value": str(n_ctrl), "note": ""},
            {"name": t(lang, "陽性／接種", "Positive / vaccinated"), "value": str(a), "note": ""},
            {"name": t(lang, "陽性／未接種", "Positive / unvaccinated"), "value": str(b), "note": ""},
            {"name": t(lang, "陰性／接種", "Negative / vaccinated"), "value": str(c), "note": ""},
            {"name": t(lang, "陰性／未接種", "Negative / unvaccinated"), "value": str(d), "note": ""},
        ],
    }
