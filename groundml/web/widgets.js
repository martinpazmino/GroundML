"use strict";
/* Fenster der Widgets: Steuerung links (was man wählt), Hauptbereich rechts (was herauskommt), unten der Ein- und
   Ausgang wie in der Statuszeile eines Orange-Widgets. Jede Zahl eines Diagramms steht auch in einer Tabelle. */

/* Karten zu jedem Widget (ML34). Ein Widget ohne Karte steht in OHNE_KARTE: tests/test_karten.py verlangt eines von beiden. */
const KARTEN_ZU = {
  paket: ["bohrungsfenster", "ortsbrust"], datenlage: ["bohrungsfenster"], merkmale: ["tpi", "fpi", "se_rot", "penetration", "stuetzdruck"],
  bewertung: ["lobo", "huerden", "balanced_accuracy"], konfusion: ["balanced_accuracy", "ortsbrust"], h09: ["lobo"],
  vorhersage: ["konforme_menge", "anwendbarkeit"], ringe: ["konforme_menge", "anwendbarkeit"], abstand: ["ortsbrust"],
  band: ["erwartungsband"], abweichung: ["abweichungspruefung", "erwartungsband"],
};
const OHNE_KARTE = ["tabelle", "kennwerte", "lda", "lr", "rf", "zusammensetzung", "robustheit", "twin"];

function fensterZeigen() {
  const f = $("fenster"), flaeche = zustand.offen === "workflow", hoehe = scrollY;
  $("leinwand-bereich").hidden = !flaeche;
  f.hidden = flaeche;
  f.textContent = "";
  tippWeg();
  if (flaeche) { leinwandZeichnen(); return; }
  if (zustand.offen === "ueberblick") { f.style.setProperty("--k", "var(--gruen)"); ueberblickZeigen(f); }
  else widgetZeigen(f);
  if (scrollY !== hoehe) scrollTo(0, hoehe);                        // neu gezeichnet, aber an derselben Stelle
}
function widgetZeigen(f) {
  const k = KNOTEN.find((x) => x.id === zustand.offen) || KNOTEN[0];
  f.style.setProperty("--k", `var(--k-${k.kat})`);
  const steuerung = el("div", { klasse: "steuerung" });
  const haupt = el("div", { klasse: "hauptbereich" });
  const fuss = el("div", { klasse: "fenster-fuss" });
  f.append(el("div", { klasse: "fenster-kopf" }, el("span", { klasse: "rund" }, symbol(k.icon)),
    el("h2", { text: k.name }), el("span", { klasse: "zweck", text: k.zweck })),
    el("div", { klasse: "fenster-rumpf" }, steuerung, haupt), fuss);
  if (!zustand.paket && k.id !== "paket") {
    haupt.append(leer("Noch kein Paket. Im Widget Ground-Paket ein Paket von GroundTunnel öffnen oder den Beispielvortrieb laden.",
      el("button", { klasse: "knopf", type: "button", text: "Ground-Paket öffnen", onclick: () => oeffnen("paket") })));
    return;
  }
  const w = WIDGETS[k.id];
  if (typeof w !== "function") {             // Skripte verschiedener Stände (alter Browser-Cache): neu laden hilft
    haupt.append(leer(`Das Widget ${k.name} fehlt in den geladenen Skripten: die Seite neu laden (Strg+F5).`,
      el("button", { klasse: "knopf", type: "button", text: "Neu laden", onclick: () => location.reload() })));
    return;
  }
  w(steuerung, haupt, fuss);
  const karten = (KARTEN_ZU[k.id] || []).map((id) => karteKnopf(karteFinden(id), true)).filter(Boolean);
  if (karten.length) steuerung.append(gruppe("Erklärungen", el("div", { klasse: "karte-liste" }, karten)));
  steuerung.append(nachbarn(k));
}
/* Woher das Widget seine Daten hat und wohin sie gehen: die Verbindungen des Canvas als Verweise */
function nachbarn(k) {
  const zeile = (titel, ids) => ids.length ? el("p", { klasse: "klein nachbarn" }, el("span", { klasse: "leise", text: titel }),
    [...new Set(ids)].filter((id) => sichtbar(nachKennung(id))).map((id) => verweis(id))) : null;
  return gruppe("Im Workflow", zeile("Eingang von", VERBINDUNGEN.filter((v) => v[1] === k.id).map((v) => v[0])),
    zeile("Ausgang nach", VERBINDUNGEN.filter((v) => v[0] === k.id).map((v) => v[1])),
    el("p", { klasse: "klein nachbarn" }, verweis("workflow", "Im Workflow zeigen")));
}
function leer(text, ...mehr) { return el("div", { klasse: "leer-zustand" }, el("p", { text }), ...mehr); }
function gruppe(titel, ...inhalt) { return el("div", { klasse: "gruppe" }, el("h3", { text: titel }), ...inhalt); }
function wahl(werte, aktuell, text, wennGewaehlt) {
  return el("div", { klasse: "wahl", role: "group" }, werte.map((v) =>
    el("button", { type: "button", "aria-pressed": String(v === aktuell), text: text(v), onclick: () => wennGewaehlt(v) })));
}
function klasseChip(name, klassen) {
  return name === null || name === undefined ? el("span", { klasse: "leise", text: "–" })
    : el("span", { klasse: "klasse", stil: `--farbe:${klassenFarbe(name, klassen)}` }, el("i"), name);
}
function tabelle(kopf, zeilen, { zahlen = [] } = {}) {
  return el("div", { klasse: `tabelle-rahmen ${kopf.length <= 4 ? "schmal" : ""}` }, el("table", { klasse: "tabelle" },
    el("thead", {}, el("tr", {}, kopf.map((h, i) => el("th", { klasse: zahlen.includes(i) ? "z" : "", text: h })))),
    el("tbody", {}, zeilen.map((z) => el("tr", { klasse: z.klasse || "" }, (z.zellen || z).map((c, i) =>
      el("td", { klasse: zahlen.includes(i) ? "z" : String(c).length > 70 ? "lang" : "" }, c instanceof Node ? c : String(c ?? "–"))))))));
}
/* Vorschubkraft und FPI roh neben ohne Stützkraft: was davon nur der Druck, also die Tiefe ist */
function stuetzkraftTeil(haupt, s) {
  if (!s) return;                                   // Lauf vor dieser Fassung
  haupt.append(el("h3", { text: "Was an der Vorschubkraft ist nur Stützdruck?" }));
  if (!s.moeglich) { haupt.append(el("p", { klasse: "hinweis", text: satz(`Stützkraft nicht abgezogen: ${s.grund}. Vorschubkraft und FPI zeigen dann auch die Tiefe, nicht nur den Boden.`) })); return; }
  haupt.append(el("p", { klasse: "klein", text: `Stützdruck × Fläche der Ortsbrust (${zahl(s.flaeche_m2, 1)} m²) macht im Median ${prozent(s.anteil)} der Vorschubkraft aus (P5–P95: ${prozent(s.anteil_p5)} bis ${prozent(s.anteil_p95)}). Aussagen über den Boden nutzen nur, was übrig bleibt. „Unsicher“ heißt: 10 % mehr oder weniger Stützkraft ändern den Befund.` }));
  const w = (x) => `${signiert(x.delta)} [${signiert(x.lo)}; ${signiert(x.hi)}]`;
  haupt.append(tabelle(["Größe", "Klassenpaar", "trennt", "δ roh", "δ ohne Stützkraft"],
    (s.vergleich || []).map((z) => [z.groesse === "fpi_median" ? "FPI" : "Kraft", `${z.klasse_a} – ${z.klasse_b}`,
      ({ gleich: "roh und ohne", dreht: "Vorzeichen dreht", "keine Trennung": "nicht" }[z.befund] || z.befund) + (z.fest === false ? " (unsicher)" : ""), w(z.roh), w(z.ohne)])));
}
function groesseZelle(spalte) { return el("span", {}, groesseName(spalte), " ", el("code", { klasse: "leise", text: spalte }), karteKnopf(karteZuSpalte(spalte))); }
function kachel(wert, titel, unter) {
  return el("div", { klasse: "kachel" }, el("div", { klasse: "wert", text: wert }), el("div", { klasse: "titel", text: titel }),
    unter ? el("div", { klasse: "unter", text: unter }) : null);
}
/* Abweichungsprüfung, Frage 1 und 2 (ML32): mehr außerhalb, als das Band zulässt? Mehr Belege, als der Zufall trifft? */
const spanne = (k) => (k ? `${prozent(k[0])} bis ${prozent(k[1])}` : "–");
function gegenSoll(haupt, bd, klassen) {
  const z = bd.zusammenfassung, soll = z.gegen_soll[0].soll, baender = bd.baender[bd.groesse] || {};
  const zeile = (s) => [s.klasse ? klasseChip(s.klasse, klassen) : "alle zusammen", s.ringe, s.ausserhalb, prozent(s.anteil), spanne(s.ki95),
    s.ueberschuss === null ? "zu wenige Ringe" : s.ueberschuss ? "ja" : "nein", s.klasse && baender[s.klasse] ? baender[s.klasse].bohrungen : "–"];
  haupt.append(tabelle(["Klasse im Längsschnitt", "Ringe", "außerhalb", "Anteil", "95 %", `belegt über ${prozent(soll)}?`, "Bohrungen des Bands"],
    [...z.gegen_soll.slice(1), z.gegen_soll[0]].map((s) => ({ klasse: s.ueberschuss ? "gewaehlt" : "", zellen: zeile(s) })), { zahlen: [1, 2, 3, 4, 6] }));
  haupt.append(el("p", { klasse: "leise klein", text: `Das Band lässt ohne jede Ursache ${prozent(soll)} der Ringe außerhalb. Belegt ist mehr nur, wenn das ganze Intervall darüber liegt; es rechnet mit Blöcken benachbarter Ringe, weil Nachbarn zusammenhängen. ${z.ringe_mit_band} von ${z.ringe} Ringen haben ein Band; die Anlaufphase zählt hier nicht mit, weil das Band ohne sie entsteht.` }));
}
function gegenZufall(haupt, bd) {
  const z = bd.zusammenfassung, g = z.gegen_zufall, namen = { geplant: "geplant: Beleg im Lauf ±2 Ringe", rand: "am Rand: langer Beleg oder Stufe, wo der Lauf beginnt oder endet" };
  if (Object.keys(g.regeln).length) {
    haupt.append(tabelle(["Regel", "Läufe", "mit Beleg", "zufällig", "p", "belegt mehr?"], Object.entries(g.regeln).map(([k, r]) =>
      [namen[k], r.laeufe, prozent(r.anteil), prozent(r.zufall), zahl(r.p, 3), r.ueber_zufall ? "ja" : "nein"]), { zahlen: [1, 2, 3, 4] }));
    haupt.append(el("p", { klasse: "leise klein", text: `Zufällig: dieselben Belege, im Kreis entlang des Vortriebs verschoben. ${g.laeufe} von ${g.laeufe_gesamt} Läufen zählen: ganz im gedeckten Bereich und nicht in der Anlaufphase.` }));
  } else haupt.append(el("p", { klasse: "klein", text: `Kein Vergleich mit dem Zufall: ${g.grund}.` }));
  if (z.zufall) haupt.append(el("p", { klasse: "leise klein", text: `Ohne jede Abweichung wären etwa ${zahl(z.zufall.laeufe_ab_k, 1)} Läufe ab ${z.k} Ringen zu erwarten; gefunden sind ${bd.laeufe.filter((l) => l.ringe >= z.k).length}.` }));
}
function ergebnisOder(haupt, fn) {
  const e = zustand.ergebnis;
  const laeuft = rechnet();
  if (zustand.lauf && zustand.lauf.zustand === "fehler") haupt.append(el("p", { klasse: "hinweis fehler", text: `Lauf mit Fehler: ${zustand.lauf.fehler}` }));
  if (!e) {
    haupt.append(leer(laeuft ? "Der Workflow rechnet …" : "Noch nicht gerechnet.",
      laeuft ? el("span", { klasse: "kreisel" }) : el("button", { klasse: "knopf", type: "button", text: "▶ Ausführen", onclick: ausfuehren, disabled: !zustand.ansicht })));
    return;
  }
  if (zustand.veraltet) haupt.append(el("p", { klasse: "hinweis info", text: "Einstellungen geändert: das Ergebnis gehört zum letzten Lauf. ▶ Ausführen rechnet neu." }));
  fn(e, e.bericht);
}

const themaName = (a, id) => { const d = a.paket.dateien.find((x) => x.thema === id); return (d && d.type) || id; };
// Kopf der Datentabelle; der Name der Spalte in der CSV steht im Tooltip
const SPALTEN = { ring: "Ring", station_schneidrad: "Station [m]", vorhersage: "Vorhersage", konforme_menge: "konforme Menge", anwendbar: "anwendbar", di: "DI",
  laengsschnitt_einheit: "Längsschnitt", band_wert: "Antwort", band_flag: "außerhalb des Bands", abweichung: "Ursache", naechste_bohrung: "nächste Bohrung", abstand_bohrung: "Abstand [m]" };

const WIDGETS = {
  // ------------------------------------------------------------------ Ground-Paket
  paket(steuerung, haupt, fuss) {
    const liste = el("div", { klasse: "paket-liste" });
    for (const p of zustand.pakete) {
      liste.append(el("div", { klasse: "paket-eintrag", role: "button", tabindex: 0, "aria-current": String(p.id === zustand.paket),
        onclick: () => paketWaehlen(p.id), onkeydown: (e) => { if (e.key === "Enter") paketWaehlen(p.id); } },
        el("span", { text: p.gueltig ? "◇" : "✗" }),
        el("span", {}, el("b", { text: p.projekt || p.name }), el("span", { klasse: "leise klein", text: `${(p.kette || [p.von]).join(" ← ")} · ${p.name}` }))));
    }
    if (!zustand.pakete.length) liste.append(el("p", { klasse: "leise klein", text: "Noch kein Paket im Arbeitsordner." }));
    const datei = el("input", { type: "file", accept: ".zip", hidden: true, onchange: async (e) => {
      const d = e.target.files[0];
      if (!d) return;
      const fd = new FormData(); fd.append("datei", d, d.name);
      status("Paket wird gelesen …", true);
      try {
        const p = await api("/api/paket", { method: "POST", body: fd });
        await paketeLaden(); await paketWaehlen(p.id); status("Paket übernommen");
      } catch (err) { status(`Paket nicht gelesen: ${err.message}`); }
    } });
    steuerung.append(gruppe("Paket", liste,
      el("div", { klasse: "leiste", stil: "display:flex;gap:6px;flex-wrap:wrap" },
        el("button", { klasse: "knopf zweit klein", type: "button", text: "ZIP öffnen …", onclick: () => datei.click() }), datei,
        el("button", { klasse: "knopf klein", type: "button", text: "Beispielvortrieb laden", title: "Das Hauptbeispiel der Ground Family: derselbe Vortrieb in GroundModel und GroundTunnel (erfunden)",
          onclick: () => beispielLaden({ rechnen: false }) }),
        zustand.paket ? el("button", { klasse: "knopf zweit klein", type: "button", text: "Entfernen",
          onclick: async () => { await api(`/api/paket/${zustand.paket}`, { method: "DELETE" }); await paketeLaden(); await paketWaehlen((zustand.pakete[0] || {}).id || null); } }) : null)));
    const e = zustand.einstellungen;
    steuerung.append(gruppe("Bohrungsfenster", wahl([2, 5, 10], e.halbbreite, (v) => `±${v} m`, (v) => einstellen({ halbbreite: v })),
      el("p", { klasse: "leise klein", stil: "margin:0", text: "±5 m ist das Hauptfenster; ±2 und ±10 m prüfen, ob das Ergebnis an der Breite hängt." })));
    const cb = el("input", { type: "checkbox", onchange: (ev) => einstellen({ ohne_ungepruefte: ev.target.checked }) });
    cb.checked = e.ohne_ungepruefte;
    steuerung.append(gruppe("GroundModel", el("label", {}, cb, "Bohrungen, die GroundModel als ungeprüft führt, nicht als Referenz")));

    if (!zustand.paket) {
      haupt.append(leer("Ein Paket von GroundTunnel öffnen: als ZIP, über »Weiter in GroundML« in GroundTunnel, oder den Beispielvortrieb der Ground Family laden.",
        el("button", { klasse: "knopf", type: "button", text: "Beispielvortrieb laden", onclick: () => beispielLaden() })));
      return;
    }
    if (zustand.ansichtFehler) { haupt.append(el("p", { klasse: "hinweis fehler", text: zustand.ansichtFehler })); return; }
    const a = zustand.ansicht;
    if (!a) { haupt.append(leer("Lädt …")); return; }
    const p = a.paket;
    haupt.append(el("dl", { klasse: "eigenschaften" },
      el("dt", { text: "Projekt" }), el("dd", { text: p.projekt || "–" }),
      el("dt", { text: "Kette" }), el("dd", { text: (p.kette || []).join(" ← ") }),
      el("dt", { text: "Wörterbuch" }), el("dd", { text: p.woerterbuch || "–" }),
      el("dt", { text: "Koordinaten" }), el("dd", { text: p.crs || "ohne (Lage als Station)" }),
      el("dt", { text: "Themen" }), el("dd", { text: p.dateien.filter((d) => d.thema).map((d) => `${d.type || d.thema} (${d.rows ?? "?"} Zeilen)`).join(", ") }),
      el("dt", { text: "Ringe" }), el("dd", { text: `${a.ringe.anzahl} · Station ${zahl(a.ringe.station_von, 0)} bis ${zahl(a.ringe.station_bis, 0)}` })));
    if (!p.gueltig) haupt.append(el("p", { klasse: "hinweis fehler", text: `Paket ungültig: ${p.befunde.join("; ")}` }));
    for (const h of a.hinweise) haupt.append(el("p", { klasse: "hinweis", text: satz(h) }));
    if (!p.herkunft_bekannt) haupt.append(el("p", { klasse: "hinweis info", text: "Kein Paket aus GroundModel geerbt: ob eine Bohrung geprüft ist, bleibt unbekannt." }));
    const ref = a.fenster.filter((f) => f.referenz).length, einzeln = a.fenster.filter((f) => f.einzelfall).length;
    haupt.append(el("div", { klasse: "kacheln" }, kachel(String(ref), "Fenster als Referenz", einzeln ? `±${a.halbbreite} m, davon ${einzeln} einzeln berichtet` : `±${a.halbbreite} m`),
      kachel(String(a.fenster.length - ref), "ausgeschlossen", "mit Grund"), kachel(String(a.klassen.length), "Klassen", a.klassen.join(", ")),
      kachel(String(a.ringe.anzahl), "Ringe", "der unsichere Teil")));
    if (a.datenlage) haupt.append(el("p", { klasse: "hinweis info" }, "Was diese Daten tragen, zeigt das Widget ",
      el("a", { href: "#", text: "Datenlage", onclick: (ev) => { ev.preventDefault(); oeffnen("datenlage"); } }), "."));
    haupt.append(el("h3", { text: "Bohrungsfenster" }));
    haupt.append(tabelle(["Bohrung", "Station", "Versatz", "gültige Ringe", "beobachtet", "Längsschnitt", "GroundModel", "Stand"],
      a.fenster.map((f) => ({ klasse: f.referenz ? "" : "", zellen: [f.bohrung_id, zahl(f.station, 1), zahl(f.versatz, 1), f.ringe_gueltig,
        klasseChip(f.beobachtet, a.klassen), klasseChip(f.laengsschnitt, a.klassen),
        f.geprueft === true ? el("span", { klasse: "chip ok", text: "✓ geprüft" }) : f.geprueft === false ? el("span", { klasse: "chip warn", text: "⚑ ungeprüft" }) : el("span", { klasse: "leise", text: "unbekannt" }),
        f.einzelfall ? el("span", { klasse: "chip warn", title: "Klasse an nur einer Bohrung: im leave-one-borehole-out nicht lernbar, nicht in der Bewertung", text: "Einzelfall" })
          : f.referenz ? el("span", { klasse: "chip ok", text: "✓ Referenz" }) : el("span", { klasse: "chip aus", title: satz(f.grund), text: `✗ ${satz(f.grund)}` })] })),
      { zahlen: [1, 2, 3] }));
    fuss.append(el("span", { text: `Ausgang Referenz: ${ref} Fenster` }), el("span", { text: `Ausgang Ringe: ${a.ringe.anzahl}` }));
  },

  // ------------------------------------------------------------------ Datenlage (erster Schritt, ML23/ML25)
  datenlage(steuerung, haupt, fuss) {
    if (zustand.ansichtFehler) { haupt.append(el("p", { klasse: "hinweis fehler", text: zustand.ansichtFehler })); return; }
    const a = zustand.ansicht;
    if (!a) { haupt.append(leer("Lädt …")); return; }
    const d = a.datenlage;
    if (!d) { haupt.append(leer("Keine Datenlage für dieses Paket.")); return; }
    const e = d.empfehlung, r = d.ringe, b = d.belege, m = d.merkmale;
    const fh = d.fenster[`${a.halbbreite}`] || d.fenster[String(e.halbbreite)] || {};
    const einst = zustand.einstellungen;
    steuerung.append(gruppe("Bohrungsfenster", wahl([2, 5, 10], einst.halbbreite, (v) => `±${v} m`, (v) => einstellen({ halbbreite: v })),
      el("p", { klasse: "leise klein", stil: "margin:0", text: e.halbbreite_vorschlag && e.halbbreite_vorschlag !== e.halbbreite
        ? `Vorschlag nach der Datenlage: ±${e.halbbreite_vorschlag} m.` : "Die Empfehlung gilt für diese Breite." })));
    steuerung.append(gruppe("Was es heißt",
      el("p", { klasse: "leise klein", stil: "margin:0", text: "✓ möglich: die Daten tragen den Ablauf. ~ eingeschränkt: er läuft, mit dem genannten Vorbehalt. ✗ nicht möglich: es fehlt, was darunter steht. Gezählt wird nur, gelernt wird hier nichts." })));

    // 1. Was ankommt
    haupt.append(el("h3", { text: "1 · Was ankommt" }));
    haupt.append(el("div", { klasse: "kacheln" },
      kachel(String(r.anzahl), "Ringe", `${r.mit_maschinendaten ?? 0} mit Maschinendaten`),
      kachel(`${fh.gueltig ?? 0}/${fh.fenster ?? 0}`, "Bohrungsfenster gültig", `±${fh.halbbreite ?? a.halbbreite} m an ${fh.bohrungen ?? 0} Bohrungen`),
      kachel(String(Object.keys(fh.klassen || {}).length), "Klassen mit Fenstern", Object.keys(fh.klassen || {}).join(", ") || "–"),
      kachel(String(m.zulaessig.length), "zulässige Merkmale", `${m.standard.length} im Standard`)));
    haupt.append(tabelle(["Thema", "Zeilen"], Object.entries(d.tabellen).map(([t, n]) => [themaName(a, t), n ?? "?"]), { zahlen: [1] }));
    const ja = (x) => x ? "ja" : "nein";
    const anteil = (x) => x === null || x === undefined ? "–" : `${Math.round(x * 100)} %`;
    haupt.append(el("dl", { klasse: "eigenschaften" },
      el("dt", { text: "Projekt" }), el("dd", { text: `${d.projekt || "–"} · ${(d.kette || []).join(" ← ")} · ${d.woerterbuch || "–"}` }),
      el("dt", { text: "Boden je Ring" }), el("dd", { text: Object.entries(r.boden_je_ring || {}).map(([k, v]) => `${k} ${v}`).join(", ") || "–" }),
      el("dt", { text: "Lage" }), el("dd", { text: `Station ${ja(r.station)} · Abstand zur Bohrung ${ja(r.abstand_bohrung)} · zur Schichtgrenze ${ja(r.abstand_grenze)} · Anlaufphase ${r.anlaufphase ?? "–"} Ringe` }),
      el("dt", { text: "Ausschlüsse" }), el("dd", { text: Object.entries(fh.ausschluesse || {}).map(([k, v]) => `${k} ${v}`).join(", ") || "keine" }),
      el("dt", { text: "Sollwerte" }), el("dd", { text: m.sollwerte.map(groesseName).join(", ") || "keine" }),
      el("dt", { text: "Anteile an der Ortsbrust" }), el("dd", { text: m.ortsbrust_anteile.length ? `${m.ortsbrust_anteile.length} Spalten` : "keine" }),
      el("dt", { text: "Belege" }), el("dd", { text: `${b.schichtberichte} Schichtberichte · ${b.ereignisse} Ereignisse` + (Object.keys(b.ereignis_klassen).length ? ` (${Object.entries(b.ereignis_klassen).map(([k, v]) => `${k} ${v}`).join(", ")})` : "") }),
      el("dt", { text: "Stillstände" }), el("dd", { text: `${b.ringe_mit_stillstand} Ringe mit Stillstand · Deckung Schichtberichte ${anteil(b.schichtbericht_deckung)} · Vortriebsberichte ${anteil(b.bericht_deckung)} · Ereignisberichte ${anteil(b.ereignis_deckung)}` + (b.deckung_nahe && Object.keys(b.deckung_nahe).length ? ` · nahe Grenzen: ${Object.entries(b.deckung_nahe).map(([k, v]) => `${k === "ereignis" ? "Ereignisse" : "Berichte"} ${anteil(v)}`).join(", ")}` : "") }),
      el("dt", { text: "Stützdruckband" }), el("dd", { text: ja(b.stuetzdruck_band) })));

    // 2. Was möglich ist
    const marke = { moeglich: ["ok", "✓ möglich"], eingeschraenkt: ["warn", "~ eingeschränkt"], nicht_moeglich: ["aus", "✗ nicht möglich"] };
    haupt.append(el("h3", { text: `2 · Was möglich ist (Referenz ±${e.halbbreite} m)` }));
    for (const h of e.hinweise) haupt.append(el("p", { klasse: "hinweis", text: satz(h) }));
    haupt.append(el("ul", { klasse: "ablaeufe" }, ...e.ablaeufe.map((x) => el("li", {},
      el("div", { klasse: "ablauf-kopf" }, el("span", { klasse: `chip ${marke[x.status][0]}`, text: marke[x.status][1] }),
        el("strong", { text: x.name })),
      el("div", { klasse: "klein", text: satz(x.gruende.join("; ")) }),
      x.fehlt.length ? el("div", { klasse: "klein", text: `Fehlt: ${satz(x.fehlt.join("; "))}` }) : null))),
      el("details", { klasse: "leise klein bezug" }, el("summary", { text: "Bezug zum Vorgehensplan der Arbeit" }),
        el("ul", {}, e.ablaeufe.map((x) => el("li", { text: `${x.name}: ${x.frage} · ${x.vorgehensplan} · ${x.schritt}` })))));

    // 3. Was fuer bessere Daten fehlt
    const st = d.stufe;
    if (st) {                                              // Berichte aelterer Laeufe haben sie nicht
      const zeichen = (x) => x.erfuellt === null ? ["warn", "? offen"] : x.erfuellt ? ["ok", "✓ erfüllt"] : ["aus", "✗ fehlt"];
      const punkte = (liste) => el("ul", { klasse: "ablaeufe" }, ...liste.map((x) => el("li", {},
        el("div", { klasse: "ablauf-kopf" }, el("span", { klasse: `chip ${zeichen(x)[0]}`, text: zeichen(x)[1] }), el("strong", { text: x.was })),
        el("div", { klasse: "klein", text: `Für Stufe ${x.stufe} nötig: ${x.noetig}. Hier: ${satz(x.hier)}.` }))));
      const da = st.kriterien.filter((x) => x.erfuellt), offen = st.kriterien.filter((x) => !x.erfuellt);
      haupt.append(el("h3", { text: `3 · Was für bessere Daten fehlt (Datenstufe ${st.stufe} von 3)` }),
        el("p", { klasse: "klein", text: `Stufe ${st.stufe}: ${st.bedeutung}.` }), punkte(offen),
        el("details", { klasse: "leise klein" }, el("summary", { text: `Erfüllt: ${da.length} von ${st.kriterien.length} Angaben` }), punkte(da)),
        el("p", { klasse: "leise klein", text: "Eine Stufe gilt, wenn alles darunter und auf ihr erfüllt ist. „Offen“: das Paket sagt nichts darüber, bitte an der Lieferung prüfen. Abschnitt 2 zählt, was sich rechnen lässt; die Stufe vergleicht mit der Datenanforderung der Arbeit. Deren Schwellen sind ein Vorschlag und noch nicht bestätigt. Die Stufe ändert kein Ergebnis." }));
    }
    haupt.append(e.lernen_moeglich
      ? el("div", { klasse: "leiste", stil: "display:flex;gap:8px;flex-wrap:wrap" },
        el("button", { klasse: "knopf", type: "button", text: "Weiter: Merkmale", onclick: () => oeffnen("merkmale") }),
        el("button", { klasse: "knopf zweit", type: "button", text: "▶ Ausführen", onclick: () => { oeffnen("ueberblick"); ausfuehren(); } }),
        zustand.ergebnis && !zustand.veraltet ? el("button", { klasse: "knopf zweit", type: "button", text: "Ergebnis ansehen", onclick: () => oeffnen("ueberblick") }) : null)
      : el("p", { klasse: "hinweis fehler", text: "Mit diesen Daten lässt sich kein Boden aus der Maschine lernen; die beschreibenden Abläufe oben gehen trotzdem." }));
    const n = e.ablaeufe.filter((x) => x.status === "moeglich").length;
    fuss.append(el("span", { text: `Eingang: ${Object.keys(d.tabellen).length} Themen, ${r.anzahl} Ringe` }),
      el("span", { text: `Ausgang Referenz: ${fh.gueltig ?? 0} Fenster · ${n} von ${e.ablaeufe.length} Abläufen möglich` }));
  },

  // ------------------------------------------------------------------ Merkmale (Select Columns)
  merkmale(steuerung, haupt, fuss) {
    const a = zustand.ansicht;
    if (!a) { haupt.append(leer("Zuerst ein Paket.")); return; }
    const standard = a.spalten.filter((s) => s.standard).map((s) => s.spalte);
    const gewaehlt = new Set(zustand.einstellungen.merkmale || standard);
    steuerung.append(gruppe("Auswahl",
      el("button", { klasse: "knopf zweit klein", type: "button", text: "Standard (5 Kennzahlen)", onclick: () => einstellen({ merkmale: null }) }),
      el("button", { klasse: "knopf zweit klein", type: "button", text: "Alle zulässigen", onclick: () => einstellen({ merkmale: a.spalten.filter((s) => s.merkmal).map((s) => s.spalte) }) }),
      el("p", { klasse: "leise klein", stil: "margin:0", text: `${gewaehlt.size} gewählt. Wenige Merkmale bei wenigen Dutzend Fenstern: jedes weitere kostet Freiheitsgrade.` })));
    const zulaessig = el("div", { klasse: "spalten-liste" }, el("h4", { text: "Merkmale (Rolle antwort oder sollwert, Zahl, im Thema)" }));
    for (const s of a.spalten.filter((x) => x.merkmal)) {
      const cb = el("input", { type: "checkbox", onchange: (ev) => {
        const neu = new Set(gewaehlt);
        if (ev.target.checked) neu.add(s.spalte); else neu.delete(s.spalte);
        if (!neu.size) { ev.target.checked = true; status("Mindestens ein Merkmal"); return; }
        einstellen({ merkmale: a.spalten.filter((x) => neu.has(x.spalte)).map((x) => x.spalte) });
      } });
      cb.checked = gewaehlt.has(s.spalte);
      zulaessig.append(el("label", { klasse: "spalte" }, cb, el("code", { text: s.spalte }),
        el("span", { klasse: "leise klein beschreibung", text: `${s.name}${s.einheit ? " [" + s.einheit + "]" : ""}${s.kennzahl ? " · " + s.kennzahl : ""}` }),
        el("span", { klasse: "grund chip", text: s.rolle })));
    }
    const nicht = el("div", { klasse: "spalten-liste" }, el("h4", { text: "Nie Merkmal (Meta), mit Grund" }));
    for (const s of a.spalten.filter((x) => !x.merkmal)) {
      const art = s.grund.startsWith("Klasse") ? "ok" : s.grund.startsWith("Schlüssel") || s.grund.startsWith("nicht") || s.grund.startsWith("gehört") ? "aus" : "";
      const kurzGrund = s.grund.split(/[:(]/)[0].trim();
      nicht.append(el("div", { klasse: "spalte", title: s.grund }, el("code", { text: s.spalte }),
        el("span", { klasse: "leise klein beschreibung", text: s.name || "" }), el("span", { klasse: `grund chip ${art}`, text: kurzGrund })));
    }
    haupt.append(el("p", { klasse: "hinweis info", text: "Die Rollen kommen aus dem Data Dictionary (ground-dict). Ein Schlüssel ließe das Modell die Lage lernen statt des Bodens, ein Label aus dem Längsschnitt wäre zirkulär: beides wird abgewiesen, nicht nur abgeraten." }),
      el("div", { klasse: "spalten-listen" }, zulaessig, nicht));
    fuss.append(el("span", { text: `Eingang: ${a.spalten.length} Spalten` }), el("span", { text: `Ausgang: ${gewaehlt.size} Merkmale, Klasse ortsbrust_einheit` }));
  },

  // ------------------------------------------------------------------ Lerner
  lr(steuerung, haupt, fuss) { lernerFenster("lr", steuerung, haupt, fuss, [["Regularisierung", "L2, C = 1"], ["Klassengewichte", "ausgeglichen"],
    ["Vorverarbeitung", "Imputation und Normalisierung je Fold, nur auf den Lerndaten"], ["Iterationen", "höchstens 1000"]]); },
  lda(steuerung, haupt, fuss) { lernerFenster("lda", steuerung, haupt, fuss, [["Löser", "lsqr mit Schrumpfung der Kovarianz (Ledoit-Wolf)"],
    ["Annahme", "eine gemeinsame Kovarianz für alle Klassen: wenige Parameter, stabil bei wenigen Fenstern"],
    ["Vorverarbeitung", "Imputation je Fold, nur auf den Lerndaten"], ["Rolle", "das einfachste Modell; die Ein-Standardfehler-Regel zieht es vor"]]); },
  rf(steuerung, haupt, fuss) { lernerFenster("rf", steuerung, haupt, fuss, [["Bäume", "500"], ["Klassengewichte", "ausgeglichen"],
    ["Zufall", "Startwert 0 (wiederholbar)"], ["Übrige", "Voreinstellungen (Probst et al. 2019)"]]); },

  // ------------------------------------------------------------------ Ground-Bewertung
  bewertung(steuerung, haupt, fuss) {
    const e = zustand.einstellungen;
    steuerung.append(gruppe("Validierung", el("p", { klasse: "klein", stil: "margin:0", text: "Leave-one-borehole-out: jedes Fenster sagt ein Modell vorher, das seine Bohrung nie gesehen hat." })),
      gruppe("Bootstrap über Bohrungen", wahl([200, 500, 1000], e.bootstrap, String, (v) => einstellen({ bootstrap: v }))),
      gruppe("Hürde", el("p", { klasse: "klein", stil: "margin:0", text: "Häufigste Klasse, Längsschnitt und lineare Interpolation, beide ohne diese Bohrung. Gewählt wird das einfachste Modell innerhalb eines Standardfehlers des besten, das alle schlägt." })));
    ergebnisOder(haupt, (erg, b) => {
      const zeilen = b.bewertung;
      haupt.append(el("h3", { text: "Balanced accuracy (leave-one-borehole-out, 95 % über Bohrungen)" }));
      const box = el("div", {});
      haupt.append(box);
      box.append(waldDiagramm(haupt, zeilen));
      for (const h of b.hinweise) haupt.append(el("p", { klasse: "hinweis", text: satz(h) }));
      haupt.append(tabelle(["Modell", "balanced acc.", "95 %", "Makro-F1", "κ", "Brier", "Hürde", "gewählt"],
        zeilen.map((z) => ({ klasse: z.gewaehlt ? "gewaehlt" : "", zellen: [z.modell, zahl(z.balanced_accuracy),
          `${zahl(z.balanced_accuracy_lo)}–${zahl(z.balanced_accuracy_hi)}`, zahl(z.macro_f1), zahl(z.kappa), zahl(z.brier),
          z.huerde ? "Hürde" : z.baseline ? "nicht unabhängig" : "", z.gewaehlt ? "★" : ""] })), { zahlen: [1, 3, 4, 5] }));
      const g = b.gegen_huerde, o = b.ohne_stuetzdruck;            // Angaben neben dem Ergebnis (ML30)
      if (g) {
        haupt.append(el("h3", { text: `Unterschied zur besten Hürde (${g.huerde})` }));
        haupt.append(tabelle(["Modell", "Unterschied", "95 %"], Object.entries(g.modelle).map(([m, z]) =>
          [m, signiert(z.unterschied), `${signiert(z.lo)} … ${signiert(z.hi)}`]), { zahlen: [1] }));
        haupt.append(el("p", { klasse: "leise klein", text: `p = ${zahl(g.p, 3)} für das beste Modell, die Auswahl unter mehreren Modellen eingerechnet. Schließt der Bereich 0 ein, ist das Modell von der Hürde nicht sicher zu unterscheiden.` }));
      }
      for (const x of b.einordnung || []) haupt.append(el("p", { klasse: "hinweis info", text: satz(x) }));
      if (o) {
        haupt.append(el("h3", { text: "Dieselbe Bewertung ohne Stützdruck" }));
        haupt.append(tabelle(["Modell", "balanced acc.", "mit Stützdruck"], o.bewertung.filter((z) => !z.baseline).map((z) =>
          [z.modell, zahl(z.balanced_accuracy), zahl((zeilen.find((x) => x.modell === z.modell) || {}).balanced_accuracy)]), { zahlen: [1, 2] }));
        haupt.append(el("p", { klasse: "leise klein", text: "Der Fahrer stellt den Stützdruck nach dem Längsschnitt ein, und der ist mit allen Bohrungen gezeichnet. Bleibt das Ergebnis ohne ihn gleich, kommt es nicht aus dem Längsschnitt." }));
      }
      fuss.append(el("span", { text: `Eingang: ${b.fenster} Fenster an ${b.bohrungen} Bohrungen, ${b.merkmale.length} Merkmale` }),
        el("span", { text: `Ausgang Modell: ${b.gewaehlt || "keins"}` }));
    });
  },

  // ------------------------------------------------------------------ Konfusionsmatrix
  konfusion(steuerung, haupt, fuss) {
    ergebnisOder(haupt, (erg, b) => {
      const modelle = Object.keys(b.lobo.vorhersagen);
      zustand.konfModell = modelle.includes(zustand.konfModell) ? zustand.konfModell : (b.gewaehlt || modelle[0]);
      const sel = el("select", { onchange: (ev) => { zustand.konfModell = ev.target.value; fensterZeigen(); } },
        modelle.map((m) => el("option", { value: m, text: m, selected: m === zustand.konfModell })));
      steuerung.append(gruppe("Modell", sel),
        gruppe("Zeigen", wahl(["anzahl", "anteil"], zustand.konfArt || "anzahl", (v) => (v === "anzahl" ? "Anzahl" : "Anteil je Zeile"), (v) => { zustand.konfArt = v; fensterZeigen(); })));
      const wahr = b.lobo.fenster.map((f) => f.wahr), vorh = b.lobo.vorhersagen[zustand.konfModell];
      haupt.append(el("h3", { text: `${zustand.konfModell}: Fenster je beobachteter und vorhergesagter Klasse` }));
      haupt.append(konfusionsMatrix(haupt, b.klassen, wahr, vorh, b.lobo.fenster, zustand.konfArt === "anteil"));
      const falsch = b.lobo.fenster.map((f, i) => ({ ...f, v: vorh[i] })).filter((f) => f.v !== f.wahr);
      haupt.append(el("h3", { text: falsch.length ? `Verfehlt (${falsch.length})` : "Kein Fenster verfehlt" }));
      if (falsch.length) haupt.append(tabelle(["Bohrung", "Station", "beobachtet", "vorhergesagt"],
        falsch.map((f) => [f.bohrung_id, zahl(f.station, 1), klasseChip(f.wahr, b.klassen), b.klassen.includes(f.v) ? klasseChip(f.v, b.klassen) : `${f.v || "keine Angabe"} (keine Klasse der Referenz)`]), { zahlen: [1] }));
      const einzeln = b.einzelfaelle || [];                       // Klassen an nur einer Bohrung (ML29)
      if (einzeln.length) {
        haupt.append(el("h3", { text: `Einzelfälle (${einzeln.length})` }));
        haupt.append(el("p", { klasse: "leise klein", text: "Klassen an nur einer Bohrung kann kein Modell lernen: sie stehen nicht in der Bewertung. Gezeigt ist, was dort gesagt wird und ob das Fenster als fremd erkannt wird (außerhalb der Anwendbarkeit)." }));
        haupt.append(tabelle(["Bohrung", "Station", "beobachtet", "Interpolation", zustand.konfModell, "anwendbar"], einzeln.map((f) => {
          const m = f.modelle[zustand.konfModell];
          return [f.bohrung_id, zahl(f.station, 1), klasseChip(f.beobachtet, b.klassen), f.interpolation || "–", m && m.vorhersage ? klasseChip(m.vorhersage, b.klassen) : m && m.fehler ? el("span", { klasse: "leise", title: m.fehler, text: "lernt nicht" }) : "–", f.anwendbar ? "ja" : "nein"];
        }), { zahlen: [1] }));
      }
      fuss.append(el("span", { text: `Eingang Ergebnisse: ${modelle.length} Modelle und Baselines` }));
    });
  },

  // ------------------------------------------------------------------ Zufall gegen Bohrung (H09)
  h09(steuerung, haupt, fuss) {
    steuerung.append(gruppe("Worum es geht", el("p", { klasse: "klein", stil: "margin:0", text: "Nachbarringe ähneln sich. Teilt man Ringe zufällig, landen Nachbarn in Lernen und Test, und das Ergebnis sieht besser aus, als es an einer neuen Stelle ist." })));
    ergebnisOder(haupt, (erg, b) => {
      const h = b.zufall_gegen_bohrung;
      if (!h) { haupt.append(leer("Nicht gerechnet: zu wenige Bohrungen mit Ringen in den Fenstern (mindestens drei).")); return; }
      haupt.append(el("div", { klasse: "kacheln" }, kachel(signiert(h.schoenung.balanced_accuracy), "geschönt (balanced accuracy)", "zufällig minus Bohrung"),
        kachel(String(h.ringe), "Ringe in den Fenstern", "dieselben Ringe, zwei Arten zu teilen")));
      haupt.append(el("h3", { text: `Balanced accuracy von ${b.gewaehlt} auf den Ringen der Fenster` }));
      haupt.append(paarBalken(haupt, [["Zufällige Splits (5-fach)", h.zufaellig.balanced_accuracy], ["Leave-one-borehole-out", h.bohrung.balanced_accuracy]]));
      haupt.append(tabelle(["Kennzahl", "zufällig", "Bohrung", "geschönt um"], ["balanced_accuracy", "macro_f1", "kappa", "brier"].map((m) =>
        [m.replace("_", " "), zahl(h.zufaellig[m]), zahl(h.bohrung[m]), signiert(h.schoenung[m])]), { zahlen: [1, 2, 3] }));
      haupt.append(el("p", { klasse: "leise klein", text: "Berichtet wird immer das geblockte Ergebnis; das zufällige zeigt nur, wie viel es schönen würde (Roberts et al. 2017, Gunduz et al. 2026)." }));
    });
  },

  // ------------------------------------------------------------------ Ground-Vorhersage
  vorhersage(steuerung, haupt, fuss) {
    const e = zustand.einstellungen;
    steuerung.append(gruppe("Konforme Menge", wahl([0.1, 0.2, 0.3], e.alpha, (v) => `${Math.round(v * 100)} % Irrtum`, (v) => einstellen({ alpha: v })),
      el("p", { klasse: "leise klein", stil: "margin:0", text: "Jeder Ring bekommt die Klassen, die mit dieser Irrtumsrate nicht auszuschließen sind. Das gilt, wenn die Fenster austauschbar sind. Die Abdeckung bei Leave-one-borehole-out hängt bei einem Fenster je Bohrung fast nur von der Zahl der Fenster ab: sie prüft die Rechnung, nicht das Modell." })),
      gruppe("Bereich der Anwendbarkeit", el("p", { klasse: "leise klein", stil: "margin:0", text: "Ringe, deren Merkmale weiter von allen Fenstern entfernt sind als 95 % der Fenster voneinander, werden nicht gedeutet." })));
    ergebnisOder(haupt, (erg, b) => {
      if (!b.gewaehlt) { haupt.append(el("p", { klasse: "hinweis", text: "Kein Modell schlägt die Hürde: keine Vorhersage je Ring. Das ist ein Ergebnis, kein Fehler." })); return; }
      const k = b.konform, an = b.anwendbarkeit;
      const groessen = erg.ringe.map((r) => (r.konforme_menge ? r.konforme_menge.split(" | ").length : 0));
      const leerAnz = groessen.filter((g) => g === 0).length, eins = groessen.filter((g) => g === 1).length;
      haupt.append(el("div", { klasse: "kacheln" }, kachel(kurz(b.gewaehlt), "gewähltes Modell", `${b.gewaehlt} · Ein-Standardfehler-Regel`),
        kachel(`${an.ringe_innen} / ${an.ringe}`, "Ringe im Bereich der Anwendbarkeit", `DI ≤ ${zahl(an.schwelle_di)}`),
        kachel(prozent(k.abdeckung), "Abdeckung (leave-one-borehole-out)", `Soll ${prozent(k.soll)}${k.abdeckung_lo == null ? "" : ` · 95 % ${prozent(k.abdeckung_lo)}–${prozent(k.abdeckung_hi)} bei ${k.n} Fenstern`}`),
        kachel(zahl(k.mittlere_groesse, 1), "Klassen je Menge im Mittel", `${eins} Ringe eindeutig, ${leerAnz} leer`)));
      if (k.abdeckung < k.soll - 0.05) haupt.append(el("p", { klasse: "hinweis", text: `Die Abdeckung (${prozent(k.abdeckung)}) liegt unter dem Soll (${prozent(k.soll)}): Nachbarringe sind nicht austauschbar; die Mengen sind zu knapp.` }));
      haupt.append(el("p", { klasse: "hinweis info", text: "Eine leere Menge heißt: keine Klasse passt zu den Fenstern; der Ring sieht anders aus als alles Beobachtete. Die Vorhersage ist eine Prognose, nie eine Korrektur des Längsschnitts." }));
      haupt.append(el("h3", { text: "Ringe über Station" }));
      haupt.append(ringeDiagramm(haupt, erg.ringe, b.klassen, b.lobo.fenster));
      fuss.append(el("span", { text: `Eingang: Modell ${b.gewaehlt}, ${erg.ringe.length} Ringe` }), el("span", { text: "Ausgang: Vorhersage je Ring" }));
    });
  },

  // ------------------------------------------------------------------ Ringe über Station
  ringe(steuerung, haupt, fuss) {
    steuerung.append(gruppe("Lesen", el("p", { klasse: "klein", stil: "margin:0", text: "Eine Bahn je Klasse. Wo Strich und Fläche in derselben Bahn liegen, folgt die Vorhersage dem Längsschnitt. Fahren Sie mit der Maus über die Achse." })));
    ergebnisOder(haupt, (erg, b) => {
      if (!b.gewaehlt) { haupt.append(leer("Keine Vorhersage: kein Modell schlägt die Hürde.")); return; }
      haupt.append(ringeDiagramm(haupt, erg.ringe, b.klassen, b.lobo.fenster, { bahn: 64 }));
      const gleich = erg.ringe.filter((r) => r.vorhersage && r.vorhersage === r.laengsschnitt_einheit).length;
      haupt.append(el("p", { klasse: "leise", text: `${gleich} von ${erg.ringe.length} Ringen wie der Längsschnitt. Abweichungen sind Stellen zum Nachsehen (Schichtbericht, Ortsbrust), keine Fehler des Gutachtens.` }));
      fuss.append(el("span", { text: `Eingang: ${erg.ringe.length} Ringe mit Vorhersage` }));
    });
  },

  // ------------------------------------------------------------------ Übereinstimmung nach Abstand (H12)
  abstand(steuerung, haupt, fuss) {
    steuerung.append(gruppe("Worum es geht", el("p", { klasse: "klein", stil: "margin:0", text: "Nahe einer Bohrung ist der Längsschnitt Beobachtung, weiter weg Interpolation. Folgt die Vorhersage ihm dort seltener, zeigt sie, wo die Prognose unsicher ist." })));
    ergebnisOder(haupt, (erg, b) => {
      const baender = b.uebereinstimmung_nach_abstand || [];
      if (!baender.length) { haupt.append(leer("Keine Vorhersage: kein Modell schlägt die Hürde.")); return; }
      haupt.append(el("h3", { text: "Anteil der Ringe wie der Längsschnitt, nach Abstand zur nächsten Bohrung (im Bereich der Anwendbarkeit)" }));
      haupt.append(abstandDiagramm(haupt, baender));
      haupt.append(tabelle(["Band", "Ringe", "wie Längsschnitt", "95 % (Ringe, beschreibend)"], baender.map((z) =>
        [z.band, z.ringe, zahl(z.uebereinstimmung), z.lo === null ? "–" : `${zahl(z.lo)}–${zahl(z.hi)}`]), { zahlen: [1, 2] }));
      haupt.append(el("p", { klasse: "leise klein", text: "Das Intervall kommt aus dem Bootstrap der Ringe eines Bandes; Nachbarringe sind abhängig, es ist eher zu schmal." }));
    });
  },

  // ------------------------------------------------------------------ Datentabelle
  tabelle(steuerung, haupt, fuss) {
    ergebnisOder(haupt, (erg, b) => {
      const spalten = ["ring", "station_schneidrad", "vorhersage", "konforme_menge", "anwendbar", "di", "laengsschnitt_einheit", "band_wert", "band_flag", "abweichung", "naechste_bohrung", "abstand_bohrung"]
        .filter((s) => erg.ringe.length && s in erg.ringe[0]);
      zustand.sortierung = zustand.sortierung || { spalte: "ring", auf: true };
      const nurAbweichung = !!zustand.nurAbweichung, nurBand = !!zustand.nurBand;
      const cb = el("input", { type: "checkbox", onchange: (ev) => { zustand.nurAbweichung = ev.target.checked; zustand.seite = 0; fensterZeigen(); } });
      cb.checked = nurAbweichung;
      const cb2 = el("input", { type: "checkbox", onchange: (ev) => { zustand.nurBand = ev.target.checked; zustand.seite = 0; fensterZeigen(); } });
      cb2.checked = nurBand;
      steuerung.append(gruppe("Filter", el("label", {}, cb, "nur Ringe, die vom Längsschnitt abweichen"), el("label", {}, cb2, "nur Ringe außerhalb des Bands")),
        gruppe("Ausgabe", el("a", { klasse: "knopf zweit klein", href: `/api/lauf/${erg.zustand.id}/vorhersage.csv`, download: "", text: "Als CSV" })));
      let zeilen = erg.ringe.filter((r) => (!nurAbweichung || (r.vorhersage && r.vorhersage !== r.laengsschnitt_einheit)) && (!nurBand || r.band_flag === "ja"));
      const { spalte, auf } = zustand.sortierung;
      zeilen = [...zeilen].sort((a, c) => { const x = a[spalte], y = c[spalte]; return (x === y ? 0 : x === null ? 1 : y === null ? -1 : x < y ? -1 : 1) * (auf ? 1 : -1); });
      const proSeite = 100, seiten = Math.max(1, Math.ceil(zeilen.length / proSeite));
      zustand.seite = Math.min(zustand.seite || 0, seiten - 1);
      const teil = zeilen.slice(zustand.seite * proSeite, (zustand.seite + 1) * proSeite);
      const kopf = el("tr", {}, spalten.map((s) => el("th", {}, el("button", { type: "button", onclick: () => {
        zustand.sortierung = { spalte: s, auf: zustand.sortierung.spalte === s ? !zustand.sortierung.auf : true }; fensterZeigen(); },
        title: `Spalte ${s} der CSV`, text: (SPALTEN[s] || s) + (s === spalte ? (auf ? " ▲" : " ▼") : "") }))));
      const zahlSp = (s) => ["ring", "station_schneidrad", "di", "abstand_bohrung", "band_wert"].includes(s);
      haupt.append(el("div", { klasse: "tabelle-rahmen", stil: "max-height:calc(100vh - 250px)" }, el("table", { klasse: "tabelle" }, el("thead", {}, kopf),
        el("tbody", {}, teil.map((r) => el("tr", {}, spalten.map((s) => el("td", { klasse: zahlSp(s) ? "z" : "" },
          ["vorhersage", "laengsschnitt_einheit"].includes(s) ? klasseChip(r[s], b.klassen) : s === "abweichung" ? (URSACHEN[r[s]] ? `${URSACHEN[r[s]].zeichen} ${URSACHEN[r[s]].text}` : r[s] || "–") : typeof r[s] === "number" && !Number.isInteger(r[s]) ? zahl(r[s], s === "di" ? 2 : 1) : String(r[s] ?? "–")))))))));
      haupt.append(el("div", { stil: "display:flex;gap:8px;align-items:center" },
        el("button", { klasse: "knopf zweit klein", type: "button", text: "‹", disabled: zustand.seite === 0, onclick: () => { zustand.seite--; fensterZeigen(); } }),
        el("span", { klasse: "leise klein", text: `Seite ${zustand.seite + 1} von ${seiten} · ${zeilen.length} Ringe` }),
        el("button", { klasse: "knopf zweit klein", type: "button", text: "›", disabled: zustand.seite >= seiten - 1, onclick: () => { zustand.seite++; fensterZeigen(); } })));
    });
  },

  // ------------------------------------------------------------------ GroundTwin-Paket
  twin(steuerung, haupt, fuss) {
    ergebnisOder(haupt, (erg, b) => {
      steuerung.append(gruppe("Ausgabe", el("a", { klasse: "knopf", href: `/api/lauf/${erg.zustand.id}/paket.zip`, download: "", text: "Paket (ZIP)" }),
        el("p", { klasse: "leise klein", stil: "margin:0", text: "from ground-ml, next ground-twin; erbt das gelesene Paket mit seiner ganzen Kette." })));
      haupt.append(el("dl", { klasse: "eigenschaften" },
        el("dt", { text: "Kette" }), el("dd", { text: ["ground-ml", ...b.kette].join(" ← ") }),
        el("dt", { text: "Projekt" }), el("dd", { text: b.projekt }),
        el("dt", { text: "Lauf" }), el("dd", { text: `${erg.zustand.id} · ${erg.zustand.fertig || ""}` }),
        el("dt", { text: "Einstellungen" }), el("dd", { text: `±${erg.einstellungen.halbbreite} m · Merkmale ${b.merkmale.join(", ")} · Irrtum ${Math.round(erg.einstellungen.alpha * 100)} % · Bootstrap ${erg.einstellungen.bootstrap}` })));
      haupt.append(tabelle(["Datei", "Typ", "Inhalt"], [
        ["vorhersage.parquet", "Vorhersage", "je Ring: Klasse, Wahrscheinlichkeiten, konforme Menge, DI, anwendbar, Längsschnitt; Band, Abweichung mit Ursache und Beleg; Anteile, wenn ein Modell die Hürde schlägt"],
        ["bewertung.json", "Bewertung", "Fenster, Ausschlüsse, Modelle und Baselines mit Intervallen, Wahl, Regeln, Vorhersage je Fenster; Kennzahlen je Klasse, Robustheit, Bänder, Läufe, Zusammensetzung"],
        ["geerbt/ground-tunnel/…", "(inherits)", "das gelesene Paket mit seinen Dateien und seinem Erbe aus GroundModel"]]));
      haupt.append(el("p", { klasse: "hinweis info", text: "Die Vorhersage ist eine Prognose (Klasse prognose im Wörterbuch): sie ersetzt keine Beobachtung und korrigiert weder Gutachten noch Längsschnitt." }));
    });
  },
  // ------------------------------------------------------------------ Kennzahlen je Klasse (RQ1)
  kennwerte(steuerung, haupt, fuss) {
    steuerung.append(gruppe("Effektstärke", el("p", { klasse: "klein", stil: "margin:0", text: "Cliff's delta je Kennzahl und Klassenpaar auf den Fenstern (das Fenster ist die Einheit), mit 95-%-Bootstrap über die Fenster jeder Klasse. Keine p-Werte." })),
      gruppe("Wechselpunkte", el("p", { klasse: "klein", stil: "margin:0", text: "PELT auf der Antwort entlang der Ringe, kleinster Abschnitt 5 Ringe, Strafe f·σ²·ln n mit f = 25 (auf P00 gewählt), Empfindlichkeit 12 und 40. Ein Wechselpunkt ist ein Wechsel im Mittel, keine Ursache." })));
    ergebnisOder(haupt, (erg, b) => {
      const e = b.kennwerte && b.kennwerte.effektstaerken;
      if (!e || !e.merkmale.length) { haupt.append(leer("Keine Effektstärken: zu wenige Fenster je Klasse.")); return; }
      const merkmale = e.merkmale.map((m) => m.merkmal);
      zustand.kwMerkmal = merkmale.includes(zustand.kwMerkmal) ? zustand.kwMerkmal : merkmale[0];
      steuerung.append(gruppe("Kennzahl im Diagramm", el("select", { onchange: (ev) => { zustand.kwMerkmal = ev.target.value; fensterZeigen(); } },
        merkmale.map((m) => el("option", { value: m, text: groesseName(m), selected: m === zustand.kwMerkmal })))));
      haupt.append(el("h3", { text: "Welche Kennzahl trennt die Klassen? Mittleres |δ| über die Klassenpaare" }));
      haupt.append(balkenDiagramm(haupt, e.merkmale.map((m) => ({ name: groesseName(m.merkmal), wert: m.mittel_abs_delta })), { nachkomma: 2, titel: "mittleres |δ|" }));
      haupt.append(tabelle(["Kennzahl", "mittleres |δ|", "größtes |δ|", "getrennte Paare", "davon belastbar", "Paare"],
        e.merkmale.map((m) => [groesseZelle(m.merkmal), zahl(m.mittel_abs_delta), zahl(m.max_abs_delta), m.getrennte_paare, m.getrennt_belastbar ?? "–", m.paare_n]), { zahlen: [1, 2, 3, 4, 5] }));
      const m = e.merkmale.find((x) => x.merkmal === zustand.kwMerkmal);
      haupt.append(el("h3", { text: `${groesseName(m.merkmal)}: Cliff's delta je Klassenpaar (95 %, Bootstrap über Fenster)` }));
      haupt.append(intervallDiagramm(haupt, m.paare.map((p) => ({ name: `${p.klasse_a} – ${p.klasse_b}`, wert: p.delta, lo: p.lo, hi: p.hi,
        art: p.lo > 0 || p.hi < 0 ? "" : "baseline", titel: "Cliff's delta", notiz: `n = ${p.n_a} und ${p.n_b} Fenster` })),
        { min: -1, max: 1, referenz: 0, referenzText: "0 = keine Trennung", besser: "δ > 0: die erste Klasse hat größere Werte. Hohl: das Intervall schließt 0 ein (bei wenigen Fenstern je Klasse häufig)." }));
      stuetzkraftTeil(haupt, b.kennwerte.stuetzkraft);
      const w = b.kennwerte.wechselpunkte;
      haupt.append(el("h3", { text: "Wo ändert sich die Antwort? Wechselpunkte und die Grenzen des Längsschnitts" }));
      if (!w) { haupt.append(leer("Keine Wechselpunkte: zu wenige Ringe oder keine Einheit des Längsschnitts.")); return; }
      const std = w.laeufe[String(w.strafe_faktor)] || w.laeufe[Object.keys(w.laeufe)[1]];
      haupt.append(el("div", { klasse: "kacheln" }, kachel(String(std.wechselpunkte.length), "Wechselpunkte", `f = ${w.strafe_faktor}, ${groesseName(w.groesse)}`),
        kachel(String(w.vor_der_grenze), "vor der Grenze", "Antwort ändert sich früher (≤ 25 Ringe)"),
        kachel(String(w.nach_der_grenze), "nach der Grenze", "Antwort ändert sich später (≤ 25 Ringe)"),
        kachel(String(w.ohne_wechselpunkt_25), "ohne Wechselpunkt", "in 25 Ringen um die Grenze")));
      if (erg.ringe.some((r) => r.band_wert !== null && r.band_wert !== undefined))
        haupt.append(bandDiagramm(haupt, erg.ringe, b.klassen, { groesse: w.groesse, wechselpunkte: std.wechselpunkte, hoehe: 260 }));
      haupt.append(tabelle(["Grenze bei Ring", "nächster Wechselpunkt", "Versatz (Ringe)"],
        std.grenzen.map((g) => [g.grenze_ring, g.wechselpunkt_ring, signiertGanz(g.versatz_ringe)]), { zahlen: [0, 1, 2] }));
      haupt.append(el("h4", { text: "Empfindlichkeit der Strafe" }));
      haupt.append(tabelle(["Faktor f", "Wechselpunkte", "Versatz je Grenze"], Object.entries(w.laeufe).map(([f, l]) =>
        [f, l.wechselpunkte.length, l.grenzen.map((g) => signiertGanz(g.versatz_ringe)).join(" · ")]), { zahlen: [0, 1] }));
      fuss.append(el("span", { text: `Eingang: ${b.fenster} Fenster, ${erg.ringe.length} Ringe` }), el("span", { text: `σ = ${zahl(w.sigma, 3)} (Ring-zu-Ring, robust)` }));
    });
  },

  // ------------------------------------------------------------------ Robustheit (M4)
  robustheit(steuerung, haupt, fuss) {
    steuerung.append(gruppe("NNDM", el("p", { klasse: "klein", stil: "margin:0", text: "Nimmt aus dem Lernteil die nächsten Fenster, bis die Kreuzvalidierung über dieselben Abstände vorhersagt wie die Ringe (Milà et al. 2022)." })),
      gruppe("Verschachtelt", el("p", { klasse: "klein", stil: "margin:0", text: "LR: außen leave-one-borehole-out, innen leave-one-borehole-out zum Wählen von C aus {0,01; 0,1; 1; 10}. Gewählt wird danach nicht: es prüft, ob die feste Einstellung etwas verschenkt." })),
      gruppe("Wichtigkeit", el("p", { klasse: "klein", stil: "margin:0", text: "Verlust an balanced accuracy, wenn eine Kennzahl im zurückgehaltenen Fenster vertauscht wird (30 Wiederholungen). Dieselben Gewichte gehen in den Bereich der Anwendbarkeit." })));
    ergebnisOder(haupt, (erg, b) => {
      const r = b.robustheit || {};
      const n = r.nndm, v = r.verschachtelt, w = r.wichtigkeit, an = b.anwendbarkeit;
      const kacheln = el("div", { klasse: "kacheln" });
      if (n) kacheln.append(kachel(String(n.entfernt), "Fenster entfernt (NNDM)", `Abstand Ring → Fenster ${zahl(n.abstand_vorhersage_median, 0)} m, Fenster → Fenster ${zahl(n.abstand_cv_median, 0)} m (Median)`));
      if (n && n.bewertung) kacheln.append(kachel(signiert(n.bewertung.unterschied), "NNDM minus LOBO", `${n.bewertung.modell}: ${zahl(n.bewertung.balanced_accuracy)} gegen ${zahl(n.bewertung.balanced_accuracy_lobo)}`));
      if (v) kacheln.append(kachel(signiert(v.balanced_accuracy - v.balanced_accuracy_fest_c1), "verschachtelt minus fest", `LR: ${zahl(v.balanced_accuracy)} gegen ${zahl(v.balanced_accuracy_fest_c1)} (C = 1), Budget ${v.budget}`));
      if (an && an.gewichtet) kacheln.append(kachel(`${an.ringe_innen} / ${an.ringe}`, "anwendbar (gewichtet)", `ungewichtet ${an.ringe_innen_ungewichtet ?? "–"}`));
      haupt.append(kacheln);
      if (n && n.entfernt === 0) haupt.append(el("p", { klasse: "hinweis info", text: `NNDM ${n.ergebnis}.` }));
      else if (n && n.bewertung && Math.abs(n.bewertung.unterschied) < 0.02) haupt.append(el("p", { klasse: "hinweis info", text: "NNDM ändert die Bewertung kaum: leave-one-borehole-out ist für diese Abstände nicht zu optimistisch." }));
      else if (n && n.bewertung) haupt.append(el("p", { klasse: "hinweis", text: "NNDM weicht von leave-one-borehole-out ab: die Ringe liegen weiter von den Fenstern als die Fenster voneinander. Berichten Sie beide." }));
      if (w) {
        haupt.append(el("h3", { text: `Permutationswichtigkeit von ${w.modell} (Verlust an balanced accuracy, ± SD über Wiederholungen)` }));
        haupt.append(balkenDiagramm(haupt, w.merkmale.map((m) => ({ name: groesseName(m.merkmal), wert: m.verlust, sd: m.sd })), { titel: "Verlust" }));
        haupt.append(tabelle(["Kennzahl", "Verlust", "SD", "Gewicht (Anwendbarkeit)"], w.merkmale.map((m) =>
          [groesseZelle(m.merkmal), zahl(m.verlust, 3), zahl(m.sd, 3), zahl(w.gewichte[m.merkmal], 2)]), { zahlen: [1, 2, 3] }));
        haupt.append(el("p", { klasse: "leise klein", text: "Ein negativer Verlust heißt: Vertauschen schadet nicht, die Kennzahl trägt für dieses Modell nichts bei; ihr Gewicht ist 0." }));
      }
      if (v) {
        haupt.append(el("h3", { text: "Verschachtelte Kreuzvalidierung: gewähltes C je äußerem Fold" }));
        haupt.append(tabelle(["C", "gewählt in Folds"], Object.entries(v.c_haeufigkeit).map(([c, k]) => [komma(c), k]), { zahlen: [0, 1] }));
      }
      fuss.append(el("span", { text: `Eingang Ergebnisse: ${b.fenster} Fenster` }));
    });
  },

  // ------------------------------------------------------------------ Erwartungsband (M5)
  band(steuerung, haupt, fuss) {
    steuerung.append(gruppe("Band", el("p", { klasse: "klein", stil: "margin:0", text: "P10–P90 je Klasse aus den Ringen der gültigen Bohrungsfenster (ohne Anlaufphase). Die Abdeckung wird an jeder Bohrung mit dem Band der anderen gemessen; das konforme Quantil weitet das Band, bis 80 % gelten." })),
      gruppe("Normalisiert", el("p", { klasse: "klein", stil: "margin:0", text: "Dieselbe Antwort nach Abzug der Sollwerte. Steht neben dem rohen Band, nie statt seiner: Bediener stellen den Stützdruck nach dem Boden ein." })));
    ergebnisOder(haupt, (erg, b) => {
      const bd = b.band;
      if (!bd || !bd.groesse) { haupt.append(leer(bd && bd.hinweis ? satz(bd.hinweis) : "Kein Band.")); return; }
      const groessen = Object.keys(bd.baender);
      zustand.bandGroesse = groessen.includes(zustand.bandGroesse) ? zustand.bandGroesse : bd.groesse;
      steuerung.append(gruppe("Kennzahl der Tabelle", el("select", { onchange: (ev) => { zustand.bandGroesse = ev.target.value; fensterZeigen(); } },
        groessen.map((g) => el("option", { value: g, text: groesseName(g) + (g === bd.groesse ? " (geprüft)" : ""), selected: g === zustand.bandGroesse })))));
      haupt.append(el("h3", { text: `${groesseName(bd.groesse)} je Ring gegen das Band der Klasse, die der Längsschnitt dort vorhersagt` }));
      haupt.append(bandDiagramm(haupt, erg.ringe, b.klassen, { groesse: bd.groesse }));
      const baender = bd.baender[zustand.bandGroesse];
      haupt.append(el("h3", { text: `Bänder: ${groesseName(zustand.bandGroesse)}` }));
      haupt.append(tabelle(["Klasse", "Ringe", "Bohrungen", "P10", "Median", "P90", "konform von", "bis", "Abdeckung nominal", "konform"],
        Object.entries(baender).map(([k, v]) => v.band
          ? [klasseChip(k, b.klassen), v.ringe, v.bohrungen, zahl(v.p10), zahl(v.median), zahl(v.p90), zahl(v.lo), zahl(v.hi), prozent(v.abdeckung_nominal), prozent(v.abdeckung_konform)]
          : [klasseChip(k, b.klassen), v.ringe, v.bohrungen, satz(v.grund), "", "", "", "", "", ""]), { zahlen: [1, 2, 3, 4, 5, 6, 7, 8, 9] }));
      haupt.append(el("p", { klasse: "leise klein", text: "Abdeckung: Anteil der Ringe einer Bohrung im Band aus den anderen Bohrungen. Das nominale P10–P90 deckt an einer neuen Stelle meist weniger als 80 %; das konforme Band gleicht das aus." }));
      const nz = bd.normalisiert;
      if (nz) {
        haupt.append(el("h3", { text: "Normalisiert nach den Sollwerten" }));
        haupt.append(el("div", { klasse: "kacheln" }, kachel(prozent(bd.zusammenfassung.anteil_ausserhalb), "außerhalb (roh)", `${bd.zusammenfassung.ausserhalb} von ${bd.zusammenfassung.ringe_mit_band} Ringen`),
          kachel(prozent(nz.anteil_ausserhalb), "außerhalb (normalisiert)", `${nz.ausserhalb} von ${nz.ringe_mit_band} Ringen`),
          ...Object.entries(nz.steigung).map(([s, v]) => kachel(zahl(v, 2), `Steigung ${groesseName(s)}`, `${groesseName(bd.groesse)} je Einheit des Sollwerts`))));
        haupt.append(el("p", { klasse: "hinweis info", text: nz.vorbehalt + ". Liegen deutlich mehr Ringe außerhalb des normalisierten Bands, folgt der Sollwert dem Boden und die Normalisierung nimmt Geologie mit heraus." }));
      }
      fuss.append(el("span", { text: `Eingang: ${erg.ringe.length} Ringe, Bohrungsfenster ±${b.halbbreite_m} m` }), el("span", { text: `Ausgang Band: ${Object.keys(bd.baender[bd.groesse]).length} Klassen` }));
    });
  },

  // ------------------------------------------------------------------ Abweichungsprüfung (M5, H10)
  abweichung(steuerung, haupt, fuss) {
    steuerung.append(gruppe("Drei Fragen, in dieser Reihenfolge", el("ol", { klasse: "klein", stil: "margin:0;padding-left:1.2rem" },
      el("li", { text: "Liegt in einer Klasse mehr außerhalb, als das Band ohnehin lässt?" }), el("li", { text: "Treffen die Belege mehr Läufe als der Zufall?" }),
      el("li", { text: "Erst dann: welche Belege liegen daneben?" }))),
      gruppe("Reihenfolge der Belege (±2 Ringe)", el("ol", { klasse: "klein", stil: "margin:0;padding-left:1.2rem" },
      el("li", { text: "Maschine: Wartung, Werkzeugwechsel" }), el("li", { text: "Betrieb: Anlaufphase, Stufe im Sollwert (nur wenn ihr Beitrag die Überschreitung deckt), Stillstand" }),
      el("li", { text: "ohne Beleg: nicht prüfbar, wenn Berichte fehlen; sonst ab k Ringen in Folge vereinbar mit Geologie" }))),
      gruppe("Datenschutz", el("p", { klasse: "klein leise", stil: "margin:0", text: "Aus den Schichtberichten nur Ring, Zeit und Tätigkeit; Schicht, Namen und Freitext nie (DSGVO, § 87 BetrVG)." })));
    ergebnisOder(haupt, (erg, b) => {
      const bd = b.band;
      if (!bd || !bd.groesse) { haupt.append(leer("Keine Prüfung: kein Band.")); return; }
      const z = bd.zusammenfassung, j = z.je_klasse;
      if (z.urteil) {
        haupt.append(el("h3", { text: "1. Liegt mehr außerhalb, als das Band ohnehin lässt?" }));
        gegenSoll(haupt, bd, b.klassen);
        haupt.append(el("h3", { text: "2. Treffen die Belege mehr Läufe als der Zufall?" }));
        gegenZufall(haupt, bd);
      } else haupt.append(el("p", { klasse: "hinweis", text: "Dieser Lauf kommt aus einer älteren Version: neu ausführen, dann stehen hier der Anteil je Klasse und der Vergleich mit dem Zufall." }));
      haupt.append(el("h3", { text: "3. Welche Belege liegen daneben? (geplante Regel)" }));
      if (z.urteil) haupt.append(el("p", { klasse: z.urteil.gestuetzt ? "hinweis info" : "hinweis", text: `${z.urteil.text[0].toUpperCase()}${satz(z.urteil.text.slice(1))}.${z.urteil.gestuetzt ? "" : " „Erklärt“ heißt hier nur: Ein Beleg liegt daneben. Dass es keine Ursache gibt, ist damit nicht gesagt: Einzelne echte gehen unter vielen zufälligen Läufen unter."}` }));
      haupt.append(el("div", { klasse: "kacheln" },
        kachel(prozent(z.h10_anteil_erklaert), "mit Beleg", `Maschine ${j.maschine}, Betrieb ${j.betrieb} von ${z.ausserhalb} Ringen, mit Anlaufphase`),
        kachel(`⚑ ${j.geologie_moeglich}`, "vereinbar mit Geologie", `${bd.laeufe.filter((l) => l.klasse === "geologie_moeglich").length} Läufe ≥ ${z.k} Ringe`),
        kachel(`${j.nicht_pruefbar}`, "nicht prüfbar", z.berichte ? `Berichte decken ${prozent(z.abdeckung_berichte)} der Ringe` : "keine Schichtberichte im Paket")));
      if (!z.berichte) haupt.append(el("p", { klasse: "hinweis", text: "Das Paket hat keine Schichtberichte: Maschine und Betrieb sind nicht prüfbar, nichts wird geologisch gedeutet." }));
      haupt.append(el("h4", { text: "Ringe außerhalb des Bands nach Beleg" }));
      haupt.append(bandDiagramm(haupt, erg.ringe, b.klassen, { groesse: bd.groesse }));
      haupt.append(tabelle(["Beleg", "Ringe", "Läufe"], Object.entries(URSACHEN).map(([k, u]) =>
        [el("span", {}, el("b", { stil: `color:${farbe(u.farbe)}`, text: u.zeichen }), ` ${u.text}`), j[k], bd.laeufe.filter((l) => l.klasse === k).length]), { zahlen: [1, 2] }));
      haupt.append(el("p", { klasse: "hinweis info", text: "Eine unerklärte Abweichung beweist keine geologische Ursache: sie sagt nur, dass Maschine und Betrieb sie nicht erklären. Nachsehen (Ortsbrust, Ausbruch, Bericht), nie den Längsschnitt korrigieren." }));
      const filter = zustand.abwFilter || "gedeutet";
      steuerung.append(gruppe("Läufe zeigen", wahl(["gedeutet", "alle"], filter, (v) => (v === "gedeutet" ? "ohne kurze" : "alle"), (v) => { zustand.abwFilter = v; fensterZeigen(); })));
      const laeufe = bd.laeufe.filter((l) => filter === "alle" || l.klasse !== "unerklaert_kurz");
      haupt.append(el("h4", { text: `Läufe (${laeufe.length} von ${bd.laeufe.length})` }));
      haupt.append(tabelle(["Ringe", "Anzahl", "Richtung", "Zuordnung", "Beleg"], laeufe.map((l) => {
        const u = URSACHEN[l.klasse];
        return [l.von === l.bis ? String(l.von) : `${l.von}–${l.bis}`, l.ringe, l.richtung,
          el("span", {}, el("b", { stil: `color:${farbe(u.farbe)}`, text: u.zeichen }), ` ${u.text}`), satz(l.grund)];
      }), { zahlen: [1] }));
      haupt.append(el("h4", { text: "Empfindlichkeit von k (Ringe vereinbar mit Geologie)" }));
      haupt.append(tabelle(["k", "Ringe"], Object.entries(z.geologie_moeglich_je_k).map(([k, n]) => [k + (Number(k) === z.k ? " (gewählt)" : ""), n]), { zahlen: [1] }));
      const m = z.markov;
      if (m && m.p_ausserhalb_bleibt !== null) haupt.append(el("p", { klasse: "leise klein", text: `Beharrung: ein Ring außerhalb folgt mit P = ${zahl(m.p_ausserhalb_bleibt)} auf einen außerhalb; mittlere Lauflänge ${zahl(m.mittlere_lauflaenge, 1)} Ringe.` }));
      if (z.stufen.length) haupt.append(el("p", { klasse: "leise klein", text: "Stufen in den Sollwerten: " + z.stufen.map((s) => `Ring ${s.ring} ${groesseName(s.sollwert)} ${zahl(s.vorher)} → ${zahl(s.nachher)}`).join("; ") }));
      fuss.append(el("span", { text: `Eingang Band: ${groesseName(bd.groesse)}` }), el("span", { text: `Ausgang Prüfung: ${bd.laeufe.length} Läufe` }));
    });
  },

  // ------------------------------------------------------------------ Zusammensetzung (M6)
  zusammensetzung(steuerung, haupt, fuss) {
    steuerung.append(gruppe("Ziel", el("p", { klasse: "klein", stil: "margin:0", text: "Je Fenster der Anteil jeder Einheit an der Ortsbrust (flächengewichtet an der Bohrung). Ein Modell für alle Anteile, auf [0, 1] begrenzt, Summe 1." })),
      gruppe("Hürde", el("p", { klasse: "klein", stil: "margin:0", text: "Mittlerer Anteil der Lernfenster und Längsschnitt ohne diese Bohrung; Fehler = mittlerer absoluter Fehler (MAE) der Anteile, 95 % über Bohrungen." })));
    ergebnisOder(haupt, (erg, b) => {
      const z = b.zusammensetzung;
      if (!z) { haupt.append(leer("Keine Anteile der Ortsbrust in den Bohrungsfenstern des Pakets.")); return; }
      haupt.append(el("h3", { text: "Mittlerer absoluter Fehler der Anteile (leave-one-borehole-out, kleiner ist besser)" }));
      const max = Math.max(...z.bewertung.map((r) => r.mae_hi)) * 1.05;
      haupt.append(intervallDiagramm(haupt, z.bewertung.map((r) => ({ name: r.modell, wert: r.mae, lo: r.mae_lo, hi: r.mae_hi,
        art: r.modell === z.gewaehlt ? "gewaehlt" : r.baseline ? "baseline" : "", titel: "MAE" })),
        { min: 0, max, referenz: z.huerde_mae, referenzText: `Hürde ${zahl(z.huerde_mae)}` }));
      if (!z.gewaehlt) haupt.append(el("p", { klasse: "hinweis", text: "Kein Modell liegt unter der Hürde: keine Anteile je Ring. Das ist ein Ergebnis, kein Fehler." }));
      haupt.append(tabelle(["Modell", "MAE", "95 %", ...z.einheiten.map((e) => `MAE ${e}`), "Klasse aus Anteilen (bal. acc.)"],
        z.bewertung.map((r) => ({ klasse: r.modell === z.gewaehlt ? "gewaehlt" : "", zellen: [r.modell, zahl(r.mae, 3), `${zahl(r.mae_lo, 3)}–${zahl(r.mae_hi, 3)}`,
          ...z.einheiten.map((e) => zahl(r.mae_je_einheit[e], 3)), zahl(r.balanced_accuracy_klasse)] })), { zahlen: [1, ...z.einheiten.map((_, i) => 3 + i), 3 + z.einheiten.length] }));
      if (z.gewaehlt && erg.ringe.length && `anteil[${z.einheiten[0]}]` in erg.ringe[0]) {
        haupt.append(el("h3", { text: `Vorhergesagte Anteile je Ring (${z.gewaehlt})` }));
        haupt.append(anteileDiagramm(haupt, erg.ringe, z.einheiten, b.klassen));
        if (z.nach_abstand && z.nach_abstand.length) haupt.append(tabelle(["Abstand zur Bohrung", "Ringe", "Unterschied zum Längsschnitt (MAE)"],
          z.nach_abstand.map((a) => [a.band, a.ringe, zahl(a.unterschied, 3)]), { zahlen: [1, 2] }));
      }
      fuss.append(el("span", { text: `Eingang: ${z.fenster} Fenster, ${z.merkmale.length} Merkmale` }), el("span", { text: `Ausgang Anteile: ${z.gewaehlt || "keine"}` }));
    });
  },

};

function lernerFenster(id, steuerung, haupt, fuss, eigenschaften) {
  const an = zustand.einstellungen.lerner.includes(id);
  const cb = el("input", { type: "checkbox", onchange: (ev) => {
    const neu = ev.target.checked ? [...new Set([...zustand.einstellungen.lerner, id])] : zustand.einstellungen.lerner.filter((x) => x !== id);
    if (!neu.length) { ev.target.checked = true; status("Mindestens ein Lerner"); return; }
    einstellen({ lerner: neu });
  } });
  cb.checked = an;
  steuerung.append(gruppe("Workflow", el("label", {}, cb, "im Workflow (geht an Ground-Bewertung)")));
  haupt.append(el("dl", { klasse: "eigenschaften" }, eigenschaften.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })])));
  haupt.append(el("p", { klasse: "hinweis info", text: "Die Einstellungen stehen fest, bevor ein Projekt gerechnet wird (docs/02 §5). Ob ein anderes C der LR mehr brächte, zeigt die verschachtelte Kreuzvalidierung im Widget Robustheit; gewählt wird danach nicht. Gradient Boosting und Deep Learning nicht bei wenigen Dutzend Fenstern." }));
  fuss.append(el("span", { text: `Ausgang Lerner: ${an ? "an Ground-Bewertung" : "nicht verbunden"}` }));
}

let breiteZuletzt = innerWidth;                                     // nur die Breite ändert die Diagramme; am Telefon wechselt die Höhe beim Rollen
window.addEventListener("resize", () => {
  if (innerWidth === breiteZuletzt) return;
  breiteZuletzt = innerWidth;
  clearTimeout(window.__groesse); window.__groesse = setTimeout(fensterZeigen, 150);
});
