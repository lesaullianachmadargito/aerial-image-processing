(() => {
  const $ = s => document.querySelector(s), D = window.D, P = window.Planner, NS = "http://www.w3.org/2000/svg";
  const n0 = v => Math.round(v).toLocaleString("en-US"), n1 = v => v.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const el = (n, a, p) => { const x = document.createElementNS(NS, n); for (const k in a) x.setAttribute(k, a[k]); p && p.append(x); return x; };
  const rows = (s, list, left = [], hot = -1) => { $(s + " tbody").innerHTML = list.map((r, j) => `<tr${j === hot ? " data-hot" : ""}>${r.map((c, i) => `<td${left.includes(i) ? ' class="l"' : ""}>${c}</td>`).join("")}</tr>`).join(""); };
  const key = k => k.map(([c, t]) => `<li><i style="background:${c}"></i>${t}</li>`).join("");
  const O = D.photo, T = D.palm, L = D.land, F = D.fire, W = D.ops, Q = D.sum;

  const cov = el("svg", { viewBox: "0 0 1764 985", preserveAspectRatio: "xMidYMid slice" }, $("#cov"));
  D.site.points.forEach(([x, y]) => el("circle", { cx: x * 1764, cy: y * 985, r: 6, fill: "#fff", stroke: "#14253d", "stroke-width": 2 }, cov));
  $("#covn").textContent = `Cover: ${n0(D.site.counted)} palms counted on ${n1(D.site.ha)} ha, ${n0(D.site.per_ha)} per hectare. Drone image: M. A. Mohd Ibrahim, OpenAerialMap, CC BY 4.0.`;
  rows("#sum", Q, [1]);

  const wing = P.AIRCRAFT.wing, multi = P.AIRCRAFT.multi, plan = (a, gsd, side) => ({ a, o: { area: 1000, gsd, side, front: 75, relief: 60, ratio: 1.6 } });
  const show = plan(wing, 5, 65); window.drawProfile($("#prof"), wing, show.o, P.plan(wing, show.o));
  rows("#plans", [["Fixed-wing, 5 cm pixels", plan(wing, 5, 65)], ["Fixed-wing, 3 cm pixels", plan(wing, 3, 65)], ["Multirotor, 5 cm pixels", plan(multi, 5, 65)], ["Multirotor, 3.1 cm pixels", plan(multi, 3.1, 65)]].map(([n, p]) => {
    const r = P.plan(p.a, p.o), need = Math.ceil((1 - .42 * (r.height - 60) / r.height) * 100);
    return [n, n0(r.height) + " m", r.height > 120 ? "Needed" : "No", n0(r.lines), n0(r.flights), n1(r.siteMin / 60) + " h", n0(r.photos), n0(r.sideHigh) + "%", need <= 85 ? need + "%" : "Split block"];
  }));

  $("#phl").textContent = O.lead;
  $("#phc").textContent = O.caption;
  $("#ph3").innerHTML = [["ortho", "Orthophoto", []], ["dsm", "Surface model", O.layers.dsm.key], ["dtm", "Ground model", O.layers.dtm.key], ["chm", "Height above ground", O.layers.chm.key]].map(([f, t, k]) => `<div><div class="map"><img src="img/${f}.jpg"></div><p class="cap"><b>${t}.</b> </p><ul class="key" style="margin-top:1mm">${key(k)}</ul></div>`).join("");
  rows("#cp", O.table.map(r => [r.name, n1(r.xy) + " cm", n1(r.z) + " cm"]), [], O.table.length - 1);
  $("#phs").innerHTML = O.sop.map(t => `<li>${t}</li>`).join("");

  $("#pl").textContent = T.lead;
  T.tiles.forEach(t => {
    const b = document.createElement("div"); b.innerHTML = `<div class="map"><img src="img/${t.img}"></div><p class="cap" style="margin-top:.8mm"><b>${t.name}.</b> ${t.labelled} labelled, ${t.counted} counted</p>`;
    const s = el("svg", { viewBox: "0 0 256 256" }, b.firstChild);
    t.tp.forEach(([x, y]) => el("circle", { cx: x, cy: y, r: 4.5, fill: "#fff", stroke: "#14253d", "stroke-width": 1.4 }, s));
    t.fp.forEach(([x, y]) => el("path", { d: `M${x - 5} ${y - 5}l10 10m0 -10l-10 10`, stroke: "#ff9d00", "stroke-width": 3 }, s));
    t.fn.forEach(([x, y]) => el("circle", { cx: x, cy: y, r: 6, fill: "none", stroke: "#ff2d9b", "stroke-width": 2.8 }, s));
    $("#pt").append(b);
  });
  rows("#pr", T.table);
  $("#plim").innerHTML = "<h3>What the errors were</h3>" + T.limits.map(t => `<p>${t.replace("at the top of this page", "on the cover")}</p>`).join("");

  $("#lt").textContent = L.title; $("#ll").textContent = L.lead; $("#lk").innerHTML = key(L.key);
  rows("#lp", L.periods.map(p => [p.name, n0(p.ha), n0(p.buf)]), [], L.periods.findIndex(p => p.hot));
  $("#smp").textContent = n0(L.sample);
  $("#rl").textContent = L.note.replace(/ Turn on.*$/, "") + " Each site gets a rank, a grid reference and one question, so the pilot knows what photo to bring back.";
  L.sites.slice().reverse().forEach(s => el("circle", { cx: s.x * 1000, cy: s.y * 1000, r: 6 + Math.sqrt(s.ha) * 3.6, fill: s.rank <= 10 ? "#b0115f" : "#fff", stroke: s.rank <= 10 ? "#fff" : "#b0115f", "stroke-width": 3 }, $("#rs")));
  rows("#rt", L.sites.slice(0, 10).map(s => [s.rank, s.grid, s.stop, n1(s.ha), s.year, s.ndvi ?? "not visible", s.ask]), [1, 6]);

  $("#ft").textContent = F.title; $("#fl").textContent = F.lead;
  const fp = $("#fp"); fp.setAttribute("viewBox", `0 0 ${F.nx} ${F.ny}`);
  F.points.forEach(([x, y, n]) => el("circle", { cx: x + .5, cy: y + .5, r: .5 + Math.min(.5, n * .08), fill: "#fff", stroke: "#14253d", "stroke-width": .22 }, fp));
  rows("#fx", F.tests.map(t => [t.test_year, n0(t.hotspots), Math.round(t.top20_model) + "%", Math.round(t.top20_past_fires_only) + "%"]));

  $("#ol").textContent = W.lead; $("#or").textContent = W.reading; rows("#ok", W.table);
  $("#osop").innerHTML = W.sop.map(([h, l], i) => `<div><h3>${h}</h3><ol start="${W.sop.slice(0, i).reduce((a, x) => a + x[1].length, 1)}">${l.map(t => `<li>${t}</li>`).join("")}</ol></div>`).join("");
  $("#lim").innerHTML = D.limits.map(t => `<li>${t}</li>`).join("");
  document.querySelectorAll(".f").forEach((f, i) => { f.innerHTML = `<span>Les' Aullian Achmad Argito, Aerial image processing</span><span>${i + 2}</span>`; });
  document.body.dataset.ready = 1;
})();
