(() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const D = window.D, P = window.Planner, NS = "http://www.w3.org/2000/svg";
  const n0 = v => Math.round(v).toLocaleString("en-US"), n1 = v => v.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const rows = (tb, list) => { tb.innerHTML = list.map(r => `<tr${r.hot ? " data-hot" : ""}>${r.c.map((c, i) => i ? `<td${r.l && r.l.includes(i) ? ' class="l"' : ""}>${c}</td>` : `<th scope="row">${c}</th>`).join("")}</tr>`).join(""); };
  const press = (box, fn) => box.addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; $$("button", box).forEach(x => x.setAttribute("aria-pressed", x === b)); fn(b.dataset); });
  const el = (n, a, parent) => { const x = document.createElementNS(NS, n); for (const k in a) x.setAttribute(k, a[k]); parent && parent.append(x); return x; };

  /* ---------- header: one survey pass over the block ---------- */
  const cv = $("#hero"), cx = cv.getContext("2d"), pic = new Image(), pts = D.site.points;
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let raf;
  function drawHero(t) {
    const W = cv.width, H = cv.height, lanes = 4, lane = H / lanes;
    cx.drawImage(pic, 0, 0, W, H);
    const pos = t * lanes, k = Math.min(lanes - 1, Math.floor(pos)), f = Math.min(1, pos - k);
    const x = k % 2 ? W * (1 - f) : W * f;
    let n = 0;
    cx.fillStyle = "#fff"; cx.strokeStyle = "#14253d"; cx.lineWidth = 2;
    for (const [px, py] of pts) {
      const X = px * W, Y = py * H, l = Math.min(lanes - 1, Math.floor(Y / lane));
      if (l < k || (l === k && (k % 2 ? X >= x : X <= x)) || t >= 1) { n++; cx.beginPath(); cx.arc(X, Y, 6, 0, 7); cx.fill(); cx.stroke(); }
    }
    if (t < 1) {
      cx.fillStyle = "rgba(176,17,95,.9)"; cx.fillRect(x - 2, k * lane, 4, lane);
      cx.strokeStyle = "#b0115f"; cx.lineWidth = 3; cx.setLineDash([16, 10]); cx.beginPath();
      for (let i = 0; i <= k; i++) { const y = (i + .5) * lane, a = i % 2 ? W : 0, b = i < k ? W - a : x; if (i) cx.lineTo(a, y); else cx.moveTo(a, y); cx.lineTo(b, y); }
      cx.stroke(); cx.setLineDash([]);
    }
    $("#heroN").textContent = n;
  }
  function play() {
    cancelAnimationFrame(raf);
    if (still) return drawHero(1);
    const t0 = performance.now();
    (function step(now) { const t = Math.min(1, (now - t0) / 6500); drawHero(t); if (t < 1) raf = requestAnimationFrame(step); })(t0);
  }
  pic.onload = play; pic.src = "img/block.jpg";
  $("#heroT").textContent = `palms counted on ${n1(D.site.ha)} hectares, ${n0(D.site.per_ha)} per hectare`;
  $("#replay").onclick = play;

  /* ---------- planner ---------- */
  const S = { craft: "wing" }, I = { area: $("#iArea"), gsd: $("#iGsd"), side: $("#iSide"), relief: $("#iRel") };
  function planner() {
    const o = { area: +I.area.value, gsd: +I.gsd.value, side: +I.side.value, front: 75, relief: +I.relief.value, ratio: 1.6 }, a = P.AIRCRAFT[S.craft], r = P.plan(a, o);
    $("#oArea").textContent = n0(o.area) + " ha"; $("#oGsd").textContent = o.gsd + " cm"; $("#oSide").textContent = o.side + "%"; $("#oRel").textContent = o.relief + " m";
    const low = r.height <= o.relief + 20, okH = r.height <= 120, okO = r.sideHigh >= 58 && !low;
    const need = Math.ceil((1 - .42 * (r.height - o.relief) / r.height) * 100), small = 120 * a.sw / (a.f * a.px) * 100;
    $("#verdict").innerHTML = [
      low ? [0, `The aircraft would pass less than 20 m above the hill. Take off from higher ground or follow the terrain.`]
        : okO ? [1, `Side overlap on the hill is ${n0(r.sideHigh)}%. Enough to build a surface model.`] : [0, `Side overlap on the hill falls to ${n0(r.sideHigh)}%. ${need <= 85 ? `Set ${need}% to keep 58% there.` : "Fly the hill as a separate block."}`],
      okH ? [1, `Height ${n0(r.height)} m is inside the 120 m limit.`] : [0, `Height ${n0(r.height)} m is above the 120 m limit. Get approval, or use ${n1(small)} cm pixels with this camera.`],
      r.blurPx <= .5 ? [1, `Motion blur is ${r.blurPx.toFixed(2)} pixel at 1/${a.shutter} s.`] : [0, `Motion blur is ${r.blurPx.toFixed(2)} pixel. Fly slower or use a faster shutter.`]
    ].map(([k, t]) => `<li${k ? "" : ' class="no"'}>${t}</li>`).join("");
    const c = P.control(o.area, true), h = Math.floor(r.siteMin / 60), m = Math.round(r.siteMin % 60);
    rows($("#planTable tbody"), [["Flight lines", n0(r.lines)], ["Flights with 20% battery left", n0(r.flights)], ["Time on site", `${h} h ${m} min`], ["Photos", n0(r.photos)], ["Storage", n0(r.storageGB) + " GB"],
      ["Control points, RTK aircraft", `${c.gcp}, plus ${c.check} for checking`], ["Pixel size on the hill", n1(Math.max(0, r.gsdHigh)) + " cm"]].map(c => ({ c })));
    window.drawProfile($("#profile"), a, o, r);
  }
  press($("#craft"), d => { S.craft = d.a; planner(); });
  Object.values(I).forEach(i => i.addEventListener("input", planner));
  planner();

  /* ---------- photogrammetry ---------- */
  const O = D.photo;
  $("#photoLead").textContent = O.lead;
  $("#photoCap").textContent = O.caption;
  rows($("#cpTable tbody"), O.table.map((r, i) => ({ hot: i === O.table.length - 1, c: [r.name, r.n, n1(r.xy) + " cm", n1(r.z) + " cm"] })));
  $("#photoSop").innerHTML = O.sop.map(t => `<li>${t}</li>`).join("");
  const keyHtml = k => k.map(([c, t]) => `<li><i style="background:${c}"></i>${t}</li>`).join("");
  const setSurf = s => { $("#surfImg").src = `img/${s}.jpg`; $("#surfTag").textContent = O.layers[s].name; $("#surfKey").innerHTML = keyHtml(O.layers[s].key); };
  press($("#surf"), d => setSurf(d.s)); setSurf("dsm");
  const sw = $("#swipe");
  $("input", sw).addEventListener("input", e => sw.style.setProperty("--x", e.target.value + "%"));

  /* ---------- palms ---------- */
  const T = D.palm;
  $("#palmLead").textContent = T.lead;
  rows($("#palmTable tbody"), T.table.map(c => ({ c })));
  $("#palmLimits").innerHTML = T.limits.map(t => `<p>${t}</p>`).join("");
  $("#tileSeg").innerHTML = T.tiles.map((t, i) => `<button type="button" data-i="${i}" aria-pressed="${!i}">${t.name}</button>`).join("");
  const tile = i => {
    const t = T.tiles[i], b = $("#tiles");
    b.innerHTML = `<img src="img/${t.img}" alt="Drone tile: ${t.labelled} labelled palms, ${t.counted} counted" width="768" height="768">`;
    const s = el("svg", { viewBox: "0 0 256 256" }, b);
    t.tp.forEach(([x, y]) => el("circle", { cx: x, cy: y, r: 4, fill: "#fff", stroke: "#14253d", "stroke-width": 1.4 }, s));
    t.fp.forEach(([x, y]) => el("path", { d: `M${x - 4} ${y - 4}l8 8m0 -8l-8 8`, stroke: "#ff9d00", "stroke-width": 2.6 }, s));
    t.fn.forEach(([x, y]) => el("circle", { cx: x, cy: y, r: 5, fill: "none", stroke: "#ff2d9b", "stroke-width": 2.4 }, s));
  };
  press($("#tileSeg"), d => tile(+d.i)); tile(0);

  /* ---------- land change ---------- */
  const L = D.land;
  $("#changeH").textContent = L.title; $("#changeLead").textContent = L.lead;
  rows($("#periodTable tbody"), L.periods.map(p => ({ hot: p.hot, c: [p.name, n0(p.ha), n0(p.buf)] })));
  $("#lossKey").innerHTML = keyHtml(L.key);
  press($("#yearSeg"), d => { $("#s2").src = `img/s2_${d.y}.jpg`; });
  const sites = $("#lySites"), info = $("#siteNote");
  L.sites.forEach(s => {
    const g = el("g", { class: "pin", tabindex: 0, role: "button", "aria-label": `Site ${s.rank}, grid ${s.grid}, ${s.ha} hectares` }, sites);
    el("circle", { cx: s.x * 1000, cy: s.y * 1000, r: 5 + Math.sqrt(s.ha) * 3.2, fill: s.rank <= 10 ? "#b0115f" : "#fff", "fill-opacity": .9, stroke: s.rank <= 10 ? "#fff" : "#b0115f", "stroke-width": 3 }, g);
    const show = () => { info.textContent = `Site ${s.rank}, grid ${s.grid}: ${s.ha} ha changed in ${s.year}. Greenness ${s.ndvi ?? "not visible"} on ${s.image ?? "all dates"}. ${s.ask}`; };
    g.addEventListener("mouseenter", show); g.addEventListener("focus", show); g.addEventListener("click", show);
  });
  info.textContent = L.note;
  rows($("#siteTable tbody"), L.stops.map(s => ({ l: [1], c: [s.stop, s.grid, s.sites, n1(s.ha)] })));
  const tog = (c, l) => { const f = () => { l.style.display = c.checked ? "" : "none"; l.hidden = false; }; c.addEventListener("change", f); f(); };
  tog($("#cLoss"), $("#lyLoss")); tog($("#cRiver"), $("#lyRiver")); tog($("#cSites"), sites);

  /* ---------- fire ---------- */
  const F = D.fire;
  $("#fireH").textContent = F.title; $("#fireLead").textContent = F.lead;
  rows($("#fireTable tbody"), F.tests.map(t => ({ c: [t.test_year, n0(t.hotspots), Math.round(t.top20_model) + "%", Math.round(t.top20_past_fires_only) + "%"] })));
  const mx = Math.max(...F.years.map(y => y[1]));
  $("#fireYears tbody").innerHTML = F.years.map(([y, n]) => `<tr><th scope="row">${y}</th><td style="width:70%;padding-left:14px"><span style="display:block;height:13px;width:${Math.max(.6, n / mx * 100)}%;background:${n > 100 ? "#bd0026" : "#8b9aa7"}"></span></td><td>${n}</td></tr>`).join("");
  const fp = $("#firePts"); fp.setAttribute("viewBox", `0 0 ${F.nx} ${F.ny}`);
  F.points.forEach(([x, y, n]) => el("circle", { cx: x + .5, cy: y + .5, r: .45 + Math.min(.5, n * .08), fill: "#fff", stroke: "#14253d", "stroke-width": .22 }, fp));

  $("#xlNote").textContent = D.notes.xlsx; $("#csvNote").textContent = D.notes.csv;
  $("#limits").innerHTML = D.limits.map(t => `<li>${t}</li>`).join("");
})();
