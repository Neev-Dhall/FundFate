# Model card: Fund Fate

- **Task**: probability that a US registered fund (SEC series) publishes no prospectus
  after year F + 2, given its prospectuses up to year F.
- **Model**: LightGBM, 400 trees, depth 4, learning rate 0.03, seed 20261226. 35 inputs:
  fees, past returns and benchmark gap, age, share classes, fund family record, name keywords.
- **Training data**: 146,714 fund-years, 2011 to 2022, with outcomes known by end of 2025.
- **Test**: 2020 to 2022, AUC 0.740, Brier 0.1187 (fees only: 0.606, 0.1331).
- **Intended use**: education and research on fund closure risk; a prompt to read a
  fund's filings.
- **Not for**: choosing investments, predicting returns, judging a manager's conduct.
- **Known weaknesses**: no fund size; mergers and liquidations not separated; weaker for
  funds under five years old; holdout not perfectly blind; US funds only.
- **Missing inputs**: handled natively by the trees; shown as "Not stated" in the app.
