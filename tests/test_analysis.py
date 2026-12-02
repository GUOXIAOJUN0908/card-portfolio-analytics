"""The analysis finds what was planted, and the SQL agrees with independent pandas calculations."""
import re

import pytest

import cards_data as data
from cards import report


def test_activation_gap_is_found(result):
    rates = result["activation"]["rates"]
    assert rates["digital_with_offer"] - rates["digital_paused"] > 0.25
    assert abs(rates["other_channels"] - rates["digital_with_offer"]) < 0.15     # other channels unaffected


def test_rewards_change_hits_miles_only(result):
    ch = result["change"]
    assert ch["MILES"]["ratio"] > 1.5
    assert ch["CASHBACK"]["ratio"] < 1.3 and ch["REWARDS"]["ratio"] < 1.3


def test_everyday_screen_finds_planted_cards_and_no_decoys(result):
    v = result["validation"]
    assert v["false_flags"] == 0 and v["decoys_flagged"] == 0
    assert v["everyday_recall"] >= 0.95


def test_balance_transfer_cohort_is_riskier(result):
    curves = result["vintage"]["curves"]
    bt, other = curves["Balance transfer promotion"], curves["Other new cards"]
    assert bt.ever_dpd30.iloc[-1] > 2.5 * other.ever_dpd30.iloc[-1]


def test_revolvers_carry_the_value(result):
    rev = result["segments"].loc["Revolver"]
    assert rev.margin_share > 2 * rev.card_share


def test_sql_agrees_with_pandas(result):
    st, a = result["tables"]["statements"], result["tables"]["accounts"]
    tr = result["trend"]
    spend = st.groupby("month").spend_sgd.sum()
    active = st.assign(active=st.spend_sgd > 0).groupby("month").active.mean()
    assert tr.spend_sgd.to_numpy() == pytest.approx(spend.reindex(tr.index).to_numpy())
    assert tr.active_rate.to_numpy() == pytest.approx(active.reindex(tr.index).to_numpy())
    closures = a[a.close_reason == "voluntary"].groupby("closed_month").size()
    assert tr.closures.sum() == closures.sum()


def test_every_report_placeholder_is_filled(result):
    template = (report.REPORTS / "report_template.md").read_text(encoding="utf-8")
    text = template.format_map(report.context(result))
    assert "{" not in text and "}" not in text
    assert not re.search(r"\bnan\b", text, re.IGNORECASE)
