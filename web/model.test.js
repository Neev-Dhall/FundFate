import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { forecast, score, similarTested, brier, wilson, changeEffects } from "./model.js";

test("a tree routes missing values by its default side", () => {
  const trees = [[0, 1, 1, -1, 2]];
  assert.equal(score(trees, 0, [0.5]), -1);
  assert.equal(score(trees, 0, [3]), 2);
  assert.equal(score(trees, 0, [null]), -1);
  assert.equal(score([[0, -1, 2, -1, 2]], 0, [null]), 2);
});

test("browser forecasts match the Python model", () => {
  const D = JSON.parse(readFileSync(new URL("./data.json", import.meta.url)));
  const check = JSON.parse(readFileSync(new URL("./check.json", import.meta.url)));
  assert.equal(check.prob.length, D.funds.length);
  check.prob.forEach((p, i) => {
    assert.ok(Math.abs(forecast(D.trees, D.funds[i].x) - p) < 1e-4, `fund ${i}`);
    assert.ok(Math.abs(D.funds[i].p - p) < 1e-3);
  });
});

test("similar test funds are the closest ones", () => {
  assert.deepEqual(similarTested([[0.1, 0], [0.5, 1], [0.6, 0], [0.9, 1]], 0.55, 2), { n: 2, gone: 1, lo: 0.5, hi: 0.6 });
});

test("wilson interval contains the observed share", () => {
  const [lo, hi] = wilson(30, 300);
  assert.ok(lo > 0.06 && lo < 0.1 && hi > 0.1 && hi < 0.15);
  assert.equal(wilson(0, 10)[0], 0);
});

test("change effects name only the inputs that changed", () => {
  const trees = [[0, 1, 1, -1, 2], [1, 5, 1, 0, 1]];
  assert.deepEqual(changeEffects(trees, [0.5, 1], [3, 1]), [[0, 3]]);
  assert.deepEqual(changeEffects(trees, [0.5, 1], [0.5, 1]), []);
});

test("brier score", () => assert.equal(brier(0.5, 1), 0.25));
