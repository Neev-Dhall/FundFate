"""Pull the numbers we need out of the SEC risk/return summary data sets."""
import io
import sys
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"

NUM_TAGS = {
    "AvgAnnlRtrPct", "AnnlRtrPct", "ExpensesOverAssets", "NetExpensesOverAssets",
    "ManagementFeesOverAssets", "DistributionAndService12b1FeesOverAssets",
    "OtherExpensesOverAssets", "FeeWaiverOrReimbursementOverAssets",
    "AcquiredFundFeesAndExpensesOverAssets", "PortfolioTurnoverRate",
    "MaximumSalesChargeImposedOnPurchasesOverOfferingPrice",
    "MaximumDeferredSalesChargeOverOfferingPrice",
    "BarChartHighestQuarterlyReturn", "BarChartLowestQuarterlyReturn",
}
NUM_COLS = ["adsh", "tag", "ddate", "qtrs", "series", "class", "measure", "iprx", "value"]
TXT_TAGS = {"StrategyNarrativeTextBlock", "ObjectivePrimaryTextBlock"}
TXT_COLS = ["adsh", "tag", "series", "class", "value"]


OLD_AVG = {"AverageAnnualReturnYear01": 4, "AverageAnnualReturnYear05": 20,
           "AverageAnnualReturnYear10": 40}


def _normalise(num: pd.DataFrame) -> pd.DataFrame:
    """Map the pre-2024 tag names onto the current ones and add the return year."""
    num["year"] = pd.NA
    old_bar = num.tag.str.fullmatch(r"AnnualReturn\d{4}")
    num.loc[old_bar, "year"] = num.tag[old_bar].str[-4:]
    num.loc[old_bar, "tag"] = "AnnlRtrPct"
    new_bar = (num.tag == "AnnlRtrPct") & ~old_bar
    num.loc[new_bar, "year"] = num.ddate[new_bar].str[:4]
    old_avg = num.tag.isin(OLD_AVG)
    num.loc[old_avg, "qtrs"] = num.tag[old_avg].map(OLD_AVG)
    num.loc[old_avg, "tag"] = "AvgAnnlRtrPct"
    num["year"] = pd.to_numeric(num.year, errors="coerce").astype("Int64")
    return num


def _read(z, name, cols, tags):
    parts = []
    with z.open(name) as f:
        for chunk in pd.read_csv(
            io.TextIOWrapper(f, encoding="utf-8", errors="replace"), sep="\t",
            usecols=cols, dtype=str, chunksize=500_000, quoting=3, on_bad_lines="skip",
        ):
            keep = chunk.tag.isin(tags) | chunk.tag.str.match(r"A(?:verageA)?nnualReturn(?:\d{4}|Year\d\d)$")
            parts.append(chunk[keep])
    return pd.concat(parts, ignore_index=True)


def extract(path: Path) -> None:
    stem = path.name.replace("_rr1.zip", "")
    with zipfile.ZipFile(path) as z:
        sub = pd.read_csv(z.open("sub.tsv"), sep="\t", dtype=str, quoting=3,
                          usecols=["adsh", "cik", "name", "form", "filed", "effdate"])
        num = _read(z, "num.tsv", NUM_COLS, NUM_TAGS)
        txt = _read(z, "txt.tsv", TXT_COLS, TXT_TAGS)
    num["value"] = pd.to_numeric(num.value, errors="coerce")
    num["qtrs"] = pd.to_numeric(num.qtrs, errors="coerce")
    num = _normalise(num)
    num["iprx"] = pd.to_numeric(num.iprx, errors="coerce")
    txt["value"] = txt.value.str.slice(0, 6000)
    for name, df in (("sub", sub), ("num", num), ("txt", txt)):
        df.to_parquet(INTERIM / f"{name}_{stem}.parquet", index=False)
    print(stem, len(sub), len(num), len(txt), flush=True)


if __name__ == "__main__":
    INTERIM.mkdir(parents=True, exist_ok=True)
    for p in sorted(RAW.glob("*_rr1.zip")):
        if sys.argv[1:] and p.name.split("_")[0] not in sys.argv[1:]:
            continue
        extract(p)
