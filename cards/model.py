"""Attrition model and retention targeting.

Question: which open cards will the customer close in the next three months, and which of them are worth
a retention offer? Trained on three quarterly snapshots, tested out of time on a later snapshot, then used
to score the cards open at the end of the period.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import cards_data as data
from cards.analysis import account_value, month_add, query

# macOS Accelerate BLAS raises spurious "encountered in matmul" warnings with finite inputs.
warnings.filterwarnings("ignore", message=".*encountered in matmul", category=RuntimeWarning)

TRAIN_SNAPSHOTS = ["2025-09", "2025-12", "2026-03"]
TEST_SNAPSHOT = "2026-06"
SCORE_SNAPSHOT = data.AS_OF
SAVE_RATE = 0.30          # share of would-be closers a retention offer keeps (assumption)
OFFER_COST = 40.0         # SGD per card offered (assumption)
LIFETIME_YEARS = 3        # value at risk = 3 years of the card's current annual contribution (assumption)

FEATURES = {
    "tenure_months": "Months since the card was opened",
    "log_spend_3m": "Spend, last 3 months (log)",
    "spend_trend": "Spend trend: last 3 months vs the 3 before (log ratio)",
    "log_spend_12m": "Spend, last 12 months (log)",
    "txns_3m": "Transactions, last 3 months",
    "active_months_6m": "Months with spend, last 6",
    "revolving_months_6m": "Months revolving a balance, last 6",
    "months_since_spend": "Months since the last purchase",
    "categories_6m": "Merchant categories used, last 6 months",
    "everyday_share_6m": "Everyday share of spend, last 6 months",
    "utilisation": "Balance / credit limit",
    "dpd_count": "Missed payments in a row",
    "fee_due_3m": "Annual fee due in the next 3 months and not waived",
    "product_cashback": "Product: Everyday Cashback",
    "product_miles": "Product: Travel Miles",
    "product_rewards": "Product: Online Rewards",
}


def snapshot(con, snap: str) -> pd.DataFrame:
    p = dict(snapshot=snap, m2=month_add(snap, -2), m3=month_add(snap, -3), m5=month_add(snap, -5),
             m11=month_add(snap, -11), h1=month_add(snap, 1), h3=month_add(snap, 3))
    df = query(con, "08_attrition_features", **p)
    df["log_spend_3m"] = np.log1p(df.spend_3m)
    df["log_spend_12m"] = np.log1p(df.spend_12m)
    df["spend_trend"] = np.log1p(df.spend_3m) - np.log1p(df.spend_prev_3m)
    to_anniversary = (12 - df.tenure_months % 12) % 12
    df["fee_due_3m"] = (to_anniversary.between(1, 3) & (df.spend_12m < data.FEE_WAIVER_SPEND)).astype(int)
    for prod in data.PRODUCTS:
        df[f"product_{prod.lower()}"] = (df["product"] == prod).astype(int)
    return df


def fit(train: pd.DataFrame) -> dict:
    X, y = train[list(FEATURES)], train.closed_next_3m
    with np.errstate(all="ignore"):       # spurious matmul warnings from macOS Accelerate; inputs are finite
        lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(X, y)
    gbm = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
                                         min_samples_leaf=40, l2_regularization=1.0, random_state=0).fit(X, y)
    return {"Gradient boosting": gbm, "Logistic regression": lr}


def capture(y: pd.Series, score: np.ndarray, share: float) -> float:
    """Share of all closers found in the top `share` of cards ranked by score."""
    k = int(round(len(y) * share))
    top = np.argsort(-score, kind="stable")[:k]
    return y.to_numpy()[top].sum() / y.sum()


def gains(y: pd.Series, score: np.ndarray, points: int = 101) -> pd.DataFrame:
    order = np.argsort(-score, kind="stable")
    hits = np.cumsum(y.to_numpy()[order]) / y.sum()
    x = np.linspace(0, 1, points)
    idx = np.clip((x * len(y)).round().astype(int) - 1, 0, len(y) - 1)
    return pd.DataFrame({"share_targeted": x, "share_captured": np.where(x == 0, 0, hits[idx])})


def evaluate(models: dict, test: pd.DataFrame) -> dict:
    X, y = test[list(FEATURES)], test.closed_next_3m
    out = {}
    for name, m in models.items():
        s = m.predict_proba(X)[:, 1]
        out[name] = dict(auc=roc_auc_score(y, s), avg_precision=average_precision_score(y, s),
                         capture_10=capture(y, s, 0.10), capture_20=capture(y, s, 0.20), gains=gains(y, s),
                         score=s)
    return out


def drivers(model, test: pd.DataFrame, top: int = 6) -> pd.Series:
    r = permutation_importance(model, test[list(FEATURES)], test.closed_next_3m, scoring="roc_auc",
                               n_repeats=5, random_state=0)
    return pd.Series(r.importances_mean, index=list(FEATURES)).sort_values(ascending=False).head(top)


def with_value(con, df: pd.DataFrame, snap: str) -> pd.DataFrame:
    v = account_value(con, as_of=snap)[["account_id", "margin_sgd"]]
    df = df.merge(v, on="account_id", how="left")
    df["value_at_risk"] = LIFETIME_YEARS * df.margin_sgd.clip(lower=0).fillna(0)
    return df


def targeting(df: pd.DataFrame, p: np.ndarray, seed: int = 0) -> dict:
    """Expected-value rule: offer when p(close) x save rate x value at risk exceeds the offer cost.
    Compared with offering the same number of cards ranked by risk alone, and with a random pick.
    Realised value uses the actual closures in the test period, under the same save-rate assumption."""
    d = df.assign(p=p)
    d["expected_value"] = d.p * SAVE_RATE * d.value_at_risk - OFFER_COST
    picks = {"Expected value rule": d.expected_value > 0}
    n = int(picks["Expected value rule"].sum())
    picks["Highest risk, same number"] = d.p.rank(ascending=False, method="first") <= n
    rng = np.random.default_rng(seed)
    rand = np.zeros(len(d), bool)
    rand[rng.choice(len(d), n, replace=False)] = True
    picks["Random, same number"] = pd.Series(rand, index=d.index)
    rows = []
    for name, pick in picks.items():
        row = dict(strategy=name, cards=int(pick.sum()), offer_cost=OFFER_COST * pick.sum(),
                   expected_value=(d.p * SAVE_RATE * d.value_at_risk)[pick].sum() - OFFER_COST * pick.sum())
        if "closed_next_3m" in d:
            closers = pick & (d.closed_next_3m == 1)
            row["closers_reached"] = int(closers.sum())
            row["value_kept"] = SAVE_RATE * d.value_at_risk[closers].sum()
            row["net_value"] = row["value_kept"] - row["offer_cost"]
        rows.append(row)
    return dict(table=pd.DataFrame(rows).set_index("strategy"), scored=d, n=n)


def run(con) -> dict:
    train = pd.concat([snapshot(con, s) for s in TRAIN_SNAPSHOTS], ignore_index=True)
    test = snapshot(con, TEST_SNAPSHOT)
    models = fit(train)
    ev = evaluate(models, test)
    best = "Gradient boosting"
    test_v = with_value(con, test, TEST_SNAPSHOT)
    test_target = targeting(test_v, ev[best]["score"])

    score = with_value(con, snapshot(con, SCORE_SNAPSHOT), SCORE_SNAPSHOT)
    p_now = models[best].predict_proba(score[list(FEATURES)])[:, 1]
    now_target = targeting(score.drop(columns="closed_next_3m"), p_now)
    return dict(train=train, test=test, models=models, evaluation=ev, best=best,
                drivers=drivers(models[best], test), test_targeting=test_target, now_targeting=now_target)
