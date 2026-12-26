/** Log-odds from the boosted trees. A tree is a leaf value or [feature, threshold, missing, left, right]; missing is 1 (go left), 0 (go right) or 2 (read as zero). */
export function score(trees, bias, x) {
  let s = 0;
  for (let node of trees) {
    while (Array.isArray(node)) {
      const v = x[node[0]];
      node = (v == null ? (node[2] === 2 ? 0 <= node[1] : node[2]) : v <= node[1]) ? node[3] : node[4];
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

/** 95% Wilson interval for a share of `k` out of `n`. */
export function wilson(k, n, z = 1.96) {
  const p = k / n, d = 1 + z * z / n;
  const mid = (p + z * z / (2 * n)) / d, half = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d;
  return [Math.max(0, mid - half), Math.min(1, mid + half)];
}

/** How far the log-odds move when each changed input alone is put back to its original value. */
export function changeEffects(trees, original, x) {
  const now = score(trees, 0, x), out = [];
  x.forEach((v, i) => {
    if (v === original[i]) return;
    const back = [...x];
    back[i] = original[i];
    out.push([i, now - score(trees, 0, back)]);
  });
  return out;
}

/** Squared error of a probability guess, the Brier score for one fund. */
export const brier = (p, y) => (p - y) ** 2;
