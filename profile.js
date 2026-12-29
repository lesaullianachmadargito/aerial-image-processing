/* Side view of three neighbouring flight lines over a hill. Used by the page and by the report. */
window.drawProfile = function (s, a, o, r) {
  const NS = "http://www.w3.org/2000/svg", n0 = v => Math.round(v).toLocaleString("en-US");
  const el = (n, at, t) => { const x = document.createElementNS(NS, n); for (const k in at) x.setAttribute(k, at[k]); if (t) x.textContent = t; s.append(x); };
  s.innerHTML = "";
  const k = 215 / Math.max(r.height * 1.12, o.relief * 1.4, 130), base = 268, fw = o.gsd / 100 * a.px, kx = 420 / (fw * (1 + 2 * (1 - o.side / 100))), y = v => base - v * k;
  const hill = x => o.relief * Math.exp(-(((x - 350) / 105) ** 2)), path = [];
  for (let x = 0; x <= 700; x += 7) path.push(`${x},${y(hill(x)).toFixed(1)}`);
  if (r.height > 120) {
    el("line", { x1: 0, x2: 700, y1: y(120), y2: y(120), stroke: "#a63a00", "stroke-width": 1.5, "stroke-dasharray": "7 5" });
    el("text", { x: 6, y: y(120) - 6, fill: "#a63a00", "font-size": 13 }, "120 m limit");
  }
  [-1, 0, 1].forEach(i => {
    const X = 350 + i * r.spacing * kx, half = fw * kx / 2;
    el("path", { d: `M${X} ${y(r.height)}L${X - half} ${base}L${X + half} ${base}Z`, fill: "#1d6d99", "fill-opacity": .13, stroke: "#1d6d99", "stroke-width": 1 });
  });
  el("polygon", { points: `0,300 0,${base} ${path.join(" ")} 700,${base} 700,300`, fill: "#dfe9d3", stroke: "#5b7a45", "stroke-width": 1.5 });
  [-1, 0, 1].forEach(i => el("path", { d: `M${350 + i * r.spacing * kx - 11} ${y(r.height)}h22m-11 -6v12`, stroke: "#b0115f", "stroke-width": 4, fill: "none" }));
  el("text", { x: 694, y: Math.max(16, y(r.height) - 10), "text-anchor": "end", fill: "#14253d", "font-size": 14 }, `${n0(r.height)} m above take-off`);
  if (r.height > o.relief + 20) el("text", { x: 350, y: Math.min(292, y(o.relief) + 22), "text-anchor": "middle", fill: "#14253d", "font-size": 14, "font-weight": 700 }, `${n0(r.sideHigh)}% overlap here`);
  el("text", { x: 40, y: 290, fill: "#14253d", "font-size": 14 }, `${o.side}% here`);
};
