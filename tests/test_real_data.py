"""Checks against the committed predictions and, when present, the downloaded SEC data."""
import json
from pathlib import Path

import pandas as pd
import pytest
from sklearn.metrics import brier_score_loss, roc_auc_score

from fund_fate.features import FEATURES, add_features, dataset_path, labels_as_of, load_register

ROOT = Path(__file__).resolve().parents[1]
INTERIM = ROOT / "data" / "interim"
needs_data = pytest.mark.skipif(not (INTERIM / "panel.parquet").exists(),
                                reason="raw SEC data not downloaded")


@pytest.mark.parametrize("name", ["holdout", "holdout_corrected"])
def test_committed_predictions_reproduce_the_reported_scores(name):
    pred = pd.read_csv(ROOT / "results" / f"{name}_predictions.csv.gz")
    want = json.load(open(ROOT / "results" / f"{name}.json"))
    assert len(pred) == want["n"]
    assert not pred.duplicated(["series", "fy"]).any()
    for model, s in want["scores"].items():
        assert roc_auc_score(pred.y, pred[model]) == pytest.approx(s["auc"], abs=2e-4)
        assert brier_score_loss(pred.y, pred[model]) == pytest.approx(s["brier"], abs=2e-4)


def test_app_shows_the_frozen_holdout_result():
    app = json.load(open(ROOT / "web" / "data.json"))
    assert app["holdout"] == json.load(open(ROOT / "results" / "holdout.json"))


def test_app_riskiest_tenth_matches_the_committed_predictions():
    app = json.load(open(ROOT / "web" / "data.json"))["practice"]
    pred = pd.read_csv(ROOT / "results" / "holdout_predictions.csv.gz")
    top = sum(g.nlargest(len(g) // 10, "boosted trees").y.sum() for _, g in pred.groupby("fy"))
    assert app["boosted trees"]["top"] == top
    assert app["gone"] == pred.y.sum()


@needs_data
def test_inputs_ignore_filings_after_the_decision_year():
    panel = pd.read_parquet(INTERIM / "panel.parquet")
    ret = pd.read_parquet(INTERIM / "returns.parquet")
    reg = load_register()
    cut = 2019
    cols = [f for f in FEATURES if f not in ("family", "cik")]

    def inputs(panel, ret, reg):
        p = add_features(panel, ret, reg, corrected=True)
        return p[p.fy <= cut].set_index(["series", "fy"])[cols].sort_index()

    full = inputs(panel, ret, reg)
    past = inputs(panel[panel.fy <= cut], ret[ret.ret_fy <= cut], reg[reg.reg <= cut])
    pd.testing.assert_frame_equal(full, past)


@needs_data
def test_training_labels_ignore_filings_after_the_cutoff():
    p = pd.read_parquet(dataset_path(corrected=True))
    cut = 2019
    full = labels_as_of(p, cut, corrected=True)
    past = p[p.fy <= cut].copy()
    past.loc[past.moved_year > cut, "moved_year"] = float("nan")
    pd.testing.assert_series_equal(full[past.index], labels_as_of(past, cut, corrected=True))
