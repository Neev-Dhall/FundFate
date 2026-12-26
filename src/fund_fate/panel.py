"""One row per fund (SEC series) per year in which it published a prospectus."""
import glob

import numpy as np
import pandas as pd

from .extract import INTERIM

DATA_THROUGH = pd.Timestamp("2026-11-30")
FEES = {
    "ExpensesOverAssets": "gross", "NetExpensesOverAssets": "net",
    "ManagementFeesOverAssets": "mgmt", "DistributionAndService12b1FeesOverAssets": "d12b1",
    "OtherExpensesOverAssets": "other", "FeeWaiverOrReimbursementOverAssets": "waiver",
    "AcquiredFundFeesAndExpensesOverAssets": "acquired", "PortfolioTurnoverRate": "turnover",
    "MaximumSalesChargeImposedOnPurchasesOverOfferingPrice": "load",
    "BarChartHighestQuarterlyReturn": "best_q", "BarChartLowestQuarterlyReturn": "worst_q",
}


def load_raw():
    num = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(INTERIM / "num_*.parquet")))])
    sub = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(INTERIM / "sub_*.parquet")))])
    sub = sub.drop_duplicates("adsh")
    sub["filed"] = pd.to_datetime(sub.filed, format="%Y%m%d", errors="coerce")
    num = num.merge(sub[["adsh", "filed", "cik", "name", "form"]], on="adsh")
    num = num[num.value.notna() & num.filed.notna()]
    num["fy"] = num.filed.dt.year
    return num, sub


def is_index(measure: pd.Series) -> pd.Series:
    m = measure.fillna("")
    tax = m.str.contains("tax", case=False) & ~m.str.contains("index|reflects", case=False)
    return (m != "") & ~tax & (m != "ReturnBeforeTaxes")


def build_panel(num: pd.DataFrame) -> pd.DataFrame:
    s = num[num.series.notna()]
    seen = s.groupby(["series", "fy"]).agg(
        cik=("cik", "first"), family=("name", "first"), filed=("filed", "min"),
        n_classes=("class", "nunique"), n_filings=("adsh", "nunique")).reset_index()
    supp = s[s.form == "497"].groupby(["series", "fy"]).adsh.nunique().rename("n_supplements")
    seen = seen.merge(supp.reset_index(), on=["series", "fy"], how="left")
    seen["n_supplements"] = seen.n_supplements.fillna(0)

    fees = s[s.tag.isin(FEES) & s.value.between(-1, 50)].copy()
    fees["k"] = fees.tag.map(FEES)
    g = fees.groupby(["series", "fy", "k"]).value
    wide = pd.concat({"min": g.min().unstack(), "max": g.max().unstack(),
                      "med": g.median().unstack()}, axis=1)
    wide.columns = [f"{k}_{a}" for a, k in wide.columns]
    keep = ["gross_min", "gross_max", "net_min", "net_max", "mgmt_med", "d12b1_max",
            "other_med", "waiver_min", "acquired_med", "turnover_med", "load_max",
            "best_q_med", "worst_q_med"]
    seen = seen.merge(wide[keep].reset_index(), on=["series", "fy"], how="left")

    # Bar-chart calendar-year returns, as first published.
    bar = s[(s.tag == "AnnlRtrPct") & s.year.notna() & s.value.between(-1, 10)]
    bar = bar[bar.year < bar.fy + 1].sort_values("filed")
    ret = bar.groupby(["series", "year"]).agg(ret=("value", "first"), ret_fy=("fy", "first")).reset_index()

    # Trailing returns of the fund and of the indexes it compares itself with.
    avg = s[(s.tag == "AvgAnnlRtrPct") & s.qtrs.isin([4, 20, 40]) & s.value.between(-1, 10)]
    idx = avg[is_index(avg.measure)]
    own = avg[avg.measure.isna() | (avg.measure == "ReturnBeforeTaxes")]
    for name, d in (("idx", idx), ("own", own)):
        g = d.groupby(["series", "fy", "qtrs"]).value
        w = pd.concat({"max": g.max().unstack(), "min": g.min().unstack()}, axis=1)
        w.columns = [f"{name}{int(q) // 4}_{a}" for a, q in w.columns]
        seen = seen.merge(w.reset_index(), on=["series", "fy"], how="left")
    n_idx = idx.groupby(["series", "fy"]).measure.nunique().rename("n_idx").reset_index()
    seen = seen.merge(n_idx, on=["series", "fy"], how="left")

    seen = seen.sort_values(["series", "fy"])
    seen["first_fy"] = seen.groupby("series").fy.transform("min")
    seen["last_fy"] = seen.groupby("series").fy.transform("max")
    seen["last_filed"] = s.groupby("series").filed.max().reindex(seen.series).to_numpy()
    seen["family_funds"] = seen.groupby(["cik", "fy"]).series.transform("nunique")
    return seen, ret


if __name__ == "__main__":
    num, sub = load_raw()
    panel, ret = build_panel(num)
    panel.to_parquet(INTERIM / "panel.parquet", index=False)
    ret.to_parquet(INTERIM / "returns.parquet", index=False)
    print(len(panel), panel.series.nunique(), len(ret))
    print(panel.groupby("fy").agg(n=("series", "size"), gross=("gross_min", "median"),
                                  has_idx=("idx1_max", lambda x: x.notna().mean()),
                                  has_own=("own1_max", lambda x: x.notna().mean()),
                                  last=("last_fy", lambda x: np.mean(x == x.name))).round(3))
