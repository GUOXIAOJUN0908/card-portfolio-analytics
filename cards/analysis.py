"""Portfolio analytics: run the SQL in cards/sql and turn the results into KPIs, segments and opportunities."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

import cards_data as data

SQL = Path(__file__).resolve().parent / "sql"
EVERYDAY_RULE = dict(min_active_months=6, min_monthly_spend=1_000, max_everyday_share=0.05)
EVERYDAY_CAPTURE = 0.25       # share of peers' everyday spend we assume a campaign could win back


def month_add(month: str, k: int) -> str:
    return str(pd.Period(month, "M") + k)


def prepare(con: sqlite3.Connection) -> sqlite3.Connection:
    con.executescript((SQL / "00_views.sql").read_text())
    return con


def query(con, name: str, **params) -> pd.DataFrame:
    return pd.read_sql_query((SQL / f"{name}.sql").read_text(), con, params=params)


# ---------------------------------------------------------------- portfolio KPIs
def trend(con) -> pd.DataFrame:
    return query(con, "01_portfolio_trend").set_index("month")


def attrition_by_product(con) -> pd.DataFrame:
    df = query(con, "02_attrition_by_product")
    return df.pivot(index="month", columns="product", values="attrition_rate").fillna(0)


def rewards_change_effect(by_product: pd.DataFrame) -> dict:
    """Average monthly attrition per product in the six months before and after the Miles earn rate cut."""
    change = data.REWARDS_CHANGE
    before = by_product.loc[month_add(change, -6):month_add(change, -1)].mean()
    after = by_product.loc[change:month_add(change, 5)].mean()
    return {p: {"before": before[p], "after": after[p], "ratio": after[p] / before[p]} for p in by_product.columns}


# ---------------------------------------------------------------- activation
def activation(con) -> dict:
    last_cohort = month_add(data.AS_OF, -3)
    df = query(con, "03_activation", first_month=str(data.MONTHS[0]), last_cohort=last_cohort)
    paused = (df.channel == "Digital") & (df.welcome_offer == 0)
    digital_offer = (df.channel == "Digital") & (df.welcome_offer == 1)
    other = df.channel != "Digital"
    rates = {
        "digital_with_offer": df.activated_3m[digital_offer].mean(),
        "digital_paused": df.activated_3m[paused].mean(),
        "other_channels": df.activated_3m[other].mean(),
    }
    by_channel = df.groupby("channel").activated_3m.agg(["mean", "size"])
    monthly = (df.assign(group=np.where(df.channel == "Digital", "Digital", "Other channels"))
               .groupby(["open_month", "group"]).activated_3m.mean().unstack())
    missed = (rates["digital_with_offer"] - rates["digital_paused"]) * paused.sum()
    return dict(cards=df, rates=rates, by_channel=by_channel, monthly=monthly, n_paused=int(paused.sum()),
                n_new=len(df), missed_activations=missed, last_cohort=last_cohort)


# ---------------------------------------------------------------- value and segments
def account_value(con, as_of: str = data.AS_OF) -> pd.DataFrame:
    """Twelve-month contribution per card under the assumptions in cards_data.py."""
    v = query(con, "07_account_value", from_month=month_add(as_of, -11), as_of=as_of,
              rewards_change=data.REWARDS_CHANGE)
    rate = v["product"].map(data.REWARD_COST)
    miles = v["product"] == "MILES"
    v["interchange_sgd"] = v.spend_sgd * data.INTERCHANGE
    v["rewards_sgd"] = np.where(miles,
                                (v.spend_sgd - v.spend_after_change_sgd) * data.REWARD_COST["MILES"]
                                + v.spend_after_change_sgd * data.MILES_COST_AFTER_CHANGE,
                                v.spend_sgd * rate)
    v["funding_sgd"] = data.COST_OF_FUNDS / 12 * (v.revolving_balance_months + 0.5 * v.spend_sgd)
    v["opex_sgd"] = data.OPEX_PER_MONTH * v.months_on_book
    v["margin_sgd"] = (v.interchange_sgd + v.interest_sgd + v.fees_sgd - v.rewards_sgd - v.funding_sgd
                       - v.opex_sgd - v.charge_off_sgd)
    return v


SEGMENTS = ["Revolver", "Transactor", "Occasional", "Inactive", "New (under 6 months)"]


def month_number(m) -> pd.Series:
    m = pd.Series(m)
    return m.str[:4].astype(int) * 12 + m.str[5:7].astype(int)


def segment(v: pd.DataFrame, as_of: str = data.AS_OF) -> pd.Series:
    mob = (month_number([as_of])[0] - month_number(v.open_month)).to_numpy()
    return pd.Series(np.select(
        [mob < 6, v.revolving_months >= 3, v.active_months >= 6, v.active_months >= 1],
        ["New (under 6 months)", "Revolver", "Transactor", "Occasional"], "Inactive"), index=v.index)


def segments(v: pd.DataFrame) -> pd.DataFrame:
    """Cards open at the end of the period, by behaviour over the last twelve months."""
    open_ = v[v.closed_month.isna()].copy()
    open_["segment"] = segment(open_)
    g = open_.groupby("segment").agg(cards=("account_id", "size"), margin_sgd=("margin_sgd", "sum"),
                                     spend_sgd=("spend_sgd", "sum"), interest_sgd=("interest_sgd", "sum"))
    g = g.reindex(SEGMENTS).fillna(0)
    g["card_share"] = g.cards / g.cards.sum()
    g["margin_share"] = g.margin_sgd / g.margin_sgd.sum()
    g["margin_per_card"] = g.margin_sgd / g.cards
    return g


# ---------------------------------------------------------------- spend growth
def category_mix(con) -> pd.DataFrame:
    df = query(con, "04_category_mix", from_month=month_add(data.AS_OF, -11), as_of=data.AS_OF)
    mix = df.pivot(index="category", columns="product", values="spend_sgd").fillna(0)
    return (mix / mix.sum()).reindex(data.CATEGORIES)


def everyday_screen(con) -> dict:
    df = query(con, "05_everyday_screen", from_month=month_add(data.AS_OF, -11), as_of=data.AS_OF,
               **EVERYDAY_RULE)
    flagged = df[df.flagged == 1]
    # Peers: other engaged, high-spending cards of the same product that were not flagged.
    peers = df[(df.flagged == 0) & (df.active_months >= EVERYDAY_RULE["min_active_months"])
               & (df.spend_sgd / 12 >= EVERYDAY_RULE["min_monthly_spend"])]
    peer_share = {p: (g.everyday_sgd.sum() / g.spend_sgd.sum()) for p, g in peers.groupby("product")}
    # Opportunity: win back a share of what peers put on the card for everyday categories.
    est = flagged.spend_sgd * flagged["product"].map(peer_share) / (1 - flagged["product"].map(peer_share))
    extra_spend = EVERYDAY_CAPTURE * est.sum()
    rate = flagged["product"].map({**data.REWARD_COST, "MILES": data.MILES_COST_AFTER_CHANGE})
    extra_margin = (EVERYDAY_CAPTURE * est * (data.INTERCHANGE - rate)).sum()
    return dict(cards=df, flagged=flagged, peer_share=peer_share, extra_spend=extra_spend,
                extra_margin=extra_margin)


# ---------------------------------------------------------------- risk indicator
def vintage(con, max_mob: int = 9) -> dict:
    """Share of new cards that have ever been 30+ days past due, by month on book.
    Compares the partner balance-transfer promotion with every other card opened Apr to Dec 2025.
    The denominator is every card in the cohort old enough to have reached that month on book, so cards
    that closed early stay in it (a standard vintage curve)."""
    df = query(con, "06_vintage", first_month="2025-04", last_cohort="2025-12")
    df["months_available"] = month_number([data.AS_OF])[0] - month_number(df.open_month).to_numpy()
    curves = {}
    for name, g in (("Balance transfer promotion", df[df.bt_promo == 1]),
                    ("Other new cards", df[df.bt_promo == 0])):
        rows = []
        for m in range(1, max_mob + 1):
            cohort = g[g.months_available >= m]
            rows.append((m, cohort.first_dpd30_mob.le(m).mean(), len(cohort)))
        curves[name] = pd.DataFrame(rows, columns=["mob", "ever_dpd30", "cards"]).set_index("mob")
    return dict(cards=df, curves=curves)


# ---------------------------------------------------------------- headline KPIs
def kpis(tr: pd.DataFrame, margin_year_ago: float, margin_latest: float) -> pd.DataFrame:
    """Latest month against the same month a year earlier (three-month averages for flows that move)."""
    now, then = data.AS_OF, month_add(data.AS_OF, -12)

    def avg3(col, m):
        return tr.loc[month_add(m, -2):m, col].mean()

    rows = [
        ("Open cards", tr.at[then, "open_cards"], tr.at[now, "open_cards"], "count"),
        ("Active rate", tr.at[then, "active_rate"], tr.at[now, "active_rate"], "pct"),
        ("Monthly spend", avg3("spend_sgd", then), avg3("spend_sgd", now), "sgd"),
        ("Spend per active card", avg3("spend_per_active", then), avg3("spend_per_active", now), "sgd"),
        ("Revolve rate", tr.at[then, "revolve_rate"], tr.at[now, "revolve_rate"], "pct"),
        ("30+ days past due", tr.at[then, "dpd30_rate"], tr.at[now, "dpd30_rate"], "pct"),
        ("Monthly attrition", avg3("attrition_rate", then), avg3("attrition_rate", now), "pct2"),
        ("Contribution, last 12 months", margin_year_ago, margin_latest, "sgd"),
    ]
    return pd.DataFrame(rows, columns=["kpi", "year_ago", "latest", "unit"]).set_index("kpi")
