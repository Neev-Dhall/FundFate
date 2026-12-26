# Fund Fate

**Will this fund still exist in three years?**

About 1 in 6 US mutual funds and ETFs is liquidated, merged or taken over within three
years. When that happens investors are paid out or moved at a time they did not choose,
which can trigger tax and leaves them out of the market. Fund Fate estimates that chance
for 14,065 funds, using only what each fund published in its own prospectus.

It is a research and education tool. It does not say which fund to buy, and it says
nothing about returns.

## Run it

```sh
./run.sh        # then open http://localhost:8000
```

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

Against fees alone the AUC gain is 0.107 to 0.164 and the Brier score falls 9% to 13%
(95% intervals from resampling whole fund families 1,000 times). Against logistic
regression the AUC gain is 0.029 to 0.055. Estimates are well calibrated: in each tenth
of the test set, the share gone is within 1.2 points of the average estimate.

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
- **No fund size.** Assets under management are the best-known predictor of closure and
  are not in this data. A user who knows a fund is tiny knows more than the model.
- **Weaker for young funds.** AUC is 0.683 for funds with under five years on file.
- **Live estimates are untested.** Forecasts from 2025 prospectuses cannot be checked
  until the end of 2027.
- **Prospectus text is not used.** The SEC text files are missing for 2015 and 2023, so
  using them would have broken the walk-forward test. Fund type comes from keywords in
  the fund's name.
- **Possible harm.** A high estimate could push investors out of a fund and so help
  close it. Estimates are probabilities, not verdicts; most funds flagged at 40% survive.

## Reproduce

```sh
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
SEC_USER_AGENT="Your Name you@example.com" data/get.sh   # 1.3 GB, checksums verified
./run_pipeline.sh                                        # about 10 minutes
pytest -q && ruff check . && (cd web && npm test)
```

Seeds are fixed. `web/data.json` and `results/*.json` are the committed outputs.

## Data

Public, free, no personal data:
[SEC Mutual Fund Prospectus Risk/Return Summary Data Sets](https://www.sec.gov/data-research/sec-markets-data/mutual-fund-prospectus-riskreturn-summary-data-sets)
(2010 Q4 to November 2026) and the
[SEC Investment Company Series and Class register](https://www.sec.gov/about/opendatasetsshtmlinvestment_company).

## How it was built

Code and text were written by an AI coding agent (Devin) directed by Neev Dhall. See
[MODEL_CARD.md](MODEL_CARD.md) for intended use. MIT licence.
