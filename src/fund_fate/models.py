"""Candidate models. Every one maps a feature table to a probability."""
import lightgbm as lgb
import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .features import FEATURES

SEED = 20261226


class BaseRate:
    def fit(self, X, y, w=None):
        self.p = float(np.average(y, weights=w))
        return self

    def predict_proba(self, X):
        return np.c_[1 - np.full(len(X), self.p), np.full(len(X), self.p)]


class Logit:
    def __init__(self, cols):
        self.cols = cols
        self.m = make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                               StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))

    def _x(self, X):
        return X[self.cols].clip(-5, 50)

    def fit(self, X, y, w=None):
        self.m.fit(self._x(X), y, logisticregression__sample_weight=w)
        return self

    def predict_proba(self, X):
        return self.m.predict_proba(self._x(X))


class Boost:
    """Gradient-boosted trees. depth=1 gives an additive model: one curve per feature."""

    def __init__(self, depth, n=400, lr=0.03, cols=FEATURES):
        self.cols = cols
        self.m = lgb.LGBMClassifier(
            n_estimators=n, learning_rate=lr, max_depth=depth,
            num_leaves=2 if depth == 1 else 15, min_child_samples=100, subsample=0.8,
            subsample_freq=1, colsample_bytree=0.7, random_state=SEED, verbose=-1, n_jobs=4)

    def fit(self, X, y, w=None):
        self.m.fit(X[self.cols], y, sample_weight=w)
        return self

    def predict_proba(self, X):
        return self.m.predict_proba(X[self.cols])


CANDIDATES = {
    "base rate": lambda: BaseRate(),
    "fees only": lambda: Logit(["gross_min"]),
    "age and family": lambda: Logit(["gross_min", "years_seen", "bar_n", "family_gone",
                                     "family_funds"]),
    "logistic": lambda: Logit(FEATURES),
    "additive trees": lambda: Boost(1, n=1500, lr=0.05),
    "boosted trees": lambda: Boost(4),
}
