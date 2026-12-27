# Fund Fate

**Will this fund still exist in three years?**

About 1 in 6 US mutual funds and ETFs is liquidated, merged or taken over within three
years. When that happens investors are paid out or moved at a time they did not choose,
which can trigger tax and leaves them out of the market. Fund Fate estimates that chance
for 14,065 funds, using only what each fund published in its own prospectus.

![A fund's page: its estimate, what moves it and what to check](docs/fund.png)

**Who it is for:** people who hold or are choosing funds and want to know which ones
deserve a closer look at their filings, and students learning how to test a forecast
honestly.

It is a research and education tool. It does not say which fund to buy, and it says
nothing about returns.

## Run it

```sh
git clone https://github.com/Neev-Dhall/FundFate.git && cd FundFate
./run.sh        # then open http://localhost:8000
```

It needs only Python 3 to serve the files; nothing to install.

The app is static files plus one JSON file. The model (400 small decision trees) runs in
your browser; nothing is sent anywhere.

- **Funds**: search any fund, see its estimate, what moves it, and what to check yourself.
- **What if**: change fees, returns or the family's record and watch the estimate.
- **Beat the model**: guess the fate of ten real funds from 2022.
- **Evidence**: every test result, including the unflattering ones.

## Result

Rules were fixed in [PROTOCOL.md](PROTOCOL.md) and committed, then 37,270 fund-years from
2020 to 2022 were scored once. The model for each test year learned only from outcomes
that were already known at the end of that year. 15.8% of test funds were gone.

| Method | AUC (higher is better) | Brier (lower is better) |
|---|---|---|
| Same guess for every fund | 0.509 | 0.1333 |
| Fees only | 0.606 | 0.1331 |
| Fee, age and family record (logistic) | 0.664 | 0.1289 |
| Logistic regression, all 43 facts | 0.698 | 0.1259 |
| Additive trees | 0.728 | 0.1210 |
| **Fund Fate (boosted trees)** | **0.740** | **0.1187** |

The fair comparison is logistic regression on the same 43 facts: against it the AUC gain
is 0.029 to 0.055 and the Brier score falls 4% to 7%. Against fees alone, an easy
baseline, the AUC gain is 0.107 to 0.164 (95% intervals from resampling whole fund
families 1,000 times). Estimates are well calibrated: in each tenth of the test set, the
share gone is within 1.2 points of the average estimate.

In practice: of the tenth of funds Fund Fate rated riskiest in each test year, 44% were
gone within three years, against 35% for logistic regression's riskiest tenth and 30% for
the most expensive tenth. Of the tenth it rated safest, 1.7% were gone. That riskiest
tenth still held only 28% of all closures, and 56% of the funds in it survived, so this
narrows where to look and does not call individual funds.

The 37,270 fund-years come from 14,190 different funds in 1,384 families, so most funds
appear in more than one test year. The intervals resample whole families for that reason.

### Corrected rerun

After the test, a code review found two places where the frozen pipeline could see
slightly later information:

- when labelling training funds as moved, it read a register dated one year ahead
  (4 to 9 training labels per test year);
- it used past-year returns that a fund first published after the decision year
  (6,463 of 201,430 fund-years, 219 of them in the test).

The table above is the original frozen run and is kept as the headline. With both faults
removed (`python -m fund_fate.evaluate holdout corrected`):

| Run | Fund Fate AUC | Logistic AUC | Fund Fate Brier |
|---|---|---|---|
| Original, frozen | 0.7403 | 0.6979 | 0.1187 |
| Corrected rerun | 0.7393 | 0.6971 | 0.1187 |

The live estimates in the app use the corrected code. Row-level predictions for both
runs are in `results/*_predictions.csv.gz`, and a test recomputes every score from them.

Fees are the standard advice for choosing a fund, so they are the baseline to beat.
What adds most beyond them: other running expenses (a sign of a small fund), returns
against the fund's own benchmark, and how many of the family's funds recently closed.

## Honest limits

- **Not perfectly blind.** Before the protocol was written, one untuned trial run
  printed scores for 2020 to 2022. No choice was made from them, but a strict reader
  should treat the development years (2015 to 2019, AUC 0.727) as equally informative.
- **"Gone" mixes outcomes.** Liquidations, mergers and takeovers where the fund carries
  on under a new owner are all counted. Only funds whose exact name continues under a
  new SEC identifier are excluded. The data cannot tell a harmful closure from a
  harmless merger.
- **Labels come from filings stopping.** Checked against the SEC's separate 2026 fund
  register: 98% of funds labelled gone in 2011 to 2019 are absent from it. Requiring both
  signals leaves the result unchanged (AUC 0.740).
- **Some closures were already under way.** 37% of the test funds counted as gone never
  published another prospectus after the decision year, so for them the model is
  spotting a closure in progress. Leaving them out, AUC is 0.726.
- **No fund size.** Assets under management are the best-known predictor of closure and
  are not in this data. A user who knows a fund is tiny knows more than the model.
- **Weaker for young funds.** AUC is 0.683 for funds with under five years on file.
- **Live estimates are untested.** Forecasts from 2025 prospectuses cannot be checked
  until the 2028 filings are in: "gone" means no new prospectus after 2027.
- **Ranges are averages.** The range shown for a fund is the 95% interval around the
  share gone among the 300 test funds with the closest estimates. It does not capture
  what the model fails to see about that one fund.
- **Some filed figures are wrong.** A few funds report costs above 10% of assets, almost
  certainly filing errors. The app shows them as filed and says so.
- **Prospectus text is not used.** The SEC text files are missing for 2015 and 2023, so
  using them would have broken the walk-forward test. `extract.py` still saves the text
  for future work. Fund type comes from keywords in the fund's name.
- **Possible harm.** A high estimate could push investors out of a fund and so help
  close it. Estimates are probabilities, not verdicts; most funds flagged at 40% survive.

## Reproduce

```sh
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
SEC_USER_AGENT="Your Name you@example.com" data/get.sh   # 1.3 GB, checksums verified
./run_pipeline.sh                                        # about 25 minutes on 8 cores
pytest -q && ruff check . && (cd web && npm test)
```

Without the download, `pytest` still recomputes the headline scores from the committed
predictions. With it, two more tests rebuild the inputs and labels using only filings up
to 2019 and check they match, which is how the look-ahead faults above are now guarded.

Seeds are fixed. `web/data.json` and `results/*.json` are the committed outputs.

## Data

Public, free, no personal data:
[SEC Mutual Fund Prospectus Risk/Return Summary Data Sets](https://www.sec.gov/data-research/sec-markets-data/mutual-fund-prospectus-riskreturn-summary-data-sets)
(2010 Q4 to November 2026) and the
[SEC Investment Company Series and Class register](https://www.sec.gov/about/opendatasetsshtmlinvestment_company).

## Screenshots

| Search | What if | Evidence |
|---|---|---|
| ![Fund search](docs/funds.png) | ![What-if sliders](docs/whatif.png) | ![Evidence page](docs/evidence.png) |

## Credits

- **Data:** US Securities and Exchange Commission, public domain. No personal data.
- **Model:** [LightGBM](https://github.com/microsoft/LightGBM) (MIT), trained here from
  scratch. No pretrained model or external API is used.
- **Libraries:** pandas, NumPy, scikit-learn, PyArrow (BSD or Apache 2.0); pytest and
  Ruff for checks. The web app uses no libraries.

## More

Built by Neev Dhall. See
[MODEL_CARD.md](MODEL_CARD.md) for intended use. MIT licence.
