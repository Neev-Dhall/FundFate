# Evaluation protocol

Written and committed before the holdout years were scored with the final pipeline.

## Question

At the end of calendar year F, for every US fund (SEC series) that published a
prospectus with risk/return data during F: will the fund publish no prospectus after
year F + 2? A fund that stops publishing prospectuses has been liquidated, merged into
another fund, or taken over. We call this "gone".

## Data

- SEC Mutual Fund Prospectus Risk/Return Summary Data Sets, 2010 Q4 to November 2026.
- SEC Investment Company Series and Class register, yearly files 2010 to 2026 (2016 was
  never published). Used for fund names, tickers and to check the labels.

## Labels

- `gone = 1` if the fund's last prospectus year is at most F + 2.
- A fund whose exact name continues under a new SEC series number within two years is a
  reorganisation and is labelled `gone = 0`.
- Final labels use filings to November 2026. Decision years 2011 to 2022 are labelled, so
  every "gone" fund has been absent for at least 23 months.
- Check against the independent SEC register: of funds labelled gone in 2011 to 2019,
  98.0% are absent from the 2026 register.

## No look-ahead

- Features for decision year F use only filings dated in or before F, and the SEC register
  for a year strictly before F.
- A model tested on year F is trained on decision years up to F - 3, with labels
  recomputed from filings up to F only.
- Bar-chart returns are taken as first published, and only for years before F.

## Folds

- Development: F = 2015 to 2019. All modelling choices were made here.
- Holdout: F = 2020, 2021, 2022.

## Final model, chosen on development folds

`boosted trees` in `src/fund_fate/models.py`: LightGBM, 400 trees, depth 4, learning
rate 0.03, fixed seed, all features in `FEATURES`. It had the best AUC and Brier score in
every development fold (pooled AUC 0.727, Brier 0.136).

## Baselines

- `fees only`: logistic regression on the cheapest share class's expense ratio. Primary
  baseline, because cost is the standard advice for choosing a fund.
- `age and family`: logistic regression on fee, age and the family's record.
- `logistic`: logistic regression on all features.
- `base rate`.

## Metrics

AUC and Brier score, pooled over the three holdout years and per year. The headline is
the gain over `fees only`, with 95% intervals from 1,000 bootstrap resamples of whole
fund families.

## Disclosure

Before this protocol was written, one untuned feasibility run printed AUC and Brier
scores for 2020 to 2022 (boosted trees about 0.73 against 0.64 for fees only). No model,
feature or label choice was made from those numbers, but the holdout is not perfectly
blind. Separately, a development-only run included a ticker feature that leaked later
information; it was found and fixed before this protocol was written.

## Addendum after the holdout was scored

Nothing above was changed. A later code review found two look-ahead faults in the frozen
pipeline: `labels_as_of` accepted a register dated one year after the cutoff, and
`add_features` used past-year returns first published after the decision year. The frozen
holdout result stays the headline. A corrected rerun (`evaluate holdout corrected`) is
reported beside it: AUC 0.7393 against 0.7403, Brier 0.1187 in both. The live model in
the app is trained with the corrected code. The 2025 forecasts can be checked once the
2028 filings are in.
