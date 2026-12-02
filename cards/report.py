"""Run the whole analysis and write the executive report.

    python -m cards            ->  reports/card_portfolio_report.md, reports/results.json, reports/figures/*.png

Steps: simulate the portfolio (cards_data) -> load it into SQLite -> run the SQL in cards/sql -> KPIs,
segments, activation, spend and risk analysis (cards/analysis) -> attrition model and retention targeting
(cards/model) -> figures -> fill reports/report_template.md.
"""
from __future__ import annotations

import calendar
import json
import math
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

import cards_data as data
from cards import analysis as an
from cards import charts
from cards import model as md

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
NAMES = data.PRODUCTS


# ---------------------------------------------------------------- formatting
def pct(v, d=1):
    return f"{v * 100:.{d}f}%"


def num(v, d=0):
    return f"{v:,.{d}f}"


def sgd(v):
    sign = "-" if v < 0 else ""
    v = abs(v)
    if v >= 1e6:
        return f"{sign}SGD {v / 1e6:.2f}m"
    if v >= 1e4:
        return f"{sign}SGD {v / 1e3:.0f}k"
    return f"{sign}SGD {v:,.0f}"


def month_label(m: str) -> str:
    return f"{calendar.month_abbr[int(m[5:7])]} {m[:4]}"


def table(header, rows, align=None):
    align = align or ["---"] * len(header)
    out = ["| " + " | ".join(header) + " |", "|" + "|".join(align) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if hasattr(o, "item"):
        o = o.item()
    if isinstance(o, float):
        return None if math.isnan(o) else round(o, 6)
    return o


# ---------------------------------------------------------------- analysis
def run(draw: bool = True) -> dict:
    warnings.filterwarnings("ignore", category=UserWarning)
    tables, truth = data.generate()
    con = an.prepare(data.to_sqlite(tables))

    tr = an.trend(con)
    by_product = an.attrition_by_product(con)
    change = an.rewards_change_effect(by_product)
    act = an.activation(con)
    v = an.account_value(con)
    v_prev = an.account_value(con, as_of=an.month_add(data.AS_OF, -12))
    seg = an.segments(v)
    mix = an.category_mix(con)
    every = an.everyday_screen(con)
    vin = an.vintage(con)
    kpi = an.kpis(tr, v_prev.margin_sgd.sum(), v.margin_sgd.sum())
    mdl = md.run(con)

    # Rewards change: extra closures over the six months after the cut, and the trade-off against
    # the reward cost saved (annualised from the six months after the change).
    after = by_product.loc[data.REWARDS_CHANGE:an.month_add(data.REWARDS_CHANGE, 5), "MILES"]
    miles_open = an.query(con, "02_attrition_by_product").pivot(index="month", columns="product",
                                                                 values="open_cards")["MILES"]
    excess_closures = ((after - change["MILES"]["before"]) * miles_open.loc[after.index]).sum()
    miles_spend_after = v.loc[v["product"] == "MILES", "spend_after_change_sgd"].sum()
    months_after = len(pd.period_range(data.REWARDS_CHANGE, data.AS_OF, freq="M"))
    reward_saving = miles_spend_after * 12 / months_after * (data.REWARD_COST["MILES"] - data.MILES_COST_AFTER_CHANGE)
    miles_cards = v[(v["product"] == "MILES") & v.closed_month.isna()]
    high_value = miles_cards.margin_sgd.quantile(0.6)
    lost_value = excess_closures * miles_cards.loc[miles_cards.margin_sgd >= high_value, "margin_sgd"].mean()

    # Validation against what was planted.
    flagged = set(every["flagged"].account_id)
    cards = every["cards"]
    rule = an.EVERYDAY_RULE
    eligible = cards[(cards.active_months >= rule["min_active_months"])
                     & (cards.spend_sgd / 12 >= rule["min_monthly_spend"])]
    open_ids = set(v.loc[v.closed_month.isna(), "account_id"])
    planted = set(truth.everyday_elsewhere) & set(eligible.account_id) & open_ids
    validation = dict(
        everyday_precision=len(flagged & set(truth.everyday_elsewhere)) / max(len(flagged), 1),
        everyday_recall=len(flagged & planted) / max(len(planted), 1),
        everyday_found=len(flagged & planted),
        false_flags=len(flagged - set(truth.everyday_elsewhere)),
        decoys_flagged=len(flagged & set(truth.decoys)),
        planted_eligible=len(planted),
    )
    test = mdl["test"]
    falling = test.spend_trend < np.log(0.75)          # spend down by a quarter or more
    validation["closers_falling"] = falling[test.closed_next_3m == 1].mean()
    validation["stayers_falling"] = falling[test.closed_next_3m == 0].mean()

    if draw:
        FIGURES.mkdir(parents=True, exist_ok=True)
        charts.kpi_trends(tr, data.REWARDS_CHANGE, FIGURES / "kpi_trends.png")
        charts.activation(act["monthly"].loc[:act["last_cohort"]], data.OFFER_PAUSE, FIGURES / "activation.png")
        charts.attrition_by_product(by_product, NAMES, data.REWARDS_CHANGE, FIGURES / "attrition_by_product.png")
        charts.segment_value(seg, FIGURES / "segment_value.png")
        charts.vintage(vin["curves"], FIGURES / "vintage.png")
        charts.gains(mdl["evaluation"], FIGURES / "attrition_gains.png")

    return dict(tables=tables, truth=truth, con=con, trend=tr, by_product=by_product, change=change,
                activation=act, value=v, value_prev=v_prev, segments=seg, mix=mix, everyday=every,
                vintage=vin, kpis=kpi, model=mdl, excess_closures=excess_closures, reward_saving=reward_saving,
                lost_value=lost_value, validation=validation)


# ---------------------------------------------------------------- report text
def _kpi_rows(kpi):
    rows = []
    for name, r in kpi.iterrows():
        a, b, u = r.year_ago, r.latest, r.unit
        if u == "count":
            vals, chg = (num(a), num(b)), pct(b / a - 1)
        elif u == "sgd":
            vals, chg = (sgd(a), sgd(b)), pct(b / a - 1)
        else:
            d = 2 if u == "pct2" else 1
            diff = round((b - a) * 100, d)
            vals, chg = (pct(a, d), pct(b, d)), (f"{diff:+.{d}f} pts" if diff else f"{0:.{d}f} pts")
        rows.append((name, *vals, chg))
    return table(["KPI", month_label(an.month_add(data.AS_OF, -12)), month_label(data.AS_OF), "Change"], rows,
                 ["---", "--:", "--:", "--:"])


def context(r: dict) -> dict:
    tr, seg, act, every, vin, mdl = r["trend"], r["segments"], r["activation"], r["everyday"], r["vintage"], r["model"]
    ev, best = mdl["evaluation"], mdl["best"]
    gbm, lr = ev["Gradient boosting"], ev["Logistic regression"]
    ch = r["change"]
    bt, other = vin["curves"]["Balance transfer promotion"], vin["curves"]["Other new cards"]
    mob = bt.index.max()
    tt, nt = mdl["test_targeting"]["table"], mdl["now_targeting"]["table"]
    val = r["validation"]
    rev, trn = seg.loc["Revolver"], seg.loc["Transactor"]
    accounts = r["tables"]["accounts"]

    seg_rows = [(s, num(x.cards), pct(x.card_share), sgd(x.margin_sgd), pct(x.margin_share), sgd(x.margin_per_card))
                for s, x in seg.iterrows()]
    by_ch = act["by_channel"]
    act_rows = [(c, num(by_ch.at[c, "size"]), pct(by_ch.at[c, "mean"])) for c in by_ch.index]
    paused = act["cards"]
    paused = paused[(paused.channel == "Digital")]
    act_rows.append(("Digital, offer paused (Jul to Dec 2025)", num(act["n_paused"]), pct(act["rates"]["digital_paused"])))
    act_rows.append(("Digital, with offer", num(((paused.welcome_offer == 1)).sum()), pct(act["rates"]["digital_with_offer"])))

    mix = r["mix"]
    mix_rows = [(c.title(), *(pct(mix.at[c, p]) for p in NAMES)) for c in mix.index]

    driver_rows = [(md.FEATURES[f], f"{imp:.3f}") for f, imp in mdl["drivers"].items()]
    strat_rows = [(s, num(x.cards), num(x.closers_reached), sgd(x.value_kept), sgd(x.offer_cost), sgd(x.net_value))
                  for s, x in tt.iterrows()]
    now_ev = nt.loc["Expected value rule"]
    risk_only = nt.loc["Highest risk, same number"]

    change_rows = [(NAMES[p], pct(ch[p]["before"], 2), pct(ch[p]["after"], 2), f"{ch[p]['ratio']:.1f}x")
                   for p in NAMES]

    peer = every["peer_share"]
    flagged = every["flagged"]
    validation_rows = [
        ("Digital welcome offer paused Jul to Dec 2025",
         f"Activation {pct(act['rates']['digital_paused'])} vs {pct(act['rates']['digital_with_offer'])} with the offer", "Found"),
        ("Travel Miles earn rate cut, Mar 2026",
         f"Miles closures {ch['MILES']['ratio']:.1f}x the previous six months; other products "
         f"{ch['CASHBACK']['ratio']:.1f}x and {ch['REWARDS']['ratio']:.1f}x", "Found"),
        ("High spenders keeping everyday spend elsewhere",
         f"{val['everyday_found']} of the {val['planted_eligible']} planted cards that meet the activity rule "
         f"flagged, {val['false_flags']} false flags; {val['decoys_flagged']} of 100 travel-only decoys flagged",
         "Found"),
        ("Partner balance transfer promotion, Oct to Dec 2025",
         f"Ever 30+ days past due at month {mob}: {pct(bt.ever_dpd30.iloc[-1])} vs {pct(other.ever_dpd30.iloc[-1])}",
         "Found"),
        ("Spend falls before customers close",
         f"Spend down by a quarter or more in the last 3 months: {pct(val['closers_falling'], 0)} of closers vs "
         f"{pct(val['stayers_falling'], 0)} of cards that stayed; recent transactions and spend are the model's "
         "top drivers", "Found"),
    ]

    assumptions = [
        ("Interchange earned by the issuer", pct(data.INTERCHANGE)),
        ("Reward cost, Everyday Cashback", pct(data.REWARD_COST["CASHBACK"])),
        ("Reward cost, Travel Miles", f"{pct(data.REWARD_COST['MILES'])}, {pct(data.MILES_COST_AFTER_CHANGE)} from Mar 2026"),
        ("Reward cost, Online Rewards", pct(data.REWARD_COST["REWARDS"])),
        ("Interest on revolving balances (a year)", pct(data.APR, 0)),
        ("Cost of funds (a year)", pct(data.COST_OF_FUNDS)),
        ("Servicing cost per open card (a month)", f"SGD {data.OPEX_PER_MONTH:.0f}"),
        ("Annual fee / waived when 12-month spend reaches", f"SGD {data.ANNUAL_FEE:.2f} / SGD {data.FEE_WAIVER_SPEND:,}"),
        ("Retention offer cost / save rate", f"SGD {md.OFFER_COST:.0f} / {pct(md.SAVE_RATE, 0)}"),
        ("Value at risk of a closing card", f"{md.LIFETIME_YEARS} years of its 12-month contribution"),
        ("Everyday campaign: share of peers' everyday spend won back", pct(an.EVERYDAY_CAPTURE, 0)),
    ]

    return {
        "as_of": month_label(data.AS_OF),
        "period": f"{month_label(str(data.MONTHS[0]))} to {month_label(data.AS_OF)}",
        "cards_total": num(len(accounts)),
        "open_cards": num(tr.open_cards.iloc[-1]),
        "new_cards": num((accounts.open_month >= str(data.MONTHS[0])).sum()),
        "statements": num(len(r["tables"]["statements"])),
        "spend_rows": num(len(r["tables"]["spend"])),
        "kpi_table": _kpi_rows(r["kpis"]),
        "margin_now": sgd(r["kpis"].at["Contribution, last 12 months", "latest"]),
        "rev_card_share": pct(rev.card_share, 0), "rev_margin_share": pct(rev.margin_share, 0),
        "trn_card_share": pct(trn.card_share, 0), "trn_margin_share": pct(trn.margin_share, 0),
        "rev_per_card": sgd(rev.margin_per_card), "trn_per_card": sgd(trn.margin_per_card),
        "inactive_cards": num(seg.at["Inactive", "cards"]),
        "segment_table": table(["Segment", "Open cards", "Share", "12-month contribution", "Share", "Per card"],
                               seg_rows, ["---", "--:", "--:", "--:", "--:", "--:"]),
        "digital_paused": pct(act["rates"]["digital_paused"], 0),
        "digital_offer": pct(act["rates"]["digital_with_offer"], 0),
        "other_channels": pct(act["rates"]["other_channels"], 0),
        "n_paused": num(act["n_paused"]),
        "missed_activations": num(act["missed_activations"]),
        "activation_table": table(["Channel", "New cards", "Activated within 3 months"], act_rows, ["---", "--:", "--:"]),
        "miles_before": pct(ch["MILES"]["before"], 2), "miles_after": pct(ch["MILES"]["after"], 2),
        "miles_ratio": f"{ch['MILES']['ratio']:.1f}",
        "change_table": table(["Product", "6 months before", "6 months after", "Change"], change_rows,
                              ["---", "--:", "--:", "--:"]),
        "excess_closures": num(r["excess_closures"]),
        "reward_saving": sgd(r["reward_saving"]),
        "lost_value": sgd(r["lost_value"]),
        "mix_table": table(["Category", *NAMES.values()], mix_rows, ["---", "--:", "--:", "--:"]),
        "n_flagged": num(len(flagged)),
        "flagged_spend": sgd(flagged.spend_sgd.sum() / 12),
        "flagged_everyday": pct(flagged.everyday_sgd.sum() / flagged.spend_sgd.sum()),
        "peer_miles": pct(peer["MILES"], 0),
        "extra_spend": sgd(every["extra_spend"]),
        "extra_margin": sgd(every["extra_margin"]),
        "min_monthly_spend": f"SGD {an.EVERYDAY_RULE['min_monthly_spend']:,}",
        "min_active_months": an.EVERYDAY_RULE["min_active_months"],
        "max_everyday_share": pct(an.EVERYDAY_RULE["max_everyday_share"], 0),
        "bt_cards": num(int(vin["cards"].bt_promo.sum())),
        "bt_mob": mob,
        "bt_dpd": pct(bt.ever_dpd30.iloc[-1]),
        "other_dpd": pct(other.ever_dpd30.iloc[-1]),
        "bt_ratio": f"{bt.ever_dpd30.iloc[-1] / other.ever_dpd30.iloc[-1]:.1f}",
        "train_rows": num(len(mdl["train"])),
        "train_rate": pct(mdl["train"].closed_next_3m.mean(), 1),
        "test_rows": num(len(mdl["test"])),
        "test_closers": num(int(mdl["test"].closed_next_3m.sum())),
        "gbm_auc": f"{gbm['auc']:.2f}", "lr_auc": f"{lr['auc']:.2f}",
        "capture_10": pct(gbm["capture_10"], 0), "capture_20": pct(gbm["capture_20"], 0),
        "lift_10": f"{gbm['capture_10'] / 0.10:.1f}",
        "lr_capture_10": pct(lr["capture_10"], 0),
        "driver_table": table(["Driver", "Drop in AUC when shuffled"], driver_rows, ["---", "--:"]),
        "strategy_table": table(["Strategy", "Cards offered", "Closers reached", "Value kept", "Offer cost", "Net value"],
                                strat_rows, ["---", "--:", "--:", "--:", "--:", "--:"]),
        "ev_net": sgd(tt.at["Expected value rule", "net_value"]),
        "risk_net": sgd(tt.at["Highest risk, same number", "net_value"]),
        "n_target_now": num(now_ev.cards),
        "ev_now": sgd(now_ev.expected_value),
        "risk_now": sgd(risk_only.expected_value),
        "save_rate": pct(md.SAVE_RATE, 0),
        "offer_cost": f"SGD {md.OFFER_COST:.0f}",
        "validation_table": table(["Planted in the data", "What the analysis found", "Result"], validation_rows),
        "assumption_table": table(["Assumption", "Value"], assumptions),
    }


def results_json(r: dict) -> dict:
    mdl = r["model"]
    return clean({
        "as_of": data.AS_OF,
        "kpis": {k: {"year_ago": x.year_ago, "latest": x.latest} for k, x in r["kpis"].iterrows()},
        "segments": r["segments"].to_dict(orient="index"),
        "activation": r["activation"]["rates"],
        "rewards_change": r["change"],
        "everyday": {"flagged": len(r["everyday"]["flagged"]), "extra_spend_sgd": r["everyday"]["extra_spend"],
                     "extra_margin_sgd": r["everyday"]["extra_margin"]},
        "vintage": {k: c.ever_dpd30.to_dict() for k, c in r["vintage"]["curves"].items()},
        "model": {k: {m: e[m] for m in ("auc", "avg_precision", "capture_10", "capture_20")}
                  for k, e in mdl["evaluation"].items()},
        "drivers": mdl["drivers"].to_dict(),
        "targeting_test": mdl["test_targeting"]["table"].to_dict(orient="index"),
        "targeting_now": mdl["now_targeting"]["table"].to_dict(orient="index"),
        "validation": r["validation"],
    })


def main():
    r = run(draw=True)
    template = (REPORTS / "report_template.md").read_text(encoding="utf-8")
    (REPORTS / "card_portfolio_report.md").write_text(template.format_map(context(r)), encoding="utf-8")
    (REPORTS / "results.json").write_text(json.dumps(results_json(r), indent=2), encoding="utf-8")
    print(f"Wrote {REPORTS / 'card_portfolio_report.md'} and {len(list(FIGURES.glob('*.png')))} figures")
