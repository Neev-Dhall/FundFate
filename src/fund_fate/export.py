"""Train the final model on everything known at the end of 2025 and write the app's data."""
import json

import numpy as np
import pandas as pd

from .evaluate import bootstrap_gain, scores, training_set
from .extract import INTERIM, ROOT
from .features import FEATURES, GROUPS, HORIZON, LAST_FULL_YEAR, dataset_path, load_register
from .models import Boost

LABELS = {
    "gross_min": ["Yearly cost, cheapest class", "%"], "other_med": ["Other expenses", "%"],
    "mgmt_med": ["Management fee", "%"], "waiver": ["Fees waived by the manager", "%"],
    "turnover_med": ["Portfolio turnover", "%"], "ex5": ["5-year return minus benchmark", "%"],
    "bar_mean": ["Average yearly return", "%"], "bar_last": ["Last year's return", "%"],
    "n_classes": ["Share classes", ""], "family_funds": ["Funds in the family", ""],
    "family_gone": ["Family's funds gone in last 2 years", "%"],
    "years_seen": ["Years of prospectuses on file", ""],
}


def _tree(node, cols):
    if "leaf_value" in node:
        return round(node["leaf_value"], 6)
    return [cols.index(FEATURES[node["split_feature"]]) if cols else node["split_feature"],
            node["threshold"],
            # LightGBM reads a missing value as zero at nodes that saw none in training.
            int(node["default_left"]) if node["missing_type"] == "NaN" else 2,
            _tree(node["left_child"], cols), _tree(node["right_child"], cols)]


def _num(x, d=4):
    return None if pd.isna(x) else round(float(x), d)


def robustness(p, hold):
    reg26 = set(load_register().query("reg == 2026").series)
    h = hold.merge(p[["series", "fy", "years_seen", "family_funds", "kw_index", "family"]],
                   on=["series", "fy"])
    big = h.groupby("cik").size().idxmax()
    strict = h.assign(y=((h.y == 1) & ~h.series.isin(reg26)).astype(int))
    sets = {
        "All test funds": h,
        "Gone must also be missing from the SEC's 2026 register": strict,
        "Leaving out the largest fund family": h[h.cik != big],
        "Funds with at least 5 years on file": h[h.years_seen >= 5],
        "Funds with under 5 years on file": h[h.years_seen < 5],
        "Leaving out index funds and ETFs (by name)": h[h.kw_index == 0],
        "Families with 10 funds or fewer": h[h.family_funds <= 10],
    }
    out = []
    for name, s in sets.items():
        sc = scores(s, ["fees only", "boosted trees"])
        g = bootstrap_gain(s, "boosted trees", "fees only", n=400)
        out.append({"name": name, "n": len(s), "gone": _num(s.y.mean()),
                    "auc_fee": _num(sc.auc["fees only"]), "auc": _num(sc.auc["boosted trees"]),
                    "auc_gain": [_num(x) for x in g["auc_gain"]],
                    "skill": [_num(x) for x in g["brier_skill"]]})
    return out


def main():
    # Evidence comes from the frozen pipeline. The live model uses the corrected one.
    p = pd.read_parquet(dataset_path())
    live = pd.read_parquet(dataset_path(corrected=True))
    hold = pd.read_parquet(INTERIM / "holdout_predictions.parquet")
    fixed = pd.read_parquet(INTERIM / "holdout_corrected_predictions.parquet")
    dev = json.load(open(ROOT / "results" / "dev.json"))
    res = json.load(open(ROOT / "results" / "holdout.json"))
    res_fixed = json.load(open(ROOT / "results" / "holdout_corrected.json"))
    for name, d in (("holdout", hold), ("holdout_corrected", fixed)):
        d.round(5).to_csv(ROOT / "results" / f"{name}_predictions.csv.gz", index=False,
                          compression={"method": "gzip", "mtime": 0})

    last = p.groupby("series").fy.max()
    gone = hold[hold.y == 1]
    later = hold[gone.series.map(last).reindex(hold.index).fillna(-1) != hold.fy]
    extra = {
        "distinct_funds": int(hold.series.nunique()),
        "families": int(hold.cik.nunique()),
        "gone_at_once": _num((gone.series.map(last) == gone.fy).mean()),
        "auc_without_gone_at_once": _num(scores(later, ["boosted trees"]).auc.iloc[0]),
        "mean_shift": _num((hold["boosted trees"] - fixed["boosted trees"]).abs().mean()),
    }
    bars = ["bar_n", "bar_sd", "bar_min", "bar_mean", "bar_last"]
    diff = ~(p[bars].fillna(-9).round(9) == live[bars].fillna(-9).round(9)).all(axis=1)
    extra["inputs_changed"] = int(diff.sum())
    extra["inputs_changed_test"] = int(diff[p.fy.isin(hold.fy.unique())].sum())
    extra["rows"] = len(p)
    json.dump(extra, open(ROOT / "results" / "holdout_notes.json", "w"), indent=1)

    tr = training_set(live, LAST_FULL_YEAR, corrected=True)
    model = Boost(4).fit(tr, tr.y_known)
    booster = model.m.booster_
    dump = booster.dump_model()
    trees = [_tree(t["tree_structure"], None) for t in dump["tree_info"]]

    # Forecasts for funds with a 2025 prospectus, plus the 2022 test funds for the game.
    def rows(d, with_outcome):
        X = d[FEATURES]
        contrib = booster.predict(X, pred_contrib=True)
        prob = model.predict_proba(d)[:, 1]
        out = []
        for i, (_, r) in enumerate(d.iterrows()):
            groups = [round(float(sum(contrib[i, FEATURES.index(f)] for f in fs)), 3)
                      for fs in GROUPS.values()]
            out.append({"s": r.series, "n": r.fund if isinstance(r.fund, str) else r.series,
                        "f": r.family, "p": _num(prob[i]), "g": groups,
                        "x": [None if pd.isna(r[f]) else float(r[f]) for f in FEATURES],
                        **({"y": int(r.y)} if with_outcome else {})})
        return out, float(contrib[0, -1])

    now = live[live.fy == LAST_FULL_YEAR]
    funds, bias = rows(now, False)
    game = p[(p.fy == 2022) & p.y.notna()].sample(400, random_state=7)
    game_rows = [dict(r, p=_num(q)) for r, q in zip(
        rows(game, True)[0],
        hold.set_index(["series", "fy"])["boosted trees"].reindex(
            list(zip(game.series, game.fy))).to_numpy())]

    hold["bin"] = pd.qcut(hold["boosted trees"], 10, labels=False)
    cal = hold.groupby("bin").agg(p=("boosted trees", "mean"), y=("y", "mean"),
                                  n=("y", "size")).round(4).to_dict("records")
    rob = robustness(p, hold)

    # In plain terms: the tenth of funds each method rates riskiest in each test year.
    def tenth(col):
        top = bottom = k = 0
        for _, g in hold.groupby("fy"):
            n = len(g) // 10
            k += n
            top += int(g.nlargest(n, col).y.sum())
            bottom += int(g.nsmallest(n, col).y.sum())
        return {"n": k, "top": top, "bottom": bottom}
    practice = {"gone": int(hold.y.sum()), **{m: tenth(m) for m in
                                              ("fees only", "logistic", "boosted trees")}}
    json.dump(rob, open(ROOT / "results" / "robustness.json", "w"), indent=1)

    data = {
        "features": FEATURES, "groups": {k: [FEATURES.index(f) for f in v]
                                         for k, v in GROUPS.items()},
        "labels": LABELS, "bias": bias, "trees": trees, "horizon": HORIZON,
        "decision_year": LAST_FULL_YEAR, "trained_on": len(tr),
        "funds": funds, "game": game_rows, "holdout": res, "dev": dev["scores"],
        "corrected": res_fixed, "notes": extra,
        "calibration": cal, "practice": practice, "robustness": rob,
        "tested": [[_num(a), int(b)] for a, b in
                   hold.sort_values("boosted trees")[["boosted trees", "y"]].to_numpy()[::4]],
        "medians": [_num(now[f].median(), 5) for f in FEATURES],
        "gone_by_year": p[p.y.notna()].groupby("fy").y.mean().round(4).to_dict(),
    }
    json.dump(data, open(ROOT / "web" / "data.json", "w"), separators=(",", ":"))
    check = {"prob": [round(float(x), 6) for x in model.predict_proba(now)[:, 1]]}
    json.dump(check, open(ROOT / "web" / "check.json", "w"))
    print(len(funds), len(trees), np.mean([f["p"] for f in funds]).round(3))
    for r in rob:
        print(r)


if __name__ == "__main__":
    main()
