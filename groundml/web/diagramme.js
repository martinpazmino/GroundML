"use strict";
/* Diagramme der Widgets (dataviz: dünne Marken, Haarlinien, Werte in Textfarbe, Tooltip auf jeder Marke, Legende ab
   zwei Reihen, jede Zahl auch in einer Tabelle des Widgets). Farben der Klassen: --c1 … (geprüft gegen --flaeche). */

function breiteVon(container, min = 320) { return Math.max(min, Math.floor((container.clientWidth || 800) - 4)); }
function skala(d0, d1, r0, r1) { const k = (r1 - r0) / ((d1 - d0) || 1); return (v) => r0 + (v - d0) * k; }
function ticks(d0, d1, n = 5) {
  const roh = (d1 - d0) / n, p = 10 ** Math.floor(Math.log10(roh || 1)), m = roh / p;
  const schritt = (m >= 5 ? 10 : m >= 2 ? 5 : m >= 1 ? 2 : 1) * p;
  const out = [];
  for (let v = Math.ceil(d0 / schritt) * schritt; v <= d1 + 1e-9; v += schritt) out.push(Number(v.toFixed(10)));
  return out;
}
function legende(eintraege) {
  return el("div", { klasse: "legende" }, eintraege.map(([form, f, text]) =>
    el("span", {}, el("i", { klasse: form, stil: `--farbe:${f}` }), text)));
}
function trefferTipp(ziel, inhalt) {
  ziel.addEventListener("pointermove", (e) => tipp(e, inhalt()));
  ziel.addEventListener("pointerleave", tippWeg);
  ziel.addEventListener("focus", (e) => { const b = ziel.getBoundingClientRect(); tipp({ clientX: b.right, clientY: b.top }, inhalt()); });
  ziel.addEventListener("blur", tippWeg);
}

/* Wald: balanced accuracy mit 95-%-Intervall über Bohrungen je Modell und Baseline; Haarlinie = Hürde. */
function waldDiagramm(container, zeilen) {
  const W = breiteVon(container), links = Math.min(300, Math.max(180, W * 0.3)), rechts = 124, zeile = 30;
  const H = 34 + zeilen.length * zeile + 26;
  const x = skala(0, 1, links, W - rechts);
  const s = svg("svg", { klasse: "diagramm", viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img",
    "aria-label": "Balanced accuracy je Modell und Baseline mit 95-%-Intervall über Bohrungen" });
  for (const t of [0, 0.25, 0.5, 0.75, 1]) {
    s.append(svg("line", { klasse: "gitter", x1: x(t), x2: x(t), y1: 22, y2: H - 22 }));
    s.append(svg("text", { x: x(t), y: H - 6, "text-anchor": "middle", klasse: "zahl", text: t.toFixed(2) }));
  }
  const huerden = zeilen.filter((z) => z.huerde).map((z) => z.balanced_accuracy);
  const huerde = huerden.length ? Math.max(...huerden) : null;
  if (huerde !== null) {
    s.append(svg("line", { x1: x(huerde), x2: x(huerde), y1: 16, y2: H - 22, stroke: farbe("--warn"), "stroke-width": 1.5 }));
    s.append(svg("text", { x: x(huerde), y: 12, "text-anchor": "middle", klasse: "stark", text: `Hürde ${huerde.toFixed(2)}` }));
  }
  const hell = farbe("--text"), leise = farbe("--leise"), gruen = farbe("--gruen"), flaeche = farbe("--flaeche");
  zeilen.forEach((z, i) => {
    const y = 34 + i * zeile + zeile / 2;
    const name = (z.gewaehlt ? "★ " : "") + z.modell;
    s.append(svg("text", { x: links - 12, y: y + 4, "text-anchor": "end", klasse: z.baseline ? "" : "stark", text: name }));
    const f = z.gewaehlt ? gruen : z.baseline ? leise : hell;
    s.append(svg("line", { x1: x(z.balanced_accuracy_lo), x2: x(z.balanced_accuracy_hi), y1: y, y2: y, stroke: f, "stroke-width": 2, "stroke-linecap": "round" }));
    const hohl = z.baseline;
    s.append(svg("circle", { cx: x(z.balanced_accuracy), cy: y, r: 5.5, fill: hohl ? flaeche : f, stroke: hohl ? f : flaeche,
      "stroke-width": 2, "stroke-dasharray": z.baseline && !z.huerde ? "2 2" : null }));
    s.append(svg("text", { x: W - rechts + 18, y: y + 4, klasse: "stark zahl",
      text: `${zahl(z.balanced_accuracy)} [${zahl(z.balanced_accuracy_lo)}–${zahl(z.balanced_accuracy_hi)}]` }));
    const treffer = svg("rect", { klasse: "treffer", x: 0, y: y - zeile / 2, width: W, height: zeile, tabindex: 0 });
    trefferTipp(treffer, () => [el("b", { text: z.modell }),
      ttZeile(`${zahl(z.balanced_accuracy)} [${zahl(z.balanced_accuracy_lo)}–${zahl(z.balanced_accuracy_hi)}]`, "balanced accuracy"),
      ttZeile(zahl(z.macro_f1), "Makro-F1"), ttZeile(zahl(z.kappa), "κ"), ttZeile(zahl(z.brier), "Brier"),
      el("div", { klasse: "leise", text: z.gewaehlt ? "gewählt (Ein-Standardfehler-Regel)" : z.huerde ? "Baseline: Hürde" : z.baseline ? "nicht unabhängig: keine Hürde" : "Modell" })]);
    s.append(treffer);
  });
  return el("div", {}, s, legende([["punkt", hell, "Modell"], ["punkt", gruen, "★ gewählt"], ["hohl", leise, "Baseline (Hürde)"],
    ["linie", farbe("--warn"), "Hürde = beste unabhängige Baseline"]]));
}

/* Konfusionsmatrix: Fenster je beobachteter (Zeile) und vorhergesagter (Spalte) Klasse; eine Farbe, hell = viele. */
function konfusionsMatrix(container, klassen, wahr, vorh, fenster, anteil) {
  const k = klassen.length, links = 150, oben = 70;
  const zelle = Math.max(44, Math.min(84, Math.floor((breiteVon(container) - links - 20) / k)));
  const W = links + k * zelle + 10, H = oben + k * zelle + 10;
  const zaehl = klassen.map(() => klassen.map(() => []));
  wahr.forEach((w, i) => { const a = klassen.indexOf(w), b = klassen.indexOf(vorh[i]); if (a >= 0 && b >= 0) zaehl[a][b].push(i); });
  const max = Math.max(1, ...zaehl.flat().map((z) => z.length));
  const leer = farbe("--flaeche-2");
  const tief = [14, 61, 126], hoch = [132, 185, 243];          // #0e3d7e → #84b9f3 (eine Farbe, hell = viele)
  const ton = (t) => `rgb(${tief.map((v, j) => Math.round(v + (hoch[j] - v) * t)).join(",")})`;
  const s = svg("svg", { klasse: "diagramm", viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "aria-label": "Konfusionsmatrix" });
  s.append(svg("text", { x: links + (k * zelle) / 2, y: 14, "text-anchor": "middle", klasse: "stark", text: "vorhergesagt →" }));
  s.append(svg("text", { x: 8, y: oben - 8, klasse: "stark", text: "beobachtet ↓" }));
  klassen.forEach((c, j) => {
    const g = svg("g", { transform: `translate(${links + j * zelle + zelle / 2},${oben - 10}) rotate(-28)` });
    g.append(svg("text", { "text-anchor": "start", text: c.length > 16 ? c.slice(0, 15) + "…" : c }));
    s.append(g);
  });
  klassen.forEach((c, i) => {
    s.append(svg("rect", { x: 8, y: oben + i * zelle + zelle / 2 - 5, width: 10, height: 10, rx: 2, fill: klassenFarbe(c, klassen) }));
    s.append(svg("text", { x: 24, y: oben + i * zelle + zelle / 2 + 4, klasse: "stark", text: c.length > 17 ? c.slice(0, 16) + "…" : c }));
    const zeilenSumme = zaehl[i].reduce((a, z) => a + z.length, 0);
    klassen.forEach((d, j) => {
      const n = zaehl[i][j].length, t = n / max;
      const x0 = links + j * zelle, y0 = oben + i * zelle;
      const r = svg("rect", { x: x0 + 1, y: y0 + 1, width: zelle - 2, height: zelle - 2, rx: 4, fill: n ? ton(t) : leer, tabindex: 0 });
      const text = anteil ? (zeilenSumme ? `${Math.round((100 * n) / zeilenSumme)} %` : "–") : String(n);
      s.append(r);
      s.append(svg("text", { x: x0 + zelle / 2, y: y0 + zelle / 2 + 5, "text-anchor": "middle", "pointer-events": "none", text,
        style: `fill:${n && t > 0.55 ? "#0b0b0b" : "#ffffff"};font-size:14px;font-weight:${i === j ? 700 : 400}` }));
      trefferTipp(r, () => [el("b", { text: `${n} Fenster` }), ttZeile(c, "beobachtet"), ttZeile(d, "vorhergesagt"),
        n ? el("div", { klasse: "leise", text: zaehl[i][j].map((x) => fenster[x].bohrung_id).join(", ") }) : null]);
    });
  });
  return s;
}

/* Ringe über Station: eine Bahn je Klasse; Wäsche = Längsschnitt, Strich = Vorhersage (blass = außerhalb der
   Anwendbarkeit), Raute = beobachtete Klasse an einer Referenzbohrung. Fadenkreuz mit allen Werten des Rings. */
function ringeDiagramm(container, ringe, klassen, bohrungen) {
  const W = breiteVon(container, 480), links = 150, rechts = 16, oben = 30, bahn = 34, unten = 28;
  const H = oben + klassen.length * bahn + unten;
  const st = ringe.map((r) => r.station_schneidrad ?? r.station_ring ?? r.ring);
  const lo = Math.min(...st), hi = Math.max(...st);
  const x = skala(lo, hi, links, W - rechts);
  const yBahn = (c) => oben + klassen.indexOf(c) * bahn;
  const s = svg("svg", { klasse: "diagramm", viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img",
    "aria-label": "Vorhersage je Ring, Längsschnitt und Bohrungen über der Station" });
  klassen.forEach((c, i) => {
    const y = oben + i * bahn;
    s.append(svg("line", { klasse: "gitter", x1: links, x2: W - rechts, y1: y + bahn, y2: y + bahn }));
    s.append(svg("rect", { x: 8, y: y + bahn / 2 - 5, width: 10, height: 10, rx: 2, fill: klassenFarbe(c, klassen) }));
    s.append(svg("text", { x: 24, y: y + bahn / 2 + 4, klasse: "stark", text: c.length > 17 ? c.slice(0, 16) + "…" : c }));
  });
  s.append(svg("line", { klasse: "achse", x1: links, x2: W - rechts, y1: H - unten, y2: H - unten }));
  for (const t of ticks(lo, hi, Math.max(3, Math.floor((W - links) / 110)))) {
    s.append(svg("line", { klasse: "achse", x1: x(t), x2: x(t), y1: H - unten, y2: H - unten + 4 }));
    s.append(svg("text", { x: x(t), y: H - 8, "text-anchor": "middle", klasse: "zahl", text: t.toLocaleString("de-DE") }));
  }
  // Längsschnitt als Wäsche: zusammenhängende Ringe derselben Einheit
  let start = 0;
  for (let i = 1; i <= ringe.length; i++) {
    const c = ringe[start].laengsschnitt_einheit;
    if (i < ringe.length && ringe[i].laengsschnitt_einheit === c) continue;
    if (klassen.includes(c)) {
      const x0 = x(st[start]), x1 = x(st[i - 1]);
      s.append(svg("rect", { x: Math.min(x0, x1) - 1, y: yBahn(c) + 3, width: Math.abs(x1 - x0) + 2, height: bahn - 6, rx: 3,
        fill: klassenFarbe(c, klassen), "fill-opacity": 0.16 }));
    }
    start = i;
  }
  // Vorhersage je Ring
  ringe.forEach((r, i) => {
    if (!klassen.includes(r.vorhersage)) return;
    const innen = r.anwendbar !== "nein";
    s.append(svg("rect", { x: x(st[i]) - 1, y: yBahn(r.vorhersage) + bahn / 2 - 7, width: 2, height: 14, rx: 1,
      fill: klassenFarbe(r.vorhersage, klassen), "fill-opacity": innen ? 1 : 0.3 }));
  });
  // Bohrungen (Referenzfenster)
  const flaeche = farbe("--flaeche");
  for (const b of bohrungen) {
    if (b.station === null || b.station < lo || b.station > hi) continue;
    const bx = x(b.station);
    s.append(svg("line", { x1: bx, x2: bx, y1: oben - 4, y2: H - unten, stroke: farbe("--achse"), "stroke-width": 1 }));
    s.append(svg("text", { x: bx, y: oben - 8, "text-anchor": "middle", text: b.bohrung_id }));
    if (klassen.includes(b.wahr)) {
      const by = yBahn(b.wahr) + bahn / 2;
      s.append(svg("rect", { x: bx - 5, y: by - 5, width: 10, height: 10, transform: `rotate(45 ${bx} ${by})`,
        fill: klassenFarbe(b.wahr, klassen), stroke: flaeche, "stroke-width": 2 }));
    }
  }
  // Fadenkreuz
  const kreuz = svg("line", { klasse: "fadenkreuz", y1: oben - 4, y2: H - unten, visibility: "hidden" });
  s.append(kreuz);
  const flaecheTreffer = svg("rect", { klasse: "treffer", x: links, y: oben - 4, width: W - rechts - links, height: H - unten - oben + 4 });
  flaecheTreffer.addEventListener("pointermove", (e) => {
    const m = s.getScreenCTM().inverse();
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(m);
    let best = 0, abst = Infinity;
    st.forEach((v, i) => { const d = Math.abs(x(v) - p.x); if (d < abst) { abst = d; best = i; } });
    const r = ringe[best];
    kreuz.setAttribute("x1", x(st[best])); kreuz.setAttribute("x2", x(st[best])); kreuz.setAttribute("visibility", "visible");
    const pMax = Math.max(...klassen.map((c) => r[`p[${c}]`] ?? 0));
    tipp(e, [el("b", { text: `Ring ${r.ring} · Station ${Number(st[best]).toLocaleString("de-DE")}` }),
      ttZeile(r.vorhersage ?? "–", `Vorhersage (p ${zahl(pMax)})`, klassenFarbe(r.vorhersage, klassen)),
      ttZeile(r.konforme_menge || "leer", "konforme Menge"), ttZeile(r.laengsschnitt_einheit ?? "–", "Längsschnitt"),
      ttZeile(r.abstand_bohrung === null || r.abstand_bohrung === undefined ? "–" : `${zahl(r.abstand_bohrung, 0)} m`, `zur Bohrung ${r.naechste_bohrung ?? ""}`),
      ttZeile(r.anwendbar === "nein" ? "nein" : "ja", "im Bereich der Anwendbarkeit")]);
  });
  flaecheTreffer.addEventListener("pointerleave", () => { kreuz.setAttribute("visibility", "hidden"); tippWeg(); });
  s.append(flaecheTreffer);
  return el("div", {}, s, legende([
    ...klassen.map((c) => ["", klassenFarbe(c, klassen), c]),
  ]), el("p", { klasse: "leise klein", stil: "margin:4px 0 0",
    text: "Je Bahn: blasse Fläche = Längsschnitt, Strich = Vorhersage des Rings (blass: außerhalb des Bereichs der Anwendbarkeit), Raute = beobachtete Klasse an einer Referenzbohrung." }));
}

/* Übereinstimmung mit dem Längsschnitt je Abstandsband (H12): Säulen mit 95-%-Intervall, n darunter. */
function abstandDiagramm(container, baender) {
  const W = Math.min(breiteVon(container), 720), links = 46, unten = 46, oben = 18, H = 250;
  const zeilen = baender.filter((b) => b.ringe > 0);
  const band = (W - links - 10) / Math.max(1, zeilen.length);
  const y = skala(0, 1, H - unten, oben);
  const s = svg("svg", { klasse: "diagramm", viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img",
    "aria-label": "Übereinstimmung mit dem Längsschnitt nach Abstand zur nächsten Bohrung" });
  for (const t of [0, 0.25, 0.5, 0.75, 1]) {
    s.append(svg("line", { klasse: t === 0 ? "achse" : "gitter", x1: links, x2: W - 10, y1: y(t), y2: y(t) }));
    s.append(svg("text", { x: links - 6, y: y(t) + 4, "text-anchor": "end", klasse: "zahl", text: t.toFixed(2) }));
  }
  const f = farbe("--c1"), hell = farbe("--text");
  zeilen.forEach((b, i) => {
    const cx = links + band * i + band / 2, breite = Math.min(24, band * 0.5);
    const top = y(b.uebereinstimmung), basis = y(0), r = Math.min(4, (basis - top) / 2);
    s.append(svg("path", { fill: f, d: `M${cx - breite / 2},${basis} V${top + r} Q${cx - breite / 2},${top} ${cx - breite / 2 + r},${top} H${cx + breite / 2 - r} Q${cx + breite / 2},${top} ${cx + breite / 2},${top + r} V${basis} Z` }));
    if (b.lo !== null && b.hi !== null) {
      s.append(svg("line", { x1: cx, x2: cx, y1: y(b.lo), y2: y(b.hi), stroke: hell, "stroke-width": 1.5 }));
      s.append(svg("line", { x1: cx - 5, x2: cx + 5, y1: y(b.lo), y2: y(b.lo), stroke: hell, "stroke-width": 1.5 }));
      s.append(svg("line", { x1: cx - 5, x2: cx + 5, y1: y(b.hi), y2: y(b.hi), stroke: hell, "stroke-width": 1.5 }));
    }
    s.append(svg("text", { x: cx + breite / 2 + 4, y: top - 4, klasse: "stark zahl", text: zahl(b.uebereinstimmung) }));
    s.append(svg("text", { x: cx, y: H - unten + 16, "text-anchor": "middle", klasse: "stark", text: b.band }));
    s.append(svg("text", { x: cx, y: H - unten + 31, "text-anchor": "middle", klasse: "zahl", text: `n = ${b.ringe}` }));
    const treffer = svg("rect", { klasse: "treffer", x: cx - band / 2, y: oben, width: band, height: H - unten - oben, tabindex: 0 });
    trefferTipp(treffer, () => [el("b", { text: `${b.band} zur nächsten Bohrung` }),
      ttZeile(`${zahl(b.uebereinstimmung)} [${zahl(b.lo)}–${zahl(b.hi)}]`, "wie Längsschnitt"), ttZeile(String(b.ringe), "Ringe (im Bereich der Anwendbarkeit)")]);
    s.append(treffer);
  });
  return s;
}

/* H09: dieselbe Kennzahl, zwei Arten zu teilen; eine Farbe, die Namen tragen die Bedeutung. */
function paarBalken(container, paare) {
  const W = Math.min(breiteVon(container), 720), links = 250, rechts = 60, zeile = 40, H = paare.length * zeile + 30;
  const x = skala(0, 1, links, W - rechts);
  const s = svg("svg", { klasse: "diagramm", viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "aria-label": "Balanced accuracy: zufällige Splits gegen Bohrung" });
  for (const t of [0, 0.25, 0.5, 0.75, 1]) {
    s.append(svg("line", { klasse: t === 0 ? "achse" : "gitter", x1: x(t), x2: x(t), y1: 4, y2: H - 22 }));
    s.append(svg("text", { x: x(t), y: H - 6, "text-anchor": "middle", klasse: "zahl", text: t.toFixed(2) }));
  }
  const f = farbe("--c1");
  paare.forEach(([name, wert], i) => {
    const y = 8 + i * zeile, h = 22, b = Math.max(0, x(wert) - x(0)), r = Math.min(4, b / 2);
    s.append(svg("text", { x: links - 10, y: y + h / 2 + 4, "text-anchor": "end", klasse: "stark", text: name }));
    s.append(svg("path", { fill: f, d: `M${x(0)},${y} H${x(0) + b - r} Q${x(0) + b},${y} ${x(0) + b},${y + r} V${y + h - r} Q${x(0) + b},${y + h} ${x(0) + b - r},${y + h} H${x(0)} Z` }));
    s.append(svg("text", { x: x(0) + b + 6, y: y + h / 2 + 4, klasse: "stark zahl", text: zahl(wert) }));
  });
  return s;
}
