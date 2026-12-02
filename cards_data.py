"""Simulated credit card portfolio of a fictional Singapore issuer, Harbourline Bank.

24 months of data (Oct 2024 to Sep 2026) for about 15,000 cards:

    accounts     one row per card: product, acquisition channel, welcome offer, promotions, closure
    statements   one row per card per month: spend, balances, payments, interest, fees, days past due
    spend        one row per card, month and merchant category: transactions and amount

Five things are planted so the analysis can be checked against a known truth:

1. Activation gap. Digital applicants got no welcome offer from Jul to Dec 2025, and far fewer of them
   made a first purchase within three months.
2. Rewards change. The Travel Miles card cut its earn rate on 1 Mar 2026. High spenders on that card
   started to close their cards, and the ones who stayed moved some spend elsewhere.
3. Everyday spend elsewhere. A group of high-spending Miles customers use the card for travel and
   shopping but almost never for groceries, dining, transport or bills. Look-alike decoys (low-usage,
   travel-only cards) must not be flagged.
4. Risky promotion. A 0% balance transfer offered through a partner channel in Oct to Dec 2025 brought in
   customers who fall behind on payments once the promotion ends.
5. Warning signs before closure. Most customers who close their card spend less in the months before.

The economics (interchange, reward costs, interest, funding cost) are illustrative assumptions, listed
below so they can be challenged.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

import numpy as np
import pandas as pd

SEED = 20261202
MONTHS = pd.period_range("2024-10", "2026-09", freq="M")
AS_OF = str(MONTHS[-1])
REWARDS_CHANGE = "2026-03"                      # Travel Miles earn rate cut takes effect
OFFER_PAUSE = ("2025-07", "2025-12")            # digital welcome offer paused
BT_PROMO = ("2025-10", "2025-12")               # partner channel 0% balance transfer campaign

PRODUCTS = {"CASHBACK": "Everyday Cashback", "MILES": "Travel Miles", "REWARDS": "Online Rewards"}
PRODUCT_MIX = [0.45, 0.30, 0.25]
CATEGORIES = ["groceries", "dining", "transport", "bills", "online", "retail", "travel", "petrol"]
EVERYDAY = ["groceries", "dining", "transport", "bills"]
TICKET = np.array([55, 45, 18, 160, 70, 120, 420, 75], dtype=float)      # average transaction, SGD
ALPHA = {                                                                    # category preferences
    "CASHBACK": [6, 5, 3, 3, 2, 2, 1, 1.5],
    "MILES": [3, 4, 2, 2, 2, 2, 6, 1],
    "REWARDS": [3, 3, 2, 2, 6, 4, 1.5, 1],
}
CHANNELS = ["Branch", "Digital", "Partner", "Roadshow"]
CHANNEL_MIX = [0.25, 0.45, 0.20, 0.10]
INCOME_BANDS = ["Under 50k", "50k-100k", "100k-200k", "200k+"]
INCOME_MIX = [0.30, 0.40, 0.20, 0.10]
INCOME_SPEND = np.array([0.6, 1.0, 1.6, 2.4])
INCOME_LIMIT = np.array([4_000, 9_000, 18_000, 30_000])
TYPES = ["transactor", "revolver", "low_usage"]
TYPE_MIX = [0.55, 0.30, 0.15]
TYPE_SPEND = np.array([1_300, 900, 150])         # median monthly spend when active, before income
TYPE_ACTIVE = np.array([0.93, 0.90, 0.30])       # chance of using the card in a month

# Economics: illustrative assumptions, not any bank's actual figures.
INTERCHANGE = 0.017                              # issuer's share of each purchase (interchange)
REWARD_COST = {"CASHBACK": 0.010, "MILES": 0.012, "REWARDS": 0.008}
MILES_COST_AFTER_CHANGE = 0.009
APR = 0.27                                       # interest on revolving balances
COST_OF_FUNDS = 0.035
OPEX_PER_MONTH = 4.0                             # servicing cost per open card
ANNUAL_FEE = 196.20
FEE_WAIVER_SPEND = 10_000                        # fee waived when the last 12 months' spend reaches this
LATE_FEE = 100.0

N_EXISTING = 11_000
NEW_PER_MONTH = 170


@dataclass
class Truth:
    paused_offer: list            # digital accounts opened while the welcome offer was paused
    miles_high_spenders: list     # Travel Miles customers hit hardest by the earn rate cut
    everyday_elsewhere: list      # high spenders who keep everyday spend on another card
    decoys: list                  # travel-only, low-usage cards that look similar but are not an opportunity
    bt_promo: list                # partner balance-transfer promotion accounts
    closures: dict                # account_id -> month of voluntary closure


def _month(i: int) -> str:
    return str(MONTHS[0] + int(i))


def _accounts(rng):
    n_new = NEW_PER_MONTH * len(MONTHS)
    n = N_EXISTING + n_new
    new = np.r_[np.zeros(N_EXISTING, bool), np.ones(n_new, bool)]
    open_idx = np.r_[-rng.integers(1, 97, N_EXISTING), np.repeat(np.arange(len(MONTHS)), NEW_PER_MONTH)]
    product = rng.choice(list(PRODUCTS), n, p=PRODUCT_MIX)
    channel = rng.choice(CHANNELS, n, p=CHANNEL_MIX)
    income = rng.choice(4, n, p=INCOME_MIX)
    ctype = rng.choice(3, n, p=TYPE_MIX)

    month_str = np.array([_month(i) for i in open_idx])
    in_bt_window = new & (month_str >= BT_PROMO[0]) & (month_str <= BT_PROMO[1])
    channel = np.where(in_bt_window & (rng.random(n) < 0.3), "Partner", channel)   # campaign volume
    paused = new & (channel == "Digital") & (month_str >= OFFER_PAUSE[0]) & (month_str <= OFFER_PAUSE[1])
    bt = in_bt_window & (channel == "Partner")
    ctype = np.where(bt & (rng.random(n) < 0.7), 1, ctype)          # promotion attracts revolvers

    base_spend = TYPE_SPEND[ctype] * INCOME_SPEND[income] * np.exp(rng.normal(0, 0.5, n))
    limit = np.round(INCOME_LIMIT[income] * rng.uniform(0.8, 1.2, n), -2)

    # Category preferences: Dirichlet draws by product.
    alpha = np.array([ALPHA[p] for p in product])
    prefs = rng.gamma(alpha)
    prefs /= prefs.sum(1, keepdims=True)

    # Planted 3: high-spending Miles transactors who keep everyday spend on another card.
    cand = np.flatnonzero((product == "MILES") & (ctype == 0) & (income >= 2))
    elsewhere = rng.choice(cand, int(len(cand) * 0.4), replace=False)
    everyday = [CATEGORIES.index(c) for c in EVERYDAY]
    prefs[np.ix_(elsewhere, everyday)] *= 0.01
    # Decoys: low-usage Miles cards used almost only for travel.
    cand = np.setdiff1d(np.flatnonzero((product == "MILES") & (ctype == 2)), elsewhere)
    decoys = rng.choice(cand, 100, replace=False)
    prefs[np.ix_(decoys, everyday)] *= 0.01
    prefs /= prefs.sum(1, keepdims=True)

    # Activation of new cards: months from opening to first purchase (np.inf = never).
    p_act = np.select([paused, channel == "Partner", channel == "Roadshow"], [0.48, 0.76, 0.70], 0.82)
    act = rng.random(n) < p_act
    lag = rng.choice(3, n, p=[0.55, 0.30, 0.15]).astype(float)
    late = ~act & (rng.random(n) < 0.2)
    lag = np.where(act, lag, np.where(late, rng.integers(3, 9, n), np.inf))
    first_active = np.where(new, open_idx + lag, -np.inf)

    miles = product == "MILES"
    high = miles & (base_spend >= np.quantile(base_spend[miles], 0.6))

    return dict(n=n, new=new, open_idx=open_idx, product=product, channel=channel, income=income,
                ctype=ctype, paused=paused, bt=bt, base_spend=base_spend, limit=limit, prefs=prefs,
                first_active=first_active, miles_high=high, elsewhere=elsewhere, decoys=decoys)


def _closures(rng, a):
    """Month of voluntary closure for each card (len(MONTHS) = still open)."""
    n, T = a["n"], len(MONTHS)
    change = list(MONTHS.astype(str)).index(REWARDS_CHANGE)
    fee_likely = a["base_spend"] * 12 < FEE_WAIVER_SPEND
    closed = np.full(n, T)
    for t in range(T):
        mob = t - a["open_idx"]
        at_risk = (mob >= 1) & (closed == T)
        h = np.where(a["ctype"] == 2, 0.012, 0.004)
        h = np.where(np.isposinf(a["first_active"]) & (mob >= 6), 0.03, h)            # never activated
        h = np.where((mob % 12 == 0) & fee_likely, h * 4, h)                          # annual fee month
        if t >= change:                                                               # planted 2
            h = np.where(a["miles_high"], h * (5 if t - change < 4 else 2.5), h)
        closed[at_risk & (rng.random(n) < h)] = t
    return closed


def _simulate(rng, a, closed):
    n, T, K = a["n"], len(MONTHS), len(CATEGORIES)
    change = list(MONTHS.astype(str)).index(REWARDS_CHANGE)
    decays = rng.random(n) < 0.75
    # Customers who will close usually drift away over the five months before (closure month = 0).
    decay_spend = {4: 0.8, 3: 0.65, 2: 0.5, 1: 0.35, 0: 0.2}
    decay_active = {4: 0.95, 3: 0.9, 2: 0.8, 1: 0.65, 0: 0.5}
    season = {12: 1.18, 11: 1.05, 1: 0.95, 2: 0.92, 6: 1.05}

    pay_frac = rng.uniform(0.05, 0.35, n)
    miss_p = np.choose(a["ctype"], [0.004, 0.025, 0.01])
    carried = np.where(a["ctype"] == 1, rng.uniform(0.2, 0.7, n) * a["limit"], 0.0)
    carried = np.where(a["new"], 0.0, carried)
    bt_amount = np.minimum(rng.uniform(3_000, 8_000, n), 0.8 * a["limit"])
    dpd = np.zeros(n, int)
    late_next = np.zeros(n)
    charged_off = np.full(n, T)
    spend_hist = np.zeros((n, T))

    st_rows, sp_rows = [], []
    for t in range(T):
        mob = t - a["open_idx"]
        alive = (mob >= 0) & (t <= closed) & (t <= charged_off) & (charged_off == T)
        to_close = closed - t                                       # months before closure

        active_p = TYPE_ACTIVE[a["ctype"]].copy()
        mult = np.full(n, season.get(MONTHS[t].month, 1.0)) * np.exp(rng.normal(0, 0.25, n))
        for k in decay_spend:
            hit = decays & (closed < T) & (to_close == k)
            active_p = np.where(hit, active_p * decay_active[k], active_p)
            mult = np.where(hit, mult * decay_spend[k], mult)
        if t >= change:
            mult = np.where(a["miles_high"], mult * 0.85, mult)    # spend moved to other cards
        active_p = np.where(t < a["first_active"], 0.0, np.where(t == a["first_active"], 1.0, active_p))
        active = alive & (rng.random(n) < active_p)

        lam = (a["base_spend"] * mult)[:, None] * a["prefs"] / TICKET
        counts = rng.poisson(lam) * active[:, None]
        amounts = counts * TICKET * np.exp(rng.normal(-0.045, 0.3, (n, K)))

        # Balances: interest on last month's revolving balance, purchases, fees, then the payment.
        in_bt = a["bt"] & (mob >= 0) & (mob < 6)
        carried = np.where(a["bt"] & (mob == 0), bt_amount, carried)
        interest = np.where(in_bt, 0.0, carried * APR / 12)
        room = np.maximum(a["limit"] * 1.05 - carried - interest, 0)
        spend = amounts.sum(1)
        scale = np.where(spend > room, room / np.maximum(spend, 1e-9), 1.0)
        amounts *= scale[:, None]
        counts = np.where(amounts < 0.5, 0, counts)                 # a maxed-out card cannot be used
        amounts = np.where(counts == 0, 0.0, amounts)
        spend = amounts.sum(1)
        spend_hist[:, t] = spend

        avail = np.minimum(t, 12)
        trailing = spend_hist[:, max(0, t - 12):t].sum(1)
        trailing = np.where(avail < 12, (trailing + a["base_spend"] * (12 - avail)), trailing)
        fee = np.where((mob > 0) & (mob % 12 == 0) & (trailing < FEE_WAIVER_SPEND), ANNUAL_FEE, 0.0)

        statement = carried + interest + spend + fee + late_next
        min_pay = np.minimum(np.maximum(0.03 * statement, 50), statement)
        bt_after = a["bt"] & (mob >= 6)                                                # planted 4
        miss = np.where(bt_after, 0.05, miss_p)
        miss = np.where(dpd >= 1, np.where(bt_after, 0.65, 0.55), miss)     # once behind, often stays behind
        missed = (statement > 0) & (rng.random(n) < miss)
        pay = np.where(a["ctype"] == 1, np.maximum(min_pay, pay_frac * statement), statement)
        pay = np.where(missed, 0.0, np.minimum(pay, statement))
        revolving = statement - pay
        dpd = np.where(missed, dpd + 1, 0)
        co = alive & (dpd >= 6)
        charge_off = np.where(co, revolving, 0.0)

        idx = np.flatnonzero(alive)
        st_rows.append(pd.DataFrame({
            "account_id": idx + 1, "month": str(MONTHS[t]), "spend_sgd": spend[idx].round(2),
            "txns": counts[idx].sum(1), "statement_balance": statement[idx].round(2),
            "payment": pay[idx].round(2), "revolving_balance": np.where(co, 0, revolving)[idx].round(2),
            "interest_sgd": interest[idx].round(2), "annual_fee_sgd": fee[idx], "late_fee_sgd": late_next[idx],
            "dpd_count": dpd[idx], "charge_off_sgd": charge_off[idx].round(2), "credit_limit": a["limit"][idx]}))
        r, c = np.nonzero(counts * alive[:, None])
        sp_rows.append(pd.DataFrame({"account_id": r + 1, "month": str(MONTHS[t]),
                                     "category": np.array(CATEGORIES)[c], "txns": counts[r, c],
                                     "amount_sgd": amounts[r, c].round(2)}))

        charged_off = np.where(co, t, charged_off)
        late_next = np.where(missed & alive, LATE_FEE, 0.0)
        carried = np.where(alive, np.where(co, 0.0, revolving), carried)
        carried = np.where(t >= closed, 0.0, carried)               # closing customers settle the balance

    return pd.concat(st_rows, ignore_index=True), pd.concat(sp_rows, ignore_index=True), charged_off


def generate(seed: int = SEED):
    rng = np.random.default_rng(seed)
    a = _accounts(rng)
    closed = _closures(rng, a)
    statements, spend, charged_off = _simulate(rng, a, closed)
    T = len(MONTHS)

    voluntary = (closed < T) & (closed < charged_off)
    end = np.where(voluntary, closed, charged_off)
    accounts = pd.DataFrame({
        "account_id": np.arange(1, a["n"] + 1),
        "product": a["product"],
        "channel": a["channel"],
        "open_month": [_month(i) for i in a["open_idx"]],
        "welcome_offer": (~a["paused"]).astype(int),
        "bt_promo": a["bt"].astype(int),
        "income_band": np.array(INCOME_BANDS)[a["income"]],
        "credit_limit": a["limit"],
        "closed_month": [(_month(e) if e < T else None) for e in end],
        "close_reason": np.where(voluntary, "voluntary", np.where(charged_off < T, "charge_off", None)),
    })
    ids = accounts.account_id.to_numpy()
    truth = Truth(
        paused_offer=list(ids[a["paused"]]),
        miles_high_spenders=list(ids[a["miles_high"]]),
        everyday_elsewhere=list(ids[np.sort(a["elsewhere"])]),
        decoys=list(ids[np.sort(a["decoys"])]),
        bt_promo=list(ids[a["bt"]]),
        closures={int(i): _month(c) for i, c in zip(ids[voluntary], closed[voluntary])},
    )
    tables = {"accounts": accounts, "statements": statements, "spend": spend,
              "products": pd.DataFrame({"product": list(PRODUCTS), "product_name": list(PRODUCTS.values())})}
    return tables, truth


def to_sqlite(tables: dict) -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    for name, df in tables.items():
        df.to_sql(name, con, index=False, chunksize=200_000)
    con.executescript("""
        CREATE INDEX ix_statements ON statements (account_id, month);
        CREATE INDEX ix_statements_month ON statements (month);
        CREATE INDEX ix_spend ON spend (account_id, month);
        CREATE INDEX ix_spend_month ON spend (month);
        CREATE INDEX ix_accounts ON accounts (account_id);
    """)
    return con


if __name__ == "__main__":
    import time
    t0 = time.time()
    tables, truth = generate()
    for k, v in tables.items():
        print(f"{k:11s} {len(v):>10,} rows")
    print(f"generated in {time.time() - t0:.1f}s")
