"""Point-in-time features and outcome labels.

Decision point: the end of calendar year `fy`, for every fund that published a
prospectus that year.  Outcome: the fund publishes no prospectus after `fy + 2`.
"""
import glob
import re

import sys

import numpy as np
import pandas as pd

from .extract import INTERIM, ROOT

HORIZON = 2
LAST_FULL_YEAR = 2025
KEYWORDS = {
    "kw_index": r"\bindex|s&p 500|russell \d|\betf\b|exchange.traded",
    "kw_target": r"target|retirement|20[2-7][05]\b|lifecycle|lifestyle|allocation",
    "kw_bond": r"bond|income|treasury|municipal|tax.(?:free|exempt)|duration|credit|yield",
    "kw_money": r"money market|cash|liquidity|government reserves",
    "kw_intl": r"international|global|emerging|world|europe|asia|china|japan|foreign",
    "kw_small": r"small|micro|mid.?cap",
    "kw_growth": r"growth",
    "kw_value": r"value|dividend",
    "kw_alt": r"long.short|alternative|managed futures|strateg|multi|hedg|leverag|inverse"
              r"|[23]x|ultra|bear|bull|commodit|real estate|sector|opportunit",
    "kw_vip": r"\bvip\b|variable|portfolio|\bvit\b|insurance|\bva\b",
}
FEATURES = [
    "gross_min", "gross_max", "net_min", "mgmt_med", "d12b1_max", "other_med", "waiver",
    "acquired_med", "turnover_med", "load_max", "best_q_med", "worst_q_med", "n_classes",
    "class_change", "family_funds", "family_growth", "family_gone", "years_seen", "bar_n",
    "bar_sd", "bar_min", "bar_mean", "bar_last", "ex1", "ex5", "ex10", "own1", "n_idx",
    "fee_change", "has_ticker", "named", "n_filings", "n_supplements", *KEYWORDS,
]
GROUPS = {
    "Fees": ["gross_min", "gross_max", "net_min", "mgmt_med", "d12b1_max", "other_med",
             "waiver", "acquired_med", "load_max", "fee_change"],
    "Past returns": ["bar_sd", "bar_min", "bar_mean", "bar_last", "ex1", "ex5", "ex10",
                     "own1", "best_q_med", "worst_q_med", "n_idx"],
    "Age and size": ["years_seen", "bar_n", "n_classes", "class_change", "has_ticker", "named",
                     "n_filings", "n_supplements"],
    "Fund family": ["family_funds", "family_growth", "family_gone"],
    "Type of fund": ["turnover_med", *KEYWORDS],
}


def norm_name(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def load_register() -> pd.DataFrame:
    rows = []
    for f in sorted(glob.glob(str(ROOT / "data" / "raw" / "series" / "*.csv"))):
        d = pd.read_csv(f, dtype=str, encoding="utf-8-sig", encoding_errors="replace",
                        on_bad_lines="skip")
        d = d.iloc[:, :9]
        d.columns = ["file_num", "cik", "entity", "org_type", "series", "series_name",
                     "class_id", "class_name", "ticker"]
        d["reg"] = int(f.split("/")[-1][:4])
        rows.append(d)
    r = pd.concat(rows)
    return r[r.series.fillna("").str.startswith("S")]


def moved_series(reg: pd.DataFrame) -> pd.DataFrame:
    """Funds whose name carries on under a new SEC series number (a reorganisation)."""
    n = reg.assign(n=reg.series_name.map(norm_name))
    span = n.groupby(["series", "n"]).reg.agg(["min", "max"]).reset_index()
    span = span[span.n.str.len() > 8]
    j = span.merge(span, on="n", suffixes=("", "_new"))
    j = j[(j.series != j.series_new) & (j.min_new > j["min"])
          & (j.min_new >= j["max"] - 1) & (j.min_new <= j["max"] + 2)]
    return j.groupby("series").min_new.min().rename("moved_year").reset_index()


def add_features(panel: pd.DataFrame, ret: pd.DataFrame, reg: pd.DataFrame,
                 corrected: bool = False) -> pd.DataFrame:
    p = panel[panel.fy >= 2011].copy()
    ret = ret[ret.ret_fy <= ret.year + 2]
    h = p[["series", "fy"]].merge(ret, on="series")
    h = h[h.year < h.fy].sort_values("year")
    if corrected:
        # The frozen pipeline kept a past year's return even when it was first published
        # in a prospectus after the decision year.
        h = h[h.ret_fy <= h.fy]
    g = h.groupby(["series", "fy"]).ret
    bars = pd.DataFrame({"bar_n": g.size(), "bar_sd": g.std(), "bar_min": g.min(),
                         "bar_mean": g.mean(), "bar_last": g.last()}).reset_index()
    p = p.merge(bars, on=["series", "fy"], how="left")
    p["bar_n"] = p.bar_n.fillna(0)
    for k in (1, 5, 10):
        p[f"ex{k}"] = p[f"own{k}_max"] - p[f"idx{k}_max"]
    p["own1"] = p.own1_max
    p["waiver"] = p.waiver_min.fillna(0).abs()
    p = p.sort_values(["series", "fy"])
    prev = p.groupby("series")
    p["years_seen"] = prev.cumcount()
    p["fee_change"] = p.gross_min - prev.gross_min.shift()
    p["class_change"] = p.n_classes - prev.n_classes.shift()

    fam = p.groupby(["cik", "fy"]).series.nunique().rename("n").reset_index()
    fam_prev = fam.assign(fy=fam.fy + 1).rename(columns={"n": "n_prev"})
    p = p.merge(fam_prev, on=["cik", "fy"], how="left")
    p["family_growth"] = p.family_funds / p.n_prev - 1
    # Share of the family's funds seen in the previous two years that have not filed this year.
    seen = p[["cik", "series", "fy"]]
    recent = pd.concat([seen.assign(fy=seen.fy + k) for k in (1, 2)]).drop_duplicates()
    recent = recent.merge(seen.assign(alive=1), on=["cik", "series", "fy"], how="left")
    gone = (1 - recent.alive.fillna(0)).groupby([recent.cik, recent.fy]).mean()
    p = p.merge(gone.rename("family_gone").reset_index(), on=["cik", "fy"], how="left")

    # Name and ticker as listed in the latest SEC register dated before the decision year,
    # so that nothing learned later can leak in.
    per = reg.groupby(["series", "reg"]).agg(
        fund=("series_name", "first"),
        has_ticker=("ticker", lambda t: int(t.notna().any()))).reset_index()
    p["fy"] = p.fy.astype("int64")
    per["reg"] = per.reg.astype("int64")
    p = pd.merge_asof(p.sort_values("fy"), per.sort_values("reg"), left_on="fy",
                      right_on="reg", by="series", allow_exact_matches=False)
    low = p.fund.fillna("").str.lower()
    for k, pat in KEYWORDS.items():
        p[k] = low.str.contains(pat, regex=True).astype(int)
    p["named"] = p.fund.notna().astype(int)
    display = reg.sort_values("reg").groupby("series").series_name.last().rename("fund_now")
    p = p.merge(display.reset_index(), on="series", how="left")
    p["fund"] = p.fund.fillna(p.fund_now)
    p = p.sort_values(["series", "fy"]).reset_index(drop=True)
    p = p.merge(moved_series(reg), on="series", how="left")
    return p


def labels_as_of(p: pd.DataFrame, year: int, corrected: bool = False) -> pd.Series:
    """1 if, using only filings up to `year`, the fund published nothing after fy + HORIZON."""
    known = p[p.fy <= year]
    last = known.groupby("series").fy.max()
    last = p.series.map(last)
    y = (last <= p.fy + HORIZON).astype(float)
    # The frozen pipeline let a register dated one year after `year` mark a fund as moved.
    moved = (p.moved_year.notna() & (p.moved_year <= year + (0 if corrected else 1))
             & (p.moved_year >= last - 1))
    y[moved] = 0.0
    y[(p.fy + HORIZON + 1 > year)] = np.nan
    return y


def dataset_path(corrected: bool = False):
    return INTERIM / ("dataset_corrected.parquet" if corrected else "dataset.parquet")


def build(corrected: bool = False) -> pd.DataFrame:
    panel = pd.read_parquet(INTERIM / "panel.parquet")
    ret = pd.read_parquet(INTERIM / "returns.parquet")
    reg = load_register()
    p = add_features(panel, ret, reg, corrected)
    # The 2026 filings (January to November) are used only to confirm absence.
    p["y"] = labels_as_of(p, LAST_FULL_YEAR + 1).where(p.fy + HORIZON < LAST_FULL_YEAR)
    return p


if __name__ == "__main__":
    corrected = "corrected" in sys.argv
    p = build(corrected)
    p.to_parquet(dataset_path(corrected), index=False)
    print(len(p), p.groupby("fy").y.agg(["mean", "count"]).round(3).T.to_string())
    print(p[FEATURES].isna().mean().round(2).to_dict())
