"""The simulated portfolio is deterministic and internally consistent."""
import numpy as np

import cards_data as data


def test_same_seed_same_data(result):
    tables, _ = data.generate()
    assert tables["statements"].spend_sgd.sum() == result["tables"]["statements"].spend_sgd.sum()
    assert len(tables["spend"]) == len(result["tables"]["spend"])


def test_spend_detail_adds_up_to_statements(result):
    st, sp = result["tables"]["statements"], result["tables"]["spend"]
    by_card_month = sp.groupby(["account_id", "month"]).amount_sgd.sum()
    merged = st.set_index(["account_id", "month"]).spend_sgd.to_frame().join(by_card_month).fillna(0)
    assert np.allclose(merged.spend_sgd, merged.amount_sgd, atol=0.05)


def test_balances_are_sane(result):
    st = result["tables"]["statements"]
    assert (st[["spend_sgd", "statement_balance", "payment", "revolving_balance", "interest_sgd"]] >= -0.01).all().all()
    assert (st.payment <= st.statement_balance + 0.01).all()
    assert st.month.between(str(data.MONTHS[0]), data.AS_OF).all()


def test_planted_groups_exist(result):
    truth = result["truth"]
    assert len(truth.paused_offer) > 300 and len(truth.bt_promo) > 150
    assert len(truth.everyday_elsewhere) > 200 and len(truth.decoys) == 100
    assert not set(truth.everyday_elsewhere) & set(truth.decoys)
