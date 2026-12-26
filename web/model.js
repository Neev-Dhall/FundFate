/** Log-odds from the boosted trees. A tree is a leaf value or [feature, threshold, missingGoesLeft, left, right]. */
export function score(trees, bias, x) {
  let s = 0;
  for (let node of trees) {
    while (Array.isArray(node)) {
      const v = x[node[0]];
      node = (v == null ? node[2] : v <= node[1]) ? node[3] : node[4];
    }
    s += node;
  }
  return s + bias;
}

export const forecast = (trees, x) => 1 / (1 + Math.exp(-score(trees, 0, x)));

/** What happened to the `k` test funds whose forecasts were closest to `p`. */
export function similarTested(tested, p, k = 300) {
  const near = [...tested].sort((a, b) => Math.abs(a[0] - p) - Math.abs(b[0] - p)).slice(0, k);
  const f = near.map(([v]) => v);
  return { n: near.length, gone: near.filter(([, y]) => y).length, lo: Math.min(...f), hi: Math.max(...f) };
}

/** Squared error of a probability guess, the Brier score for one fund. */
export const brier = (p, y) => (p - y) ** 2;
