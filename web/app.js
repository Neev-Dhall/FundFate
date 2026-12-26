import { forecast, similarTested, brier, wilson, changeEffects } from "./model.js";

const main = document.querySelector("#main");
const D = await fetch("data.json").then((r) => r.json()).catch(() => null);
if (!D) {
  main.innerHTML = "<h1>The fund data did not load</h1><p>Start the app with <code>./run.sh</code>, then reload this page.</p>";
  throw new Error("data.json missing");
}
const F = Object.fromEntries(D.features.map((f, i) => [f, i]));
const BY = D.decision_year + D.horizon;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const pct = (p) => `${Math.round(p * 100)}%`;
const FEES = new Set(["gross_min", "other_med", "mgmt_med"]);
const fmt = (f, v) => v == null ? "Not stated" : D.labels[f][1] === "%" ? `${(v * 100).toFixed(2)}%${FEES.has(f) && v > 0.1 ? " as filed, likely a filing error" : ""}` : String(Math.round(v));
const edgar = (s) => `https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=${s}&type=485&dateb=&owner=include&count=40`;
D.funds.forEach((r) => { r.search = `${r.n} ${r.f}`.toLowerCase(); });
const bySeries = new Map(D.funds.map((r) => [r.s, r]));
const baseRate = D.holdout.gone_rate;

const meter = (p) => `<span class="meter" aria-hidden="true"><i style="width:${p * 100}%"></i></span>${pct(p)}`;
const rangeBar = (p) => `
  <div class="range" aria-hidden="true"><i style="left:${p * 100}%"></i></div>
  <div class="scale"><span>Will still exist</span><span>Will be gone</span></div>`;

function trackRecord(p) {
  const s = similarTested(D.tested, p);
  const [lo, hi] = wilson(s.gone, s.n);
  if (s.hi - s.lo > 0.1) return `<p class="note"><strong>Poorly tested at this level.</strong> Few test funds had an estimate near ${pct(p)}, so there is no reliable range. Of the ${s.n} closest (${pct(s.lo)} to ${pct(s.hi)}), ${s.gone} were gone within three years. Treat this estimate as rough.</p>`;
  return `<p class="note"><strong>Likely range: ${pct(lo)} to ${pct(hi)}.</strong> ${s.gone} of the ${s.n} test funds with the closest estimates (${pct(s.lo)} to ${pct(s.hi)}) were gone within three years. The range is the 95% interval around that share. It covers funds like this one on average, not what the model missed about this fund.</p>`;
}

function reasons(r) {
  const names = Object.keys(D.groups);
  const max = Math.max(0.5, ...r.g.map(Math.abs));
  return `<ul class="reasons">${names.map((n, i) => ({ n, v: r.g[i] })).sort((a, b) => Math.abs(b.v) - Math.abs(a.v)).map(({ n, v }) => `
    <li><span>${n}</span>
      <span class="bar" aria-hidden="true"><i class="${v > 0 ? "silent" : "heard"}" style="width:${Math.abs(v) / max * 50}%;${v > 0 ? "left:50%" : `right:50%`};background:currentColor"></i></span>
      <span class="${Math.abs(v) < 0.05 ? "muted" : v > 0 ? "silent" : "heard"}">${Math.abs(v) < 0.05 ? "No real effect" : v > 0 ? "Raises the chance" : "Lowers the chance"}</span></li>`).join("")}</ul>`;
}

const facts = (x) => `<dl>${Object.keys(D.labels).map((f) => `<dt>${D.labels[f][0]}</dt><dd>${fmt(f, x[F[f]])}</dd>`).join("")}</dl>`;

const state = { q: "", sort: "p" };
function funds() {
  const q = state.q.trim().toLowerCase();
  let rows = q ? D.funds.filter((r) => q.split(/\s+/).every((w) => r.search.includes(w))) : D.funds;
  rows = [...rows].sort(state.sort === "p" ? (a, b) => b.p - a.p : state.sort === "low" ? (a, b) => a.p - b.p : (a, b) => a.n.localeCompare(b.n));
  const body = rows.slice(0, 60).map((r) => `<tr><td><a href="#fund/${r.s}">${esc(r.n)}</a><br><small class="muted">${esc(r.f)}</small></td>
    <td class="n">${fmt("gross_min", r.x[F.gross_min])}</td><td class="n">${meter(r.p)}</td></tr>`).join("");
  return `<h1>Will this fund still exist in three years?</h1>
  <p class="lead">About 1 in 6 US funds is liquidated, merged or taken over within three years. Fund Fate estimates that chance for ${D.funds.length.toLocaleString("en-US")} funds from what each published in its ${D.decision_year} prospectus.</p>
  <div class="filters">
    <label>Fund or family <input type="search" id="q" value="${esc(state.q)}" placeholder="Try: small cap value"></label>
    <label>Order <select id="sort">
      <option value="p">Highest chance of going</option><option value="low">Lowest chance of going</option><option value="name">Name</option></select></label>
  </div>
  <p class="muted" id="count">${rows.length.toLocaleString("en-US")} funds${rows.length > 60 ? ", showing the first 60" : ""}</p>
  <div class="scroll"><table><thead><tr><th>Fund</th><th class="n">Yearly cost</th><th class="n">Chance gone within three years</th></tr></thead><tbody>${body || `<tr><td colspan="3">No fund matches. Try fewer words.</td></tr>`}</tbody></table></div>`;
}

function fund(id) {
  const r = bySeries.get(id);
  if (!r) return `<h1>Fund not found</h1><p><a href="#funds">Back to all funds</a></p>`;
  return `<p><a href="#funds">All funds</a></p><h1>${esc(r.n)}</h1><p class="muted">${esc(r.f)} · SEC series ${r.s}</p>
  <div class="split"><section>
    <h2>Chance it is gone within three years</h2>
    <p class="big">${pct(r.p)}</p>${rangeBar(r.p)}
    <p class="muted">Gone means it publishes no new prospectus after ${BY}. That can be checked once the ${BY + 1} filings are in.</p>
    <p>For comparison, ${pct(baseRate)} of all test funds were gone within three years.</p>
    ${trackRecord(r.p)}
    <h2>What moves this estimate</h2>${reasons(r)}
    <p><a href="#whatif/${r.s}">Change these facts and see what happens</a></p>
  </section><section>
    <h2>From its ${D.decision_year} prospectus</h2>${facts(r.x)}
    <h2>Check for yourself</h2>
    <ul>
      <li><a href="${edgar(r.s)}" rel="noopener">Read its filings on SEC EDGAR</a>. A supplement announcing a liquidation or merger settles the question.</li>
      <li>Look up the fund's size. Small funds close most often, and this model cannot see size.</li>
      <li>Ask whether a closure would trigger tax for you. A liquidation pays you out at the current price.</li>
    </ul>
  </section></div>`;
}

const SLIDERS = [["gross_min", 0, 0.03, 0.0005], ["other_med", 0, 0.02, 0.0005], ["ex5", -0.1, 0.1, 0.005], ["family_gone", 0, 0.6, 0.01], ["family_funds", 1, 300, 1], ["years_seen", 0, 14, 1]];
function whatif(id) {
  const from = bySeries.get(id);
  const x = from ? [...from.x] : [...D.medians];
  const start = [...x], p0 = forecast(D.trees, start);
  const draw = () => {
    const p = forecast(D.trees, x);
    const fx = changeEffects(D.trees, start, x).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
    const why = fx.length ? `<h3>What your changes did</h3><ul class="changes">${fx.map(([i, v]) => `<li><span>${D.labels[D.features[i]][0]}: ${fmt(D.features[i], start[i])} to ${fmt(D.features[i], x[i])}</span><span class="${Math.abs(v) < 0.02 ? "muted" : v > 0 ? "silent" : "heard"}">${Math.abs(v) < 0.02 ? "No real effect" : v > 0 ? "Raises the chance" : "Lowers the chance"}</span></li>`).join("")}</ul><p class="muted">Started at ${pct(p0)}. Each line is the effect of undoing that one change.</p>` : `<p class="muted">Move a slider to see what each change does.</p>`;
    document.querySelector("#wi").innerHTML = `<p class="big">${pct(p)}</p>${rangeBar(p)}${trackRecord(p)}${why}`;
    SLIDERS.forEach(([f]) => { document.querySelector(`#o_${f}`).textContent = fmt(f, x[F[f]]); });
  };
  setTimeout(() => {
    SLIDERS.forEach(([f]) => document.querySelector(`#s_${f}`).addEventListener("input", (e) => { x[F[f]] = +e.target.value; draw(); }));
    draw();
  });
  return `<h1>What if</h1><p class="lead">${from ? `Starting from <a href="#fund/${from.s}">${esc(from.n)}</a>.` : "Starting from a typical fund."} Move a fact and watch the estimate. Everything else stays fixed.</p>
  <div class="split"><section>${SLIDERS.map(([f, lo, hi, step]) => `<div class="field"><label for="s_${f}"><span>${D.labels[f][0]}</span><output id="o_${f}"></output></label>
    <input type="range" id="s_${f}" min="${lo}" max="${hi}" step="${step}" value="${x[F[f]] ?? (lo + hi) / 2}"></div>`).join("")}</section>
  <section class="sticky"><h2>Chance the fund is gone within three years</h2><div id="wi" aria-live="polite"></div>
  <p class="muted">This shows how the model responds. It is not proof that changing a fee would save a fund.</p></section></div>`;
}

const game = { i: 0, you: 0, model: 0, rounds: [], last: null };
function newGame() {
  const pool = [...D.game].sort(() => Math.random() - 0.5);
  Object.assign(game, { i: 0, you: 0, model: 0, last: null, rounds: pool.slice(0, 10) });
}
function gameView() {
  if (!game.rounds.length) newGame();
  if (game.i >= game.rounds.length) {
    const won = game.you < game.model;
    return `<h1>${won ? "You beat the model" : game.you === game.model ? "A draw" : "The model won"}</h1>
    <p class="lead">Your error: ${(game.you / 10).toFixed(3)}. The model's: ${(game.model / 10).toFixed(3)}. Lower is better.</p>
    <p>Ten funds is a small sample, so luck decides a lot. The <a href="#evidence">evidence page</a> has the result on 37,270.</p>
    <div class="actions"><button class="primary" id="again">Play again</button></div>`;
  }
  const r = game.rounds[game.i];
  const fb = game.last ? `<p class="note">${esc(game.last.n)} ${game.last.y ? "<strong class='silent'>was gone</strong>" : "<strong class='heard'>still existed</strong>"} three years later. You said ${pct(game.last.g)}, the model said ${pct(game.last.p)}.</p>` : "";
  return `<h1>Beat the model</h1><p class="lead">Ten real funds as they stood at the end of 2022. About 1 in 6 funds like these published no new prospectus after 2024. How likely is this one?</p>${fb}
  <p class="muted">Fund ${game.i + 1} of 10 · your error ${game.you.toFixed(2)} · model ${game.model.toFixed(2)}</p>
  <h2>${esc(r.n)}</h2><p class="muted">${esc(r.f)}</p>${facts(r.x)}
  <div class="actions">${[[0.05, "Safe"], [0.2, "Some risk"], [0.5, "High risk"]].map(([g, t]) => `<button data-g="${g}">${t} (${pct(g)})</button>`).join("")}</div>`;
}

function evidence() {
  const H = D.holdout, S = H.scores;
  const row = (n, s) => `<tr><td>${n}</td><td class="n">${s.auc.toFixed(3)}</td><td class="n">${s.brier.toFixed(4)}</td></tr>`;
  const g = H.gain_vs_fees_only, gl = H.gain_vs_logistic, N = D.notes, C = D.corrected.scores, P = D.practice;
  const names = { "base rate": "Same guess for every fund", "fees only": "Fees only", "age and family": "Fee, age and family record", logistic: "Logistic regression, all facts", "additive trees": "Additive trees", "boosted trees": "Fund Fate (boosted trees)" };
  return `<h1>Evidence</h1>
  <p class="lead">We fixed the rules in a commit, then scored ${H.n.toLocaleString("en-US")} fund-years from 2020 to 2022 that the model had not learned from. ${pct(H.gone_rate)} of those funds were gone within three years.</p>
  <h2>Does it beat simpler methods?</h2>
  <div class="scroll"><table><thead><tr><th>Method</th><th class="n">Ranking (AUC, higher is better)</th><th class="n">Probability error (Brier, lower is better)</th></tr></thead>
  <tbody>${Object.keys(names).map((k) => row(names[k], S[k])).join("")}</tbody></table></div>
  <p><strong>The fair comparison is logistic regression on the same facts.</strong> Against it the ranking gain is ${gl.auc_gain[0].toFixed(3)} to ${gl.auc_gain[1].toFixed(3)} and the probability error falls by ${pct(gl.brier_skill[0])} to ${pct(gl.brier_skill[1])}. Against fees alone, an easy baseline, the ranking gain is ${g.auc_gain[0].toFixed(3)} to ${g.auc_gain[1].toFixed(3)}. These are 95% intervals from resampling whole fund families.</p>
  <p>The ${H.n.toLocaleString("en-US")} fund-years come from ${N.distinct_funds.toLocaleString("en-US")} different funds in ${N.families.toLocaleString("en-US")} families, so most funds appear in more than one year.</p>
  <h2>What that means in practice</h2>
  <p>Take the tenth of funds each method rated riskiest in each test year, ${P["boosted trees"].n.toLocaleString("en-US")} fund-years in all.</p>
  <div class="scroll"><table><thead><tr><th>Riskiest tenth according to</th><th class="n">Gone within three years</th><th class="n">Share of all closures caught</th></tr></thead>
  <tbody>${[["fees only", "Fees only"], ["logistic", "Logistic regression, all facts"], ["boosted trees", "Fund Fate"]].map(([k, n]) => `<tr><td>${n}</td><td class="n">${pct(P[k].top / P[k].n)}</td><td class="n">${pct(P[k].top / P.gone)}</td></tr>`).join("")}</tbody></table></div>
  <p>Among the tenth Fund Fate rated safest, ${(100 * P["boosted trees"].bottom / P["boosted trees"].n).toFixed(1)}% were gone. But ${pct(1 - P["boosted trees"].top / P["boosted trees"].n)} of its riskiest tenth survived, and ${pct(1 - P["boosted trees"].top / P.gone)} of closures were outside that tenth. It narrows where to look; it does not call individual funds.</p>
  <h2>Corrected rerun</h2>
  <p>After the test, a review found two places where the code could see slightly later information: a register dated one year ahead when labelling training funds, and past-year returns first published after the decision year. Removing both changed the inputs of ${N.inputs_changed.toLocaleString("en-US")} of ${N.rows.toLocaleString("en-US")} fund-years, ${N.inputs_changed_test} of them in the test, and moved test estimates by ${(N.mean_shift * 100).toFixed(1)} percentage points on average. The table above is the original frozen run. The rerun is below, and the estimates on the Funds page use the corrected code.</p>
  <div class="scroll"><table><thead><tr><th>Run</th><th class="n">Fund Fate (AUC)</th><th class="n">Logistic regression (AUC)</th><th class="n">Fund Fate (Brier)</th></tr></thead>
  <tbody><tr><td>Original, frozen</td><td class="n">${S["boosted trees"].auc.toFixed(4)}</td><td class="n">${S.logistic.auc.toFixed(4)}</td><td class="n">${S["boosted trees"].brier.toFixed(4)}</td></tr>
  <tr><td>Corrected rerun</td><td class="n">${C["boosted trees"].auc.toFixed(4)}</td><td class="n">${C.logistic.auc.toFixed(4)}</td><td class="n">${C["boosted trees"].brier.toFixed(4)}</td></tr></tbody></table></div>
  <h2>Each test year</h2>
  <div class="scroll"><table><thead><tr><th>Year of prospectus</th><th class="n">Fees only (AUC)</th><th class="n">Fund Fate (AUC)</th></tr></thead>
  <tbody>${Object.entries(H.by_year).map(([y, s]) => `<tr><td>${y}</td><td class="n">${s["fees only"].auc.toFixed(3)}</td><td class="n">${s["boosted trees"].auc.toFixed(3)}</td></tr>`).join("")}</tbody></table></div>
  <h2>Are the percentages honest?</h2>
  <p>Test funds sorted into ten equal groups by estimate. In every group the share actually gone is within 1.2 percentage points of the average estimate.</p>
  <div class="scroll"><table><thead><tr><th>Group</th><th class="n">Average estimate</th><th class="n">Actually gone</th></tr></thead>
  <tbody>${D.calibration.map((c, i) => `<tr><td>${i + 1}</td><td class="n">${(c.p * 100).toFixed(1)}%</td><td class="n">${(c.y * 100).toFixed(1)}%</td></tr>`).join("")}</tbody></table></div>
  <h2>Does it hold up in subgroups?</h2>
  <div class="scroll"><table><thead><tr><th>Test set</th><th class="n">Fund-years</th><th class="n">Gone</th><th class="n">Fees only</th><th class="n">Fund Fate</th><th class="n">Ranking gain, 95% interval</th></tr></thead>
  <tbody>${D.robustness.map((r) => `<tr><td>${r.name}</td><td class="n">${r.n.toLocaleString("en-US")}</td><td class="n">${pct(r.gone)}</td><td class="n">${r.auc_fee.toFixed(3)}</td><td class="n">${r.auc.toFixed(3)}</td><td class="n">${r.auc_gain[0].toFixed(3)} to ${r.auc_gain[1].toFixed(3)}</td></tr>`).join("")}</tbody></table></div>
  <h2>What this cannot tell you</h2>
  <ul>
    <li><strong>Gone is not one thing.</strong> It covers liquidations, mergers and takeovers where the fund carries on under a new owner. Only funds that keep the exact same name are excluded.</li>
    <li><strong>Some closures were already under way.</strong> ${pct(N.gone_at_once)} of the test funds counted as gone never published another prospectus after the decision year. Leaving those out, ranking accuracy is ${N.auc_without_gone_at_once.toFixed(3)}.</li>
    <li><strong>No fund size.</strong> Assets under management are the best-known warning sign and are not in this data.</li>
    <li><strong>Not perfectly blind.</strong> One early trial printed scores for the test years before the rules were fixed. Nothing was changed because of it. The practice years, 2015 to 2019, give ${D.dev["boosted trees"].auc.toFixed(3)}.</li>
    <li><strong>The live estimates are untested.</strong> Forecasts for ${D.decision_year} prospectuses can only be checked once the ${BY + 1} filings are in.</li>
    <li><strong>It says nothing about returns.</strong> A fund that survives can still be a poor investment.</li>
  </ul>
  <p>Data: SEC Mutual Fund Prospectus Risk/Return Summary Data Sets and the SEC series and class register, to November 2026. The live model learned from ${D.trained_on.toLocaleString("en-US")} fund-years.</p>`;
}

function render() {
  const [page, arg] = (location.hash.slice(1) || "funds").split("/");
  const view = { funds, fund: () => fund(arg), whatif: () => whatif(arg), game: gameView, evidence }[page] ?? funds;
  main.innerHTML = view();
  document.querySelectorAll("nav a").forEach((a) => a.toggleAttribute("aria-current", a.hash === `#${page}` || (page === "fund" && a.hash === "#funds")));
  document.title = `${main.querySelector("h1").textContent} · Fund Fate`;
  if (page === "funds") {
    const q = document.querySelector("#q"), sort = document.querySelector("#sort");
    sort.value = state.sort;
    const again = () => { const pos = q.selectionStart; state.q = q.value; state.sort = sort.value; render(); const n = document.querySelector("#q"); n.focus(); n.setSelectionRange(pos, pos); };
    q.addEventListener("input", again); sort.addEventListener("change", again);
  }
  if (page === "game") {
    document.querySelector("#again")?.addEventListener("click", () => { newGame(); render(); });
    document.querySelectorAll("button[data-g]").forEach((b) => b.addEventListener("click", () => {
      const r = game.rounds[game.i], g = +b.dataset.g;
      game.you += brier(g, r.y); game.model += brier(r.p, r.y); game.last = { ...r, g }; game.i += 1; render();
    }));
  }
}
let lastPage = "";
window.addEventListener("hashchange", () => { render(); const p = location.hash; if (p !== lastPage) { lastPage = p; window.scrollTo(0, 0); main.focus({ preventScroll: true }); } });
render();
