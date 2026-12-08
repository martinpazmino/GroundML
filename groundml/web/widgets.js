"use strict";
/* Fenster der Widgets: Steuerung links (was man wählt), Hauptbereich rechts (was herauskommt), unten der Ein- und
   Ausgang wie in der Statuszeile eines Orange-Widgets. Jede Zahl eines Diagramms steht auch in einer Tabelle. */

function fensterZeigen() {
  const f = $("fenster");
  f.textContent = "";
  const k = KNOTEN.find((x) => x.id === zustand.offen) || KNOTEN[0];
  f.style.setProperty("--k", `var(--k-${k.kat})`);
  const steuerung = el("div", { klasse: "steuerung" });
  const haupt = el("div", { klasse: "hauptbereich" });
  const fuss = el("div", { klasse: "fenster-fuss" });
  f.append(el("div", { klasse: "fenster-kopf" }, el("span", { klasse: "rund" }, symbol(k.icon)),
    el("h2", { text: k.name }), el("span", { klasse: "zweck", text: k.zweck })),
    el("div", { klasse: "fenster-rumpf" }, steuerung, haupt), fuss);
  if (!zustand.paket && k.id !== "paket") {
    haupt.append(leer("Noch kein Paket. Im Widget Ground-Paket ein Paket von GroundTunnel öffnen oder P00 laden.",
      el("button", { klasse: "knopf", type: "button", text: "Ground-Paket öffnen", onclick: () => oeffnen("paket") })));
    return;
  }
  const w = WIDGETS[k.id];
  w(steuerung, haupt, fuss);
  if (!steuerung.childElementCount) steuerung.append(el("p", { klasse: "leise klein", text: "Keine Einstellungen." }));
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
  return el("div", { klasse: "tabelle-rahmen" }, el("table", { klasse: "tabelle" },
    el("thead", {}, el("tr", {}, kopf.map((h, i) => el("th", { klasse: zahlen.includes(i) ? "z" : "", text: h })))),
    el("tbody", {}, zeilen.map((z) => el("tr", { klasse: z.klasse || "" }, (z.zellen || z).map((c, i) =>
      el("td", { klasse: zahlen.includes(i) ? "z" : "" }, c instanceof Node ? c : String(c ?? "–"))))))));
}
function kachel(wert, titel, unter) {
  return el("div", { klasse: "kachel" }, el("div", { klasse: "wert", text: wert }), el("div", { klasse: "titel", text: titel }),
    unter ? el("div", { klasse: "unter", text: unter }) : null);
}
function ergebnisOder(haupt, fn) {
  const e = zustand.ergebnis;
  const laeuft = zustand.lauf && ["laeuft", "wartet"].includes(zustand.lauf.zustand);
  if (zustand.lauf && zustand.lauf.zustand === "fehler") haupt.append(el("p", { klasse: "hinweis fehler", text: `Lauf mit Fehler: ${zustand.lauf.fehler}` }));
  if (!e) {
    haupt.append(leer(laeuft ? "Der Workflow rechnet …" : "Noch nicht gerechnet.",
      laeuft ? el("span", { klasse: "kreisel" }) : el("button", { klasse: "knopf", type: "button", text: "▶ Ausführen", onclick: ausfuehren, disabled: !zustand.ansicht })));
    return;
  }
  if (zustand.veraltet) haupt.append(el("p", { klasse: "hinweis info", text: "Einstellungen geändert: das Ergebnis gehört zum letzten Lauf. ▶ Ausführen rechnet neu." }));
  fn(e, e.bericht);
}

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
        el("button", { klasse: "knopf zweit klein", type: "button", text: "P00 laden", title: "Synthetischer Vortrieb, keine Projektdaten",
          onclick: async () => { status("P00 wird erzeugt …", true); const p = await api("/api/paket/demo", { method: "POST" }); await paketeLaden(); await paketWaehlen(p.id); status("P00 geladen"); } }),
        zustand.paket ? el("button", { klasse: "knopf zweit klein", type: "button", text: "Entfernen",
          onclick: async () => { await api(`/api/paket/${zustand.paket}`, { method: "DELETE" }); await paketeLaden(); await paketWaehlen((zustand.pakete[0] || {}).id || null); } }) : null)));
    const e = zustand.einstellungen;
    steuerung.append(gruppe("Bohrungsfenster", wahl([2, 5, 10], e.halbbreite, (v) => `±${v} m`, (v) => einstellen({ halbbreite: v })),
      el("p", { klasse: "leise klein", stil: "margin:0", text: "±5 m ist das Hauptfenster; ±2 und ±10 m prüfen, ob das Ergebnis an der Breite hängt." })));
    const cb = el("input", { type: "checkbox", onchange: (ev) => einstellen({ ohne_ungepruefte: ev.target.checked }) });
    cb.checked = e.ohne_ungepruefte;
    steuerung.append(gruppe("GroundModel", el("label", {}, cb, "Bohrungen, die GroundModel als ungeprüft führt, nicht als Referenz")));

    if (!zustand.paket) {
      haupt.append(leer("Ein Paket von GroundTunnel öffnen: als ZIP, über »Weiter in GroundML« in GroundTunnel, oder P00 (synthetisch) laden.",
        el("button", { klasse: "knopf", type: "button", text: "P00 laden", onclick: async () => { const p = await api("/api/paket/demo", { method: "POST" }); await paketeLaden(); await paketWaehlen(p.id); } })));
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
      el("dt", { text: "Themen" }), el("dd", { text: p.dateien.filter((d) => d.thema).map((d) => `${d.thema} (${d.rows ?? "?"} Zeilen)`).join(", ") }),
      el("dt", { text: "Ringe" }), el("dd", { text: `${a.ringe.anzahl} · Station ${zahl(a.ringe.station_von, 0)} bis ${zahl(a.ringe.station_bis, 0)}` })));
    if (!p.gueltig) haupt.append(el("p", { klasse: "hinweis fehler", text: `Paket ungültig: ${p.befunde.join("; ")}` }));
    for (const h of a.hinweise) haupt.append(el("p", { klasse: "hinweis", text: h }));
    if (!p.herkunft_bekannt) haupt.append(el("p", { klasse: "hinweis info", text: "Kein Paket aus GroundModel geerbt: ob eine Bohrung geprüft ist, bleibt unbekannt." }));
    const ref = a.fenster.filter((f) => f.referenz).length;
    haupt.append(el("div", { klasse: "kacheln" }, kachel(String(ref), "Fenster als Referenz", `±${a.halbbreite} m`),
      kachel(String(a.fenster.length - ref), "ausgeschlossen", "mit Grund"), kachel(String(a.klassen.length), "Klassen", a.klassen.join(", ")),
      kachel(String(a.ringe.anzahl), "Ringe", "der unsichere Teil")));
    haupt.append(el("h3", { text: "Bohrungsfenster" }));
    haupt.append(tabelle(["Bohrung", "Station", "Versatz", "gültige Ringe", "beobachtet", "Längsschnitt", "GroundModel", "Stand"],
      a.fenster.map((f) => ({ klasse: f.referenz ? "" : "", zellen: [f.bohrung_id, zahl(f.station, 1), zahl(f.versatz, 1), f.ringe_gueltig,
        klasseChip(f.beobachtet, a.klassen), klasseChip(f.laengsschnitt, a.klassen),
        f.geprueft === true ? el("span", { klasse: "chip ok", text: "✓ geprüft" }) : f.geprueft === false ? el("span", { klasse: "chip warn", text: "⚑ ungeprüft" }) : el("span", { klasse: "leise", text: "unbekannt" }),
        f.referenz ? el("span", { klasse: "chip ok", text: "✓ Referenz" }) : el("span", { klasse: "chip aus", title: f.grund, text: `✗ ${f.grund}` })] })),
      { zahlen: [1, 2, 3] }));
    fuss.append(el("span", { text: `Ausgang Referenz: ${ref} Fenster` }), el("span", { text: `Ausgang Ringe: ${a.ringe.anzahl}` }));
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
  rf(steuerung, haupt, fuss) { lernerFenster("rf", steuerung, haupt, fuss, [["Bäume", "500"], ["Klassengewichte", "ausgeglichen"],
    ["Zufall", "Startwert 0 (wiederholbar)"], ["Übrige", "Voreinstellungen (Probst et al. 2019)"]]); },

  // ------------------------------------------------------------------ Ground-Bewertung
  bewertung(steuerung, haupt, fuss) {
    const e = zustand.einstellungen;
    steuerung.append(gruppe("Validierung", el("p", { klasse: "klein", stil: "margin:0", text: "Leave-one-borehole-out: jedes Fenster sagt ein Modell vorher, das seine Bohrung nie gesehen hat." })),
      gruppe("Bootstrap über Bohrungen", wahl([200, 500, 1000], e.bootstrap, String, (v) => einstellen({ bootstrap: v }))),
      gruppe("Hürde", el("p", { klasse: "klein", stil: "margin:0", text: "Häufigste Klasse und Längsschnitt ohne diese Bohrung. Gewählt wird das einfachste Modell innerhalb eines Standardfehlers des besten, das beide schlägt." })));
    ergebnisOder(haupt, (erg, b) => {
      const zeilen = b.bewertung;
      haupt.append(el("h3", { text: "Balanced accuracy (leave-one-borehole-out, 95 % über Bohrungen)" }));
      const box = el("div", {});
      haupt.append(box);
      box.append(waldDiagramm(haupt, zeilen));
      for (const h of b.hinweise) haupt.append(el("p", { klasse: "hinweis", text: h }));
      haupt.append(tabelle(["Modell", "balanced acc.", "95 %", "Makro-F1", "κ", "Brier", "Hürde", "gewählt"],
        zeilen.map((z) => ({ klasse: z.gewaehlt ? "gewaehlt" : "", zellen: [z.modell, zahl(z.balanced_accuracy),
          `${zahl(z.balanced_accuracy_lo)}–${zahl(z.balanced_accuracy_hi)}`, zahl(z.macro_f1), zahl(z.kappa), zahl(z.brier),
          z.huerde ? "Hürde" : z.baseline ? "nicht unabhängig" : "", z.gewaehlt ? "★" : ""] })), { zahlen: [1, 3, 4, 5] }));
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
        falsch.map((f) => [f.bohrung_id, zahl(f.station, 1), klasseChip(f.wahr, b.klassen), klasseChip(f.v, b.klassen)]), { zahlen: [1] }));
      fuss.append(el("span", { text: `Eingang Ergebnisse: ${modelle.length} Modelle und Baselines` }));
    });
  },

  // ------------------------------------------------------------------ Zufall gegen Bohrung (H09)
  h09(steuerung, haupt, fuss) {
    steuerung.append(gruppe("Hypothese H09", el("p", { klasse: "klein", stil: "margin:0", text: "Nachbarringe ähneln sich. Teilt man Ringe zufällig, landen Nachbarn in Lernen und Test, und das Ergebnis sieht besser aus, als es an einer neuen Stelle ist." })));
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
      el("p", { klasse: "leise klein", stil: "margin:0", text: "Jeder Ring bekommt die Klassen, die mit dieser Irrtumsrate nicht auszuschließen sind. Die Abdeckung wird je Bohrung gemessen, nicht angenommen." })),
      gruppe("Bereich der Anwendbarkeit", el("p", { klasse: "leise klein", stil: "margin:0", text: "Ringe, deren Merkmale weiter von allen Fenstern entfernt sind als 95 % der Fenster voneinander, werden nicht gedeutet." })));
    ergebnisOder(haupt, (erg, b) => {
      if (!b.gewaehlt) { haupt.append(el("p", { klasse: "hinweis", text: "Kein Modell schlägt die Hürde: keine Vorhersage je Ring. Das ist ein Ergebnis, kein Fehler." })); return; }
      const k = b.konform, an = b.anwendbarkeit;
      const groessen = erg.ringe.map((r) => (r.konforme_menge ? r.konforme_menge.split(" | ").length : 0));
      const leerAnz = groessen.filter((g) => g === 0).length, eins = groessen.filter((g) => g === 1).length;
      haupt.append(el("div", { klasse: "kacheln" }, kachel(kurz(b.gewaehlt), "gewähltes Modell", `${b.gewaehlt} · Ein-Standardfehler-Regel`),
        kachel(`${an.ringe_innen} / ${an.ringe}`, "Ringe im Bereich der Anwendbarkeit", `DI ≤ ${zahl(an.schwelle_di)}`),
        kachel(prozent(k.abdeckung), "Abdeckung (leave-one-borehole-out)", `Soll ${prozent(k.soll)}`),
        kachel(zahl(k.mittlere_groesse, 1), "Klassen je Menge im Mittel", `${eins} Ringe eindeutig, ${leerAnz} leer`)));
      if (k.abdeckung < k.soll - 0.05) haupt.append(el("p", { klasse: "hinweis", text: `Die gemessene Abdeckung (${prozent(k.abdeckung)}) liegt unter dem Soll (${prozent(k.soll)}): Nachbarringe sind nicht austauschbar; die Mengen sind zu knapp.` }));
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
      haupt.append(ringeDiagramm(haupt, erg.ringe, b.klassen, b.lobo.fenster));
      const gleich = erg.ringe.filter((r) => r.vorhersage && r.vorhersage === r.laengsschnitt_einheit).length;
      haupt.append(el("p", { klasse: "leise", text: `${gleich} von ${erg.ringe.length} Ringen wie der Längsschnitt. Abweichungen sind Stellen zum Nachsehen (Schichtbericht, Ortsbrust), keine Fehler des Gutachtens.` }));
      fuss.append(el("span", { text: `Eingang: ${erg.ringe.length} Ringe mit Vorhersage` }));
    });
  },

  // ------------------------------------------------------------------ Übereinstimmung nach Abstand (H12)
  abstand(steuerung, haupt, fuss) {
    steuerung.append(gruppe("Hypothese H12", el("p", { klasse: "klein", stil: "margin:0", text: "Nahe einer Bohrung ist der Längsschnitt Beobachtung, weiter weg Interpolation. Folgt die Vorhersage ihm dort seltener, zeigt sie, wo die Prognose unsicher ist." })));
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
      const spalten = ["ring", "station_schneidrad", "vorhersage", "konforme_menge", "anwendbar", "di", "laengsschnitt_einheit", "naechste_bohrung", "abstand_bohrung"]
        .filter((s) => erg.ringe.length && s in erg.ringe[0]);
      zustand.sortierung = zustand.sortierung || { spalte: "ring", auf: true };
      const nurAbweichung = !!zustand.nurAbweichung;
      const cb = el("input", { type: "checkbox", onchange: (ev) => { zustand.nurAbweichung = ev.target.checked; zustand.seite = 0; fensterZeigen(); } });
      cb.checked = nurAbweichung;
      steuerung.append(gruppe("Filter", el("label", {}, cb, "nur Ringe, die vom Längsschnitt abweichen")),
        gruppe("Ausgabe", el("a", { klasse: "knopf zweit klein", href: `/api/lauf/${erg.zustand.id}/vorhersage.csv`, download: "", text: "Als CSV" })));
      let zeilen = erg.ringe.filter((r) => !nurAbweichung || (r.vorhersage && r.vorhersage !== r.laengsschnitt_einheit));
      const { spalte, auf } = zustand.sortierung;
      zeilen = [...zeilen].sort((a, c) => { const x = a[spalte], y = c[spalte]; return (x === y ? 0 : x === null ? 1 : y === null ? -1 : x < y ? -1 : 1) * (auf ? 1 : -1); });
      const proSeite = 100, seiten = Math.max(1, Math.ceil(zeilen.length / proSeite));
      zustand.seite = Math.min(zustand.seite || 0, seiten - 1);
      const teil = zeilen.slice(zustand.seite * proSeite, (zustand.seite + 1) * proSeite);
      const kopf = el("tr", {}, spalten.map((s) => el("th", {}, el("button", { type: "button", onclick: () => {
        zustand.sortierung = { spalte: s, auf: zustand.sortierung.spalte === s ? !zustand.sortierung.auf : true }; fensterZeigen(); },
        text: s + (s === spalte ? (auf ? " ▲" : " ▼") : "") }))));
      const zahlSp = (s) => ["ring", "station_schneidrad", "di", "abstand_bohrung"].includes(s);
      haupt.append(el("div", { klasse: "tabelle-rahmen", stil: "max-height:520px" }, el("table", { klasse: "tabelle" }, el("thead", {}, kopf),
        el("tbody", {}, teil.map((r) => el("tr", {}, spalten.map((s) => el("td", { klasse: zahlSp(s) ? "z" : "" },
          ["vorhersage", "laengsschnitt_einheit"].includes(s) ? klasseChip(r[s], b.klassen) : typeof r[s] === "number" && !Number.isInteger(r[s]) ? zahl(r[s], s === "di" ? 2 : 1) : String(r[s] ?? "–")))))))));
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
        ["vorhersage.parquet", "Vorhersage", "je Ring: Klasse, Wahrscheinlichkeiten, konforme Menge, DI, anwendbar, Längsschnitt"],
        ["bewertung.json", "Bewertung", "Fenster, Ausschlüsse, Modelle und Baselines mit Intervallen, Wahl, Regeln, Vorhersage je Fenster"],
        ["geerbt/ground-tunnel/…", "(inherits)", "das gelesene Paket mit seinen Dateien und seinem Erbe aus GroundModel"]]));
      haupt.append(el("p", { klasse: "hinweis info", text: "Die Vorhersage ist eine Prognose (Klasse prognose im Wörterbuch): sie ersetzt keine Beobachtung und korrigiert weder Gutachten noch Längsschnitt." }));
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
  haupt.append(el("p", { klasse: "hinweis info", text: "Die Einstellungen stehen fest, bevor ein Projekt gerechnet wird (docs/02 §5): mit festen Voreinstellungen gibt es nichts zu tunen und keine verschachtelte Kreuzvalidierung zu brauchen. Gradient Boosting und Deep Learning nicht bei wenigen Dutzend Fenstern." }));
  fuss.append(el("span", { text: `Ausgang Lerner: ${an ? "an Ground-Bewertung" : "nicht verbunden"}` }));
}

window.addEventListener("resize", () => { clearTimeout(window.__groesse); window.__groesse = setTimeout(fensterZeigen, 150); });
