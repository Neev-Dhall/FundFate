import pandas as pd

from fund_fate.extract import _normalise
from fund_fate.features import labels_as_of, moved_series
from fund_fate.panel import is_index


def panel(rows):
    p = pd.DataFrame(rows, columns=["series", "fy"])
    p["moved_year"] = float("nan")
    return p


def test_label_is_gone_when_no_prospectus_after_two_years():
    p = panel([("A", 2015), ("A", 2016), ("B", 2015), ("B", 2019)])
    y = labels_as_of(p, 2020)
    assert y.tolist()[0] == 1.0  # A: last seen 2016 <= 2017
    assert y.tolist()[2] == 0.0  # B: seen again in 2019


def test_labels_use_nothing_after_the_cutoff_year():
    p = panel([("B", 2015), ("B", 2019)])
    assert labels_as_of(p, 2018).tolist()[0] == 1.0  # 2019 filing not yet known
    assert labels_as_of(p, 2019).tolist()[0] == 0.0


def test_recent_years_have_no_label_yet():
    p = panel([("A", 2016), ("A", 2018)])
    y = labels_as_of(p, 2018)
    assert pd.isna(y.tolist()[0]) and pd.isna(y.tolist()[1])


def test_same_name_under_new_series_is_a_move_not_a_closure():
    reg = pd.DataFrame({"series": ["S1", "S1", "S2", "S3"],
                        "series_name": ["Acme Growth Fund"] * 3 + ["Other Bond Fund"],
                        "reg": [2014, 2015, 2016, 2016]})
    m = moved_series(reg)
    assert m.series.tolist() == ["S1"] and m.moved_year.tolist() == [2016]
    p = panel([("S1", 2014), ("S1", 2015)])
    p["moved_year"] = 2016.0
    assert labels_as_of(p, 2020).tolist() == [0.0, 0.0]


def test_old_and_new_sec_tag_names_are_unified():
    num = pd.DataFrame({"tag": ["AnnualReturn2016", "AverageAnnualReturnYear05", "AnnlRtrPct"],
                        "ddate": ["20171031", "20171031", "20251231"], "qtrs": [0, 0, 4]})
    out = _normalise(num)
    assert out.tag.tolist() == ["AnnlRtrPct", "AvgAnnlRtrPct", "AnnlRtrPct"]
    assert out.year.tolist() == [2016, pd.NA, 2025] or out.year.fillna(0).tolist() == [2016, 0, 2025]
    assert out.qtrs.tolist()[1] == 20


def test_index_rows_are_told_apart_from_after_tax_rows():
    m = pd.Series([None, "AfterTaxesOnDistributions", "SP500Index", "ReturnBeforeTaxes",
                   "index_SP_500_reflects_no_deduction_for_fees_expenses_or_taxes"])
    assert is_index(m).tolist() == [False, False, True, False, True]
