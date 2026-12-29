const { test } = require("node:test"), assert = require("node:assert");
const { AIRCRAFT, plan, control, gates, yamane } = require("../planner.js");
const base = { area: 500, ratio: 2, gsd: 5, front: 75, side: 65, relief: 0 };
const near = (a, b, t) => assert.ok(Math.abs(a - b) <= t, `${a} vs ${b}`);

test("height gives back the requested ground resolution", () => {
  for (const a of Object.values(AIRCRAFT)) {
    const p = plan(a, base);
    near(a.sw / 1000 * p.height / (a.f / 1000) / a.px * 100, 5, 1e-9);
  }
});
test("block keeps its area and shape", () => {
  const p = plan(AIRCRAFT.wing, base);
  near(p.width * p.length / 1e4, 500, 1e-6); near(p.length / p.width, 2, 1e-9);
});
test("hand-worked multirotor case", () => {
  // H = 0.05*12.29*5280/17.3 = 187.55 m; swath 264 m; spacing 92.4 m; width 1581.1 m -> 18+1 lines
  const p = plan(AIRCRAFT.multi, base);
  near(p.height, 187.55, 0.05); near(p.spacing, 92.4, 1e-6); assert.equal(p.lines, 19);
});
test("overlap on flat ground equals the plan, and drops when ground rises", () => {
  const flat = plan(AIRCRAFT.multi, base), hill = plan(AIRCRAFT.multi, { ...base, relief: 40 });
  near(flat.sideHigh, 65, 1e-9); near(flat.frontHigh, 75, 1e-9);
  assert.ok(hill.sideHigh < 65 && hill.frontHigh < 75 && hill.gsdHigh < 5);
});
test("finer pixels cost more photos and more time", () => {
  const a = plan(AIRCRAFT.wing, base), b = plan(AIRCRAFT.wing, { ...base, gsd: 3 });
  assert.ok(b.photos > a.photos && b.airMin > a.airMin);
});
test("fixed-wing needs fewer flights on a large block", () => {
  const big = { ...base, area: 2000 };
  assert.ok(plan(AIRCRAFT.wing, big).flights < plan(AIRCRAFT.multi, big).flights);
});
test("gates fail on one bad value", () => {
  const f = { gsd: 5, front: 76, side: 66, blur: .2, rmseXY: 5, rmseZ: 9 }, t = { gsd: 5, front: 75, side: 65 };
  assert.ok(gates(f, t).every(g => g[1]));
  assert.equal(gates({ ...f, side: 50 }, t).filter(g => !g[1]).length, 1);
});
test("Yamane sample sizes", () => {
  assert.equal(yamane(1000, .05), 286); assert.equal(yamane(1000, .1), 91); assert.equal(control(500, false).gcp, 13);
});
