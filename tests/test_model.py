"""The attrition model beats chance out of time, uses no future data, and value targeting beats risk alone."""
import pandas as pd

import cards_data as data
from cards import analysis as an
from cards import model as md


def test_model_ranks_closers_out_of_time(result):
    ev = result["model"]["evaluation"]["Gradient boosting"]
    assert ev["auc"] >= 0.70
    assert ev["capture_10"] >= 0.25          # at least 2.5x a random pick


def test_features_use_no_data_after_the_snapshot(result):
    snap = md.TEST_SNAPSHOT
    full = md.snapshot(result["con"], snap)
    t = result["tables"]
    cut = {**t, "statements": t["statements"][t["statements"].month <= snap],
           "spend": t["spend"][t["spend"].month <= snap]}
    trimmed = md.snapshot(an.prepare(data.to_sqlite(cut)), snap)
    cols = ["account_id", *md.FEATURES]
    pd.testing.assert_frame_equal(full[cols].reset_index(drop=True), trimmed[cols].reset_index(drop=True))


def test_value_targeting_beats_risk_alone(result):
    t = result["model"]["test_targeting"]["table"]
    assert t.at["Expected value rule", "net_value"] > t.at["Highest risk, same number", "net_value"]
    assert t.at["Expected value rule", "net_value"] > t.at["Random, same number", "net_value"]
