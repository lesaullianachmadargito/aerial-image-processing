/* Aerial mission maths. No page code here, so the same file runs in the browser and in Node tests. */
(function (root) {
  const AIRCRAFT = {
    wing: { name: "Fixed-wing mapper, 42 MP full frame, 35 mm lens", sw: 35.9, sh: 24.0, f: 35, px: 7952, py: 5304,
            speed: 17, endurance: 75, turn: 260, transit: 6, interval: 0.7, shutter: 1600 },
    multi: { name: "Multirotor, 20 MP 4/3 sensor, 12.3 mm lens", sw: 17.3, sh: 13.0, f: 12.29, px: 5280, py: 3956,
             speed: 12, endurance: 38, turn: 25, transit: 3, interval: 0.7, shutter: 1600 }
  };

  /* a: aircraft, area in ha, ratio = block length / width, gsd in cm, overlaps in %, relief in m above take-off level */
  function plan(a, o) {
    const gsd = o.gsd / 100;
    const height = gsd * a.f * a.px / a.sw;
    const fw = gsd * a.px, fh = (a.sh * height) / a.f;
    const spacing = fw * (1 - o.side / 100), trigger = fh * (1 - o.front / 100);
    const width = Math.sqrt(o.area * 1e4 / o.ratio), length = width * o.ratio;
    const lines = Math.ceil(width / spacing) + 1;
    const run = length + 2 * trigger;
    const track = lines * run + (lines - 1) * a.turn;
    const speed = Math.min(a.speed, trigger / a.interval);
    const airMin = track / speed / 60;
    const usable = a.endurance * 0.8 - a.transit;
    const flights = Math.max(1, Math.ceil(airMin / usable));
    const photos = lines * (Math.ceil(run / trigger) + 1);
    /* ground that rises toward the camera shrinks the footprint, so overlap drops there */
    const top = Math.max(height - o.relief, 1) / height;
    const sideHigh = Math.max(0, 1 - spacing / (fw * top)) * 100;
    const frontHigh = Math.max(0, 1 - trigger / (fh * top)) * 100;
    return {
      height, spacing, trigger, lines, track, speed, airMin, flights, photos,
      siteMin: airMin + flights * (a.transit + 12),
      blurPx: speed / a.shutter / gsd,
      storageGB: photos * a.px * a.py * 0.45 / 1e9,
      gsdHigh: o.gsd * top, sideHigh, frontHigh,
      haPerFlight: o.area / flights, width, length
    };
  }

  /* Control points: 5 for a small block, then one per 40 ha, plus 30% kept aside as check points */
  function control(area, rtk) {
    const gcp = rtk ? Math.max(3, Math.ceil(area / 150)) : Math.max(5, Math.ceil(area / 40));
    return { gcp, check: Math.max(3, Math.ceil(gcp * 0.3)) };
  }

  /* A flight is accepted only when every gate passes */
  function gates(f, target) {
    return [
      ["Ground resolution", f.gsd <= target.gsd * 1.1],
      ["Front overlap on the highest ground", f.front >= target.front],
      ["Side overlap on the highest ground", f.side >= target.side],
      ["Motion blur under half a pixel", f.blur <= 0.5],
      ["Horizontal check-point error within 1.5 pixels", f.rmseXY <= 1.5 * target.gsd],
      ["Vertical check-point error within 3 pixels", f.rmseZ <= 3 * target.gsd]
    ];
  }

  /* Ground-truth sample size: n = N / (N e^2 + 1), Taro Yamane, as in the RSPO LUCA guidance */
  const yamane = (N, e) => Math.ceil(N / (N * e * e + 1));

  const api = { AIRCRAFT, plan, control, gates, yamane };
  if (typeof module !== "undefined") module.exports = api; else root.Planner = api;
})(this);
