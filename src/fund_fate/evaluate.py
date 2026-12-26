"""Walk-forward evaluation: train on what was known at the end of year F, test on year F."""
import json
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, roc_auc_score

from .extract import INTERIM, ROOT
from .features import HORIZON, dataset_path, labels_as_of
from .models import CANDIDATES

DEV = [2015, 2016, 2017, 2018, 2019]
HOLDOUT = [2020, 2021, 2022]


def training_set(p: pd.DataFrame, year: int, corrected: bool = False) -> pd.DataFrame:
    tr = p[p.fy + HORIZON + 1 <= year].copy()
    tr["y_known"] = labels_as_of(p, year, corrected)[tr.index]
    return tr[tr.y_known.notna()]


def run(p: pd.DataFrame, years, models=CANDIDATES, corrected: bool = False) -> pd.DataFrame:
    out = []
    for year in years:
        tr, te = training_set(p, year, corrected), p[p.fy == year]
        res = te[["series", "cik", "fy", "y"]].copy()
        for name, make in models.items():
            res[name] = make().fit(tr, tr.y_known).predict_proba(te)[:, 1]
        out.append(res)
    return pd.concat(out)


def scores(res: pd.DataFrame, names) -> pd.DataFrame:
    rows = {}
    for n in names:
        rows[n] = {"auc": roc_auc_score(res.y, res[n]), "brier": brier_score_loss(res.y, res[n])}
    return pd.DataFrame(rows).T


def bootstrap_gain(res, model, base, n=1000, seed=20261226):
    """95% intervals for the gain over `base`, resampling whole fund families."""
    rng = np.random.default_rng(seed)
    groups = [g for _, g in res.groupby("cik")]
    auc, skill = [], []
    for _ in range(n):
        s = pd.concat([groups[i] for i in rng.integers(0, len(groups), len(groups))])
        if s.y.nunique() < 2:
            continue
        auc.append(roc_auc_score(s.y, s[model]) - roc_auc_score(s.y, s[base]))
        skill.append(1 - brier_score_loss(s.y, s[model]) / brier_score_loss(s.y, s[base]))
    return {"auc_gain": [float(x) for x in np.percentile(auc, [2.5, 97.5])],
            "brier_skill": [float(x) for x in np.percentile(skill, [2.5, 97.5])]}


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "dev"
    corrected = "corrected" in sys.argv[2:]
    tag = f"{which}_corrected" if corrected else which
    p = pd.read_parquet(dataset_path(corrected))
    res = run(p, DEV if which == "dev" else HOLDOUT, corrected=corrected)
    names = list(CANDIDATES)
    print(scores(res, names).round(4))
    for year, g in res.groupby("fy"):
        print(year, len(g), round(g.y.mean(), 3), scores(g, names).auc.round(3).to_dict())
    res.to_parquet(INTERIM / f"{tag}_predictions.parquet", index=False)
    (ROOT / "results").mkdir(exist_ok=True)
    out = {"n": len(res), "gone_rate": round(float(res.y.mean()), 4),
           "scores": scores(res, names).round(4).to_dict("index"),
           "by_year": {int(y): scores(g, names).round(4).to_dict("index")
                       for y, g in res.groupby("fy")}}
    for base in ("fees only", "age and family", "logistic"):
        out[f"gain_vs_{base.replace(' ', '_')}"] = bootstrap_gain(res, "boosted trees", base)
        print(base, out[f"gain_vs_{base.replace(' ', '_')}"])
    json.dump(out, open(ROOT / "results" / f"{tag}.json", "w"), indent=1)
