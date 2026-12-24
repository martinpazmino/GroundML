"use strict";
/* GroundML: Seite im Stil von Orange Data Mining (docs/06). Werkzeugkasten links, Canvas aus Knoten (Widgets) und
   Verbindungen (Kanäle), ein Fenster je Widget. Rechts steht immer eine Ansicht in ganzer Größe (ML31): der Überblick,
   der Workflow (Canvas) oder ein Widget. Gerechnet wird im Server mit dem Kern; die Seite
   wählt nur aus, was der Kern anbietet. Daten aus Paketen werden nur als Text eingesetzt (textContent), nie als HTML. */

const zustand = {
  info: null, pakete: [], paket: null, ansicht: null, ansichtFehler: null,
  einstellungen: { halbbreite: 5, ohne_ungepruefte: false, merkmale: null, lerner: ["lda", "lr", "rf"], alpha: 0.2, bootstrap: 500 },
  lauf: null, ergebnis: null, veraltet: true, auto: false, offen: "ueberblick", zuletzt: "paket", positionen: {},
};

// ---- Widgets und Kanäle (wie der Beispiel-Workflow für Orange, groundml/workflows) --------------------------------
const KATEGORIEN = [
  { id: "daten", name: "Daten" }, { id: "auswahl", name: "Auswahl" }, { id: "modell", name: "Modell" },
  { id: "bewertung", name: "Bewertung" }, { id: "vorhersage", name: "Vorhersage" }, { id: "pruefung", name: "Prüfung" },
  { id: "ausgabe", name: "Ausgabe" },
];
const ANSICHTEN = [
  { id: "ueberblick", name: "Überblick", icon: "ueberblick", zweck: "Das Ergebnis des letzten Laufs in vier Fragen" },
  { id: "workflow", name: "Workflow", icon: "workflow", zweck: "Alle Widgets und was zwischen ihnen fließt; Knoten anklicken öffnet das Widget" },
];
const KNOTEN = [
  { id: "paket", name: "Ground-Paket", kat: "daten", icon: "paket", x: 40, y: 340,
    zweck: "Paket von GroundTunnel lesen: Bohrungsfenster als Referenz, Ringe als unsicherer Teil, Schichtberichte" },
  { id: "datenlage", name: "Datenlage", kat: "daten", icon: "datenlage", x: 180, y: 340,
    zweck: "Der erste Schritt: welche Daten ankommen und welche Abläufe sie tragen, bevor etwas gelernt wird (ML23)" },
  { id: "tabelle", name: "Datentabelle", kat: "daten", icon: "tabelle", x: 1070, y: 360,
    zweck: "Vorhersage und Prüfung je Ring als Tabelle, sortierbar, als CSV" },
  { id: "merkmale", name: "Merkmale", kat: "auswahl", icon: "merkmale", x: 320, y: 200,
    zweck: "Welche Spalten Merkmal sein dürfen: Rollen aus dem Data Dictionary, Schlüssel und Labels nie" },
  { id: "kennwerte", name: "Kennzahlen je Klasse", kat: "auswahl", icon: "kennwerte", x: 580, y: 320,
    zweck: "Welche Kennzahl die Klassen trennt (Cliff's delta) und wo sich die Antwort ändert (PELT, H04)" },
  { id: "lda", name: "LDA", kat: "modell", icon: "lda", x: 170, y: 70, lerner: true,
    zweck: "Lineare Diskriminanzanalyse mit Schrumpfung, das einfachste Modell (D7.2)" },
  { id: "lr", name: "Logistische Regression", kat: "modell", icon: "lr", x: 320, y: 70, lerner: true,
    zweck: "L2, ausgeglichene Klassengewichte, Normalisierung je Fold" },
  { id: "rf", name: "Random Forest", kat: "modell", icon: "rf", x: 470, y: 70, lerner: true,
    zweck: "500 Bäume, ausgeglichene Klassengewichte" },
  { id: "zusammensetzung", name: "Zusammensetzung", kat: "modell", icon: "zusammensetzung", x: 580, y: 470,
    zweck: "Anteile der Einheiten an der Ortsbrust als Regression statt einer Klasse (M6)" },
  { id: "bewertung", name: "Ground-Bewertung", kat: "bewertung", icon: "bewertung", x: 580, y: 200,
    zweck: "Leave-one-borehole-out, Baselines als Hürde, Intervalle über Bohrungen, Ein-Standardfehler-Regel" },
  { id: "konfusion", name: "Konfusionsmatrix", kat: "bewertung", icon: "konfusion", x: 820, y: 70,
    zweck: "Beobachtet gegen vorhergesagt, je Fenster einer Bohrung" },
  { id: "h09", name: "Zufall gegen Bohrung", kat: "bewertung", icon: "h09", x: 820, y: 185,
    zweck: "Wie sehr zufällige Splits der Ringe das Ergebnis schönen (H09)" },
  { id: "robustheit", name: "Robustheit", kat: "bewertung", icon: "robustheit", x: 820, y: 300,
    zweck: "NNDM statt leave-one-borehole-out, verschachtelte Kreuzvalidierung, Permutationswichtigkeit (M4)" },
  { id: "vorhersage", name: "Ground-Vorhersage", kat: "vorhersage", icon: "vorhersage", x: 820, y: 410,
    zweck: "Je Ring: Klasse, konforme Menge, Bereich der Anwendbarkeit (nach Wichtigkeit gewichtet)" },
  { id: "band", name: "Erwartungsband", kat: "pruefung", icon: "band", x: 350, y: 580,
    zweck: "P10–P90 einer Antwort je Klasse aus den Ringen der Bohrungsfenster, konform ausgeglichen (M5)" },
  { id: "abweichung", name: "Abweichungsprüfung", kat: "pruefung", icon: "abweichung", x: 640, y: 580,
    zweck: "Liegt mehr außerhalb, als das Band ohnehin lässt? Treffen Belege mehr als der Zufall? Dann die Zuordnung (H10)" },
  { id: "ringe", name: "Ringe über Station", kat: "vorhersage", icon: "ringe", x: 1070, y: 100,
    zweck: "Vorhersage, Längsschnitt und Bohrungen entlang der Achse" },
  { id: "abstand", name: "Übereinstimmung nach Abstand", kat: "vorhersage", icon: "abstand", x: 1070, y: 230,
    zweck: "Wie oft die Vorhersage dem Längsschnitt folgt, nach Abstand zur nächsten Bohrung (H12)" },
  { id: "twin", name: "GroundTwin-Paket", kat: "ausgabe", icon: "twin", x: 1070, y: 500,
    zweck: "Paket von GroundML (Vorhersage, Prüfung, Bewertung, ganze Kette) für GroundTwin" },
];
const VERBINDUNGEN = [
  ["paket", "datenlage", "Daten"], ["datenlage", "merkmale", "Referenz"], ["merkmale", "bewertung", "Referenz"], ["merkmale", "kennwerte", "Referenz"],
  ["merkmale", "zusammensetzung", "Referenz"], ["lda", "bewertung", "Lerner"], ["lr", "bewertung", "Lerner"],
  ["rf", "bewertung", "Lerner"], ["bewertung", "konfusion", "Ergebnisse"], ["bewertung", "h09", "Ergebnisse"],
  ["bewertung", "robustheit", "Ergebnisse"], ["bewertung", "vorhersage", "Modell"], ["paket", "vorhersage", "Ringe"],
  ["vorhersage", "ringe", "Vorhersage"], ["vorhersage", "abstand", "Vorhersage"], ["vorhersage", "tabelle", "Vorhersage"],
  ["vorhersage", "twin", "Paket"], ["paket", "band", "Ringe"], ["band", "abweichung", "Band"],
  ["abweichung", "twin", "Prüfung"], ["zusammensetzung", "twin", "Anteile"],
];
const SCHRITT_KNOTEN = { paket: ["paket"], datenlage: ["datenlage"], referenz: ["merkmale"], kennwerte: ["kennwerte"],
  bewertung: ["lda", "lr", "rf", "bewertung", "konfusion"], robustheit: ["robustheit"],
  vorhersage: ["vorhersage", "ringe", "abstand", "tabelle"], band: ["band", "abweichung"], stillstaende: ["abweichung"],
  zusammensetzung: ["zusammensetzung"], h09: ["h09"], ausgabe: ["twin"] };
const SCHRITT_TEXT = { paket: "Paket lesen", datenlage: "Datenlage und empfohlene Abläufe", referenz: "Referenz und Merkmale", kennwerte: "Kennzahlen je Klasse",
  bewertung: "Bewertung (leave-one-borehole-out)", robustheit: "Robustheit (NNDM, verschachtelt, Wichtigkeit)",
  vorhersage: "Vorhersage je Ring", band: "Erwartungsband und Abweichungsprüfung",
  stillstaende: "Stillstände nahe den Übergängen (Z5)", zusammensetzung: "Zusammensetzung",
  h09: "Zufall gegen Bohrung (H09)", ausgabe: "Paket schreiben" };
const SYMBOLE = {
  ueberblick: "M4 4h7v7H4z M13 4h7v4h-7z M13 10h7v10h-7z M4 13h7v7H4z",
  workflow: "M5 9a3 3 0 1 0 0.1 0 M19 4a2.5 2.5 0 1 0 0.1 0 M19 15a2.5 2.5 0 1 0 0.1 0 M8 11l8-4 M8 13l8 4",
  paket: "M4 8l8-4 8 4v8l-8 4-8-4z M4 8l8 4 8-4 M12 12v8",
  datenlage: "M10 4a6 6 0 1 0 0.1 0 M14.5 14.5L20 20 M7 10l2 2 4-4",
  merkmale: "M4 6h2 M9 6h11 M4 12h2 M9 12h11 M4 18h2 M9 18h11",
  lr: "M3 19h18 M3 19V5 M5 17c5 0 5-10 10-10h5",
  rf: "M7 3l-4 8h8z M7 11v7 M17 6l-4 8h8z M17 14v5",
  bewertung: "M12 4v16 M7 20h10 M5 8h14 M5 8l-2.5 5h5z M19 8l-2.5 5h5z",
  konfusion: "M4 4h7v7H4z M13 4h7v7h-7z M4 13h7v7H4z M13 13h7v7h-7z",
  h09: "M3 7h4l9 10h5 M3 17h4l3-3.5 M14 10l2-3h5 M18 4l3 3-3 3 M18 14l3 3-3 3",
  vorhersage: "M3 18l6-6 4 4 7-8 M15 8h5v5",
  ringe: "M2 12h20 M6 7v10 M10 7v10 M14 7v10 M18 7v10",
  abstand: "M5 20V7 M10 20v-9 M15 20v-6 M20 20v-3",
  tabelle: "M4 5h16v14H4z M4 10h16 M4 15h16 M10 5v14",
  lda: "M3 20L20 3 M5 8a2 2 0 1 0 0.1 0 M9 5a2 2 0 1 0 0.1 0 M15 17a2 2 0 1 0 0.1 0 M18 13a2 2 0 1 0 0.1 0",
  kennwerte: "M4 20V10 M9 20V4 M14 20v-7 M19 20v-4 M3 20h18",
  robustheit: "M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6z M9 12l2 2 4-4",
  zusammensetzung: "M12 12V3a9 9 0 0 1 9 9z M12 12h9a9 9 0 1 1-9-9z",
  band: "M3 9c4-3 7 2 10-1s5-2 8 0 M3 16c4-3 7 2 10-1s5-2 8 0 M3 12.5h2 M8 12h2 M14 12h2 M19 12.5h2",
  abweichung: "M3 12h4l2-6 3 12 2-6h7 M18 4l3 3 M21 4l-3 3",
  twin: "M14 4h6v6 M20 4l-9 9 M18 14v6H4V6h6",
};

// ---- Hilfen ---------------------------------------------------------------------------------------------------------
const $ = (id) => document.getElementById(id);
function el(tag, attr = {}, ...kinder) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attr)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "text") e.textContent = v;
    else if (k === "klasse") e.className = v;
    else if (k === "stil") e.setAttribute("style", v);
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kinder.flat()) if (k !== null && k !== undefined && k !== false) e.append(k);
  return e;
}
const SVGNS = "http://www.w3.org/2000/svg";
function svg(tag, attr = {}, ...kinder) {
  const e = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attr)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "text") e.textContent = v;
    else if (k === "klasse") e.setAttribute("class", v);
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  }
  for (const k of kinder.flat()) if (k !== null && k !== undefined && k !== false) e.append(k);
  return e;
}
function symbol(name, klasse = "") {
  return svg("svg", { viewBox: "0 0 24 24", "aria-hidden": "true", klasse },
    svg("path", { d: SYMBOLE[name], fill: "none", stroke: "currentColor", "stroke-width": "1.8", "stroke-linecap": "round", "stroke-linejoin": "round" }));
}
function farbe(varName) { return getComputedStyle(document.documentElement).getPropertyValue(varName).trim(); }
function klassenFarbe(name, klassen) {
  if (name === "gemischt") return farbe("--c-gemischt");
  const echte = (klassen || []).filter((k) => k !== "gemischt");
  const i = echte.indexOf(name);
  return i >= 0 && i < 6 ? farbe(`--c${i + 1}`) : farbe("--c-gemischt");
}
// Zahlen nur zum Anzeigen, mit Dezimalkomma wie in GroundModel und GroundTunnel (nie zum Rechnen oder Sortieren)
const komma = (s) => s.replace(".", ",").replace(/^-/, "−");
const zahl = (x, n = 2) => (x === null || x === undefined || Number.isNaN(x) ? "–" : komma(Number(x).toFixed(n)));
const prozent = (x, n = 0) => (x === null || x === undefined ? "–" : `${komma((100 * x).toFixed(n))}\u00a0%`);
/* Sätze des Kerns stehen auch in Konsole und Bericht, dort mit Dezimalpunkt: hier mit Komma. Paragraphen (§9.4),
   Versionen (0.11.0) und Kennungen (D6.1) bleiben, wie sie sind; eine Aufzählung trennt dann das Semikolon. */
const satz = (t) => String(t).replace(/(\[[+\-−]?\d+\.\d+), (?=[+\-−]?\d+\.\d+\])/g, "$1; ").replace(/(?<![\w.§/@])(\d+)\.(\d+)(?![\d.])/g, "$1,$2");
/* Name einer Spalte aus dem Data Dictionary („Spezifische Energie (Rotation)“ statt se_rot_median) */
function groesseName(spalte) {
  const s = ((zustand.ansicht && zustand.ansicht.spalten) || []).find((x) => x.spalte === spalte);
  return (s && s.name) || merkmalKurz(spalte);
}
const nachKennung = (id) => ANSICHTEN.find((a) => a.id === id) || KNOTEN.find((k) => k.id === id);
function speichernLokal(k, v) { try { localStorage.setItem("groundml." + k, JSON.stringify(v)); } catch (e) { console.warn("localStorage", e); } }
function ladenLokal(k, standard) {
  try { const v = localStorage.getItem("groundml." + k); return v === null ? standard : JSON.parse(v); }
  catch (e) { console.warn("localStorage", e); return standard; }
}

async function api(pfad, optionen = {}) {
  const r = await fetch(pfad, optionen);
  const typ = r.headers.get("content-type") || "";
  const daten = typ.includes("json") ? await r.json() : await r.text();
  if (!r.ok) {
    const fehler = new Error((daten && daten.detail) || `${r.status} ${r.statusText}`);
    fehler.status = r.status;
    throw fehler;
  }
  return daten;
}

const tooltip = { el: null };
function tipp(ereignis, inhalt) {
  const t = $("tooltip");
  t.textContent = "";
  t.append(...(Array.isArray(inhalt) ? inhalt : [inhalt]).filter((x) => x !== null && x !== undefined && x !== false));
  t.hidden = false;
  const b = t.getBoundingClientRect();
  let x = ereignis.clientX + 14, y = ereignis.clientY + 14;
  if (x + b.width > innerWidth - 8) x = ereignis.clientX - b.width - 14;
  if (y + b.height > innerHeight - 8) y = ereignis.clientY - b.height - 14;
  t.style.left = `${Math.max(4, x)}px`;
  t.style.top = `${Math.max(4, y)}px`;
}
function tippWeg() { $("tooltip").hidden = true; }
function ttZeile(wert, key, linienFarbe) {
  return el("div", { klasse: "tt-zeile" },
    linienFarbe ? el("i", { stil: `display:inline-block;width:12px;height:2px;background:${linienFarbe}` }) : null,
    el("span", { klasse: "tt-wert", text: wert }), el("span", { klasse: "tt-key", text: key }));
}

function status(text, laeuft = false) {
  const s = $("status");
  s.textContent = "";
  if (laeuft) s.append(el("span", { klasse: "kreisel" }), " ");
  s.append(text);
}

// ---- Zustand der Knoten ---------------------------------------------------------------------------------------------
function sichtbar(k) { return !k.lerner || zustand.einstellungen.lerner.includes(k.id); }
function rechnet() { return !!zustand.lauf && ["laeuft", "wartet"].includes(zustand.lauf.zustand); }
function knotenZustand(id) {
  if (id === "workflow") return "";
  if (id === "ueberblick") return !zustand.paket ? "" : rechnet() ? "laeuft" : zustand.lauf && zustand.lauf.zustand === "fehler" ? "fehler" : zustand.ergebnis && !zustand.veraltet ? "ok" : "veraltet";
  if (!zustand.paket) return id === "paket" ? "" : "leer";
  if (id === "paket") return zustand.ansichtFehler ? "fehler" : zustand.ansicht && zustand.ansicht.hinweise.length ? "warn" : "ok";
  if (id === "datenlage") {
    const d = zustand.ansicht && zustand.ansicht.datenlage;
    if (!d) return zustand.ansichtFehler ? "fehler" : "leer";
    return !d.empfehlung.lernen_moeglich ? "fehler" : d.empfehlung.ablaeufe.some((x) => x.status !== "moeglich") ? "warn" : "ok";
  }
  if (["merkmale", "lda", "lr", "rf"].includes(id)) return zustand.ansicht ? "ok" : "leer";
  const lauf = zustand.lauf;
  if (lauf && (lauf.zustand === "laeuft" || lauf.zustand === "wartet")) {
    const reihe = lauf.schritte || Object.keys(SCHRITT_KNOTEN);
    const jetzt = lauf.schritt ? reihe.indexOf(lauf.schritt) : -1;
    const meiner = reihe.findIndex((s) => (SCHRITT_KNOTEN[s] || []).includes(id));
    return meiner === jetzt ? "laeuft" : meiner < jetzt ? "ok" : "veraltet";
  }
  if (lauf && lauf.zustand === "fehler") return "fehler";
  if (!zustand.ergebnis) return "veraltet";
  if (zustand.veraltet) return "veraltet";
  const b = zustand.ergebnis.bericht;
  if (id === "bewertung" && !b.gewaehlt) return "warn";
  if (["vorhersage", "ringe", "abstand", "h09"].includes(id) && !b.gewaehlt) return "leer";
  if (["band", "abweichung"].includes(id) && !(b.band && b.band.groesse)) return "leer";
  if (id === "abweichung") { const u = b.band.zusammenfassung.urteil; return u && u.stand === "mehr" ? "warn" : "ok"; }
  if (id === "zusammensetzung") return !b.zusammensetzung ? "leer" : b.zusammensetzung.gewaehlt ? "ok" : "warn";
  return "ok";
}
function knotenUnter(id) {
  const a = zustand.ansicht, e = zustand.ergebnis && !zustand.veraltet ? zustand.ergebnis : null;
  const b = e && e.bericht;
  switch (id) {
    case "paket": return a ? `${a.fenster.filter((f) => f.referenz).length} Fenster · ${a.ringe.anzahl} Ringe` : zustand.paket ? "…" : "kein Paket";
    case "datenlage": {
      const d = a && a.datenlage;
      if (!d) return "";
      const n = d.empfehlung.ablaeufe.filter((x) => x.status === "moeglich").length;
      return `${n}/${d.empfehlung.ablaeufe.length} Abläufe möglich`;
    }
    case "merkmale": return a ? `${(zustand.einstellungen.merkmale || a.spalten.filter((s) => s.standard).map((s) => s.spalte)).length} Merkmale` : "";
    case "bewertung": {
      if (!b) return "";
      const g = b.bewertung.find((z) => z.gewaehlt);
      return g ? `★ ${kurz(g.modell)} ${zahl(g.balanced_accuracy)}` : "keins über der Hürde";
    }
    case "konfusion": return b ? `${b.fenster} Fenster` : "";
    case "kennwerte": {
      const m = b && b.kennwerte && b.kennwerte.effektstaerken.merkmale[0];
      return m ? `${merkmalKurz(m.merkmal)} |δ| ${zahl(m.mittel_abs_delta)}` : "";
    }
    case "robustheit": {
      const n = b && b.robustheit && b.robustheit.nndm;
      if (!n) return b ? "ohne NNDM" : "";
      return n.entfernt === 0 ? "NNDM = LOBO" : n.bewertung ? `NNDM ${signiert(n.bewertung.unterschied)}` : `NNDM −${n.entfernt}`;
    }
    case "band": return b && b.band && b.band.groesse ? `${merkmalKurz(b.band.groesse)} · ${Object.keys(b.band.baender[b.band.groesse]).length} Klassen` : "";
    case "abweichung": {
      const z = b && b.band && b.band.zusammenfassung;
      if (!z || !z.urteil) return z ? `${z.ausserhalb} außerhalb` : "";
      return `${{ mehr: "belegt", nicht_mehr: "nicht", offen: "nicht belegt" }[z.urteil.stand]} über ${prozent(z.gegen_soll[0].soll)}`;
    }
    case "zusammensetzung": {
      const z = b && b.zusammensetzung;
      if (!z) return b ? "keine Anteile" : "";
      const g = z.bewertung.find((r) => r.modell === z.gewaehlt);
      return g ? `★ ${kurz(g.modell)} MAE ${zahl(g.mae)}` : "keins unter der Baseline";
    }
    case "h09": return b && b.zufall_gegen_bohrung ? `geschönt ${signiert(b.zufall_gegen_bohrung.schoenung.balanced_accuracy)}` : "";
    case "vorhersage": return b && b.anwendbarkeit ? `${b.anwendbarkeit.ringe_innen}/${b.anwendbarkeit.ringe} anwendbar` : "";
    case "ringe": return e ? `${e.ringe.length} Ringe` : "";
    case "abstand": return b && b.uebereinstimmung_nach_abstand ? `${b.uebereinstimmung_nach_abstand.length} Bänder` : "";
    case "tabelle": return e ? `${e.ringe.length} Zeilen` : "";
    case "twin": return e ? "ZIP bereit" : "";
    default: return "";
  }
}
const kurz = (name) => ({ "Logistische Regression (L2)": "LR", "Random Forest": "RF", "LDA (Schrumpfung)": "LDA",
  "Ridge (L2)": "Ridge", "Random Forest (Regression)": "RF" }[name] || name);
const merkmalKurz = (s) => String(s || "").replace(/_median$/, "").replace("_", " ");
const signiert = (x) => (x === null || x === undefined ? "–" : `${x >= 0 ? "+" : ""}${zahl(x)}`);
const signiertGanz = (x) => (x === null || x === undefined ? "–" : `${x > 0 ? "+" : ""}${komma(String(x))}`);
const MARKE = { ok: "✓", warn: "!", fehler: "×", laeuft: "…", veraltet: "·" };
const MARKE_TEXT = { ok: "fertig", warn: "mit Hinweis", fehler: "Fehler", laeuft: "rechnet", veraltet: "noch nicht gerechnet oder veraltet", leer: "keine Daten" };

// ---- Canvas ---------------------------------------------------------------------------------------------------------
const BREITE = 1180, HOEHE = 650, R = 30, RAND = 50;                 // RAND: Platz für die Beschriftung des ersten Knotens
function position(k) { return zustand.positionen[k.id] || { x: k.x, y: k.y }; }
function leinwandZeichnen() {
  const s = $("leinwand");
  s.textContent = "";
  s.setAttribute("viewBox", `${-RAND} 0 ${BREITE + RAND} ${HOEHE}`);
  s.append(svg("defs", {}, svg("pattern", { id: "punkte", width: 20, height: 20, patternUnits: "userSpaceOnUse" },
    svg("circle", { cx: 1, cy: 1, r: 1, fill: "#2a3039" }))));
  s.append(svg("rect", { x: -RAND, width: BREITE + RAND, height: HOEHE, fill: "url(#punkte)" }));
  const sichtbare = new Map(KNOTEN.filter(sichtbar).map((k) => [k.id, k]));
  const linien = svg("g", {});
  for (const [von, nach, kanal] of VERBINDUNGEN) {
    if (!sichtbare.has(von) || !sichtbare.has(nach)) continue;
    const a = position(sichtbare.get(von)), b = position(sichtbare.get(nach));
    const sx = a.x + R, sy = a.y, tx = b.x - R, ty = b.y;
    const dx = Math.max(40, Math.abs(tx - sx) / 2);
    const d = `M${sx},${sy} C${sx + dx},${sy} ${tx - dx},${ty} ${tx},${ty}`;
    const quelle = knotenZustand(von);
    const klasse = quelle === "ok" || quelle === "warn" ? "verbindung aktiv" : "verbindung leer";
    linien.append(svg("path", { d, klasse }));
    const mx = (sx + 3 * (sx + dx) + 3 * (tx - dx) + tx) / 8, my = (sy + 3 * sy + 3 * ty + ty) / 8;
    linien.append(svg("text", { x: mx, y: my - 5, klasse: "verbindung-text", text: kanal }));
  }
  s.append(linien);
  for (const k of sichtbare.values()) s.append(knotenZeichnen(k));
}
function knotenZeichnen(k) {
  const p = position(k);
  const z = knotenZustand(k.id);
  const g = svg("g", { klasse: `knoten ${z} ${zustand.zuletzt === k.id ? "gewaehlt" : ""}`, transform: `translate(${p.x},${p.y})`,
    tabindex: 0, role: "button", "aria-label": `${k.name}: ${k.zweck}`, style: `--k: var(--k-${k.kat})` });
  g.append(svg("path", { klasse: "anschluss", d: `M${-R - 6},-14 A16 16 0 0 0 ${-R - 6},14` }));
  g.append(svg("path", { klasse: "anschluss", d: `M${R + 6},-14 A16 16 0 0 1 ${R + 6},14` }));
  g.append(svg("circle", { klasse: "kreis", r: R }));
  g.append(svg("g", { transform: "translate(-13,-13) scale(1.08)" }, svg("path", { klasse: "symbol", d: SYMBOLE[k.icon] })));
  g.append(svg("text", { klasse: "name", y: R + 16, text: k.name }));
  const unter = knotenUnter(k.id);
  if (unter) g.append(svg("text", { klasse: "unter", y: R + 30, text: unter }));
  const marke = MARKE[z];
  if (marke) {
    g.append(svg("circle", { klasse: "marke-kreis", cx: R * 0.72, cy: -R * 0.72, r: 8 }));
    g.append(svg("text", { klasse: "marke-text", x: R * 0.72, y: -R * 0.72, text: marke }));
  }
  g.append(svg("title", { text: `${k.name} – ${k.zweck}` }));
  ziehbar(g, k);
  g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); oeffnen(k.id); } });
  return g;
}
function ziehbar(g, k) {
  let start = null;
  g.addEventListener("pointerdown", (e) => {
    const m = $("leinwand").getScreenCTM().inverse();
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(m);
    start = { p, pos: { ...position(k) }, bewegt: false };
    g.setPointerCapture(e.pointerId);
  });
  g.addEventListener("pointermove", (e) => {
    if (!start) return;
    const m = $("leinwand").getScreenCTM().inverse();
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(m);
    const dx = p.x - start.p.x, dy = p.y - start.p.y;
    if (!start.bewegt && Math.hypot(dx, dy) < 4) return;
    start.bewegt = true;
    zustand.positionen[k.id] = { x: Math.min(BREITE - R - 8, Math.max(R + 8, start.pos.x + dx)),
      y: Math.min(HOEHE - R - 36, Math.max(R + 8, start.pos.y + dy)) };
    leinwandZeichnen();
  });
  g.addEventListener("pointerup", () => {
    if (!start) return;
    const bewegt = start.bewegt;
    start = null;
    if (bewegt) speichernLokal("positionen.v4", zustand.positionen);
    else oeffnen(k.id);
  });
}

// ---- Werkzeugkasten -------------------------------------------------------------------------------------------------
function kastenZeichnen() {
  const nav = $("kasten");
  const imFokus = nav.contains(document.activeElement) ? document.activeElement.dataset.id : null;
  nav.textContent = "";
  const f = ($("filter").value || "").toLowerCase();
  const passt = (k) => !f || k.name.toLowerCase().includes(f) || k.zweck.toLowerCase().includes(f);
  const eintrag = (k) => {
    const an = sichtbar(k), z = knotenZustand(k.id), unter = nachKennung(k.id).kat ? knotenUnter(k.id) : "";
    return el("button", { klasse: `werkzeug ${an ? "" : "aus"}`, type: "button", "data-id": k.id, title: `${k.name}: ${k.zweck}` + (unter ? `\n${unter}` : ""),
      "aria-current": zustand.offen === k.id ? "true" : "false", onclick: () => werkzeugKlick(k) },
      el("span", { klasse: "rund" }, symbol(k.icon)), el("span", { klasse: "werkzeug-name", text: k.name }),
      k.lerner ? el("span", { klasse: "aus-marke", title: an ? "im Workflow" : "nicht im Workflow (Klick nimmt ihn auf)",
        "aria-label": an ? "im Workflow" : "nicht im Workflow", text: an ? "●" : "○" })
        : MARKE[z] ? el("span", { klasse: `stand ${z}`, title: MARKE_TEXT[z], "aria-label": MARKE_TEXT[z], text: MARKE[z] }) : null);
  };
  const oben = ANSICHTEN.filter(passt);
  if (oben.length) nav.append(el("div", { klasse: "kategorie ansichten", stil: "--k: var(--gruen)" }, oben.map(eintrag)));
  for (const kat of KATEGORIEN) {
    const knoten = KNOTEN.filter((k) => k.kat === kat.id && passt(k));
    if (!knoten.length) continue;
    nav.append(el("div", { klasse: "kategorie", stil: `--k: var(--k-${kat.id})` },
      el("div", { klasse: "kategorie-kopf" }, el("i"), kat.name), knoten.map(eintrag)));
  }
  if (imFokus) { const b = nav.querySelector(`[data-id="${imFokus}"]`); if (b) b.focus({ preventScroll: true }); }
}
function werkzeugKlick(k) {
  if (k.lerner && !sichtbar(k)) {
    einstellen({ lerner: [...zustand.einstellungen.lerner, k.id] });
  }
  oeffnen(k.id);
}

// ---- Kopf, Familie, Fenster -----------------------------------------------------------------------------------------
function laufLeiste() {
  const l = $("lauf-leiste");
  l.textContent = "";
  const p = zustand.pakete.find((x) => x.id === zustand.paket);
  l.append(el("button", { klasse: "paket-chip", type: "button", title: "Ground-Paket öffnen", onclick: () => oeffnen("paket") },
    p ? el("span", { text: `◇ ${p.projekt || p.name}` }) : el("span", { klasse: "leise", text: "kein Paket" }),
    p && p.kette ? el("span", { klasse: "kette", text: p.kette.join(" ← ") }) : null));
  const laeuft = rechnet();
  l.append(el("button", { klasse: `knopf ${zustand.veraltet && !laeuft ? "veraltet" : ""}`, type: "button", disabled: !zustand.paket || laeuft || !zustand.ansicht,
    title: "Den Workflow mit diesen Einstellungen rechnen (leave-one-borehole-out, Vorhersage je Ring, Paket)",
    onclick: () => { if (VOR_DEM_LAUF.has(zustand.offen)) oeffnen("ueberblick"); ausfuehren(); } },
    laeuft ? el("span", { klasse: "kreisel" }) : "▶", laeuft ? " rechnet …" : " Ausführen"));
  const auto = el("input", { type: "checkbox", onchange: (e) => { zustand.auto = e.target.checked; speichernLokal("auto", zustand.auto); if (zustand.auto && zustand.veraltet) ausfuehren(); } });
  auto.checked = zustand.auto;
  l.append(el("label", { klasse: "auto", title: "Wie »Apply automatically« in Orange: jede Änderung rechnet neu (ein Lauf dauert einige Sekunden)" }, auto, "automatisch"));
}
function familie() {
  const f = $("familie");
  f.textContent = "";
  const i = zustand.info || {};
  // Mit dem Beispielvortrieb oeffnet der Schalter dasselbe Beispiel in der anderen App (?beispiel=, docs/07)
  const b = i.beispiel && zustand.paket === i.beispiel.kennung ? `/?beispiel=${encodeURIComponent(i.beispiel.kennung)}` : "";
  const name = b ? `${i.beispiel.name} in ` : "";
  f.append(
    el("a", { klasse: "familie-app", href: (i.groundmodel || "http://localhost:8500") + b, target: "_blank", rel: "noopener", title: `${name}GroundModel: Baugrundmodell aus dem Gutachten` },
      "⛰ ", el("span", { klasse: "familie-name", text: "GroundModel" }), " ↗"),
    el("a", { klasse: "familie-app", href: (i.groundtunnel || "http://localhost:8600") + b, target: "_blank", rel: "noopener", title: `${name}GroundTunnel: Vortrieb je Ring und Station` },
      "⛏ ", el("span", { klasse: "familie-name", text: "GroundTunnel" }), " ↗"),
    el("span", { klasse: "familie-app aktiv", title: "Baugrund aus Maschinendaten (diese App)" }, "◆ ", el("span", { klasse: "familie-name", text: "GroundML" })));
}

/* Beispielvortrieb der Ground Family (docs/07): mit ?beispiel= oder in einem leeren Arbeitsplatz geladen und einmal
   gerechnet, damit er immer zu sehen ist. */
async function beispielLaden({ rechnen = true } = {}) {
  status("Beispielvortrieb wird geladen …", true);
  const p = await api("/api/paket/beispiel", { method: "POST" });
  await paketeLaden();
  await paketWaehlen(p.id, { datenlageZeigen: true });
  if (rechnen && !zustand.ergebnis) await ausfuehren();
  else status("Beispielvortrieb geladen");
}
/* Wer von einer Eingabe aus rechnet, sieht danach den Überblick; ein offenes Ergebnis bleibt offen und wird neu. */
const VOR_DEM_LAUF = new Set(["paket", "datenlage", "merkmale", "lda", "lr", "rf"]);
function ansichtMerken(id, verlauf = "neu") {                       // die Ansicht steht als #kennung in der Adresse: „Zurück“ geht
  zustand.offen = id;
  if (KNOTEN.some((k) => k.id === id)) zustand.zuletzt = id;
  speichernLokal("offen", id);
  if (verlauf && location.hash !== `#${id}`) history[verlauf === "neu" ? "pushState" : "replaceState"](null, "", `${location.pathname}${location.search}#${id}`);
}
function oeffnen(id, verlauf = "neu") {
  ansichtMerken(id, verlauf);
  const imKasten = $("kasten").contains(document.activeElement);
  kastenZeichnen();
  fensterZeigen();
  scrollTo(0, 0);
  if (!imKasten) (id === "workflow" ? $("leinwand-bereich") : $("fenster")).focus({ preventScroll: true });
}
function allesZeichnen() {
  familie();
  laufLeiste();
  kastenZeichnen();
  fensterZeigen();
}

// ---- Pakete, Einstellungen, Läufe -----------------------------------------------------------------------------------
async function paketeLaden() { zustand.pakete = await api("/api/pakete"); }
async function paketWaehlen(id, { datenlageZeigen = false } = {}) {
  zustand.paket = id;
  speichernLokal("paket", id);
  if (id && datenlageZeigen) ansichtMerken("datenlage", "gleich");   // erster Schritt (ML25)
  zustand.ansicht = null; zustand.ansichtFehler = null; zustand.ergebnis = null; zustand.lauf = null; zustand.veraltet = true;
  allesZeichnen();
  if (!id) return;
  await ansichtLaden();
  const laeufe = await api(`/api/paket/${id}/laeufe`);
  const letzter = laeufe.find((l) => l.zustand === "fertig");
  if (letzter) await ergebnisLaden(letzter.id, true);
  allesZeichnen();
}
async function ansichtLaden() {
  const e = zustand.einstellungen;
  try {
    zustand.ansicht = await api(`/api/paket/${zustand.paket}?halbbreite=${e.halbbreite}&ohne_ungepruefte=${e.ohne_ungepruefte}`);
    zustand.ansichtFehler = null;
  } catch (err) {
    zustand.ansicht = null; zustand.ansichtFehler = err.message;
  }
}
async function ergebnisLaden(laufId, einstellungenUebernehmen = false) {
  const r = await api(`/api/lauf/${laufId}`);
  zustand.lauf = r.zustand;
  if (r.zustand.zustand !== "fertig") return;
  zustand.ergebnis = r;
  if (einstellungenUebernehmen) {
    const { paket, ...rest } = r.einstellungen;
    const vorher = zustand.einstellungen.halbbreite + "|" + zustand.einstellungen.ohne_ungepruefte;
    zustand.einstellungen = { ...zustand.einstellungen, ...rest };
    if (vorher !== zustand.einstellungen.halbbreite + "|" + zustand.einstellungen.ohne_ungepruefte) await ansichtLaden();
  }
  zustand.veraltet = false;
}
async function einstellen(aenderung) {
  const vorher = { ...zustand.einstellungen };
  zustand.einstellungen = { ...zustand.einstellungen, ...aenderung };
  zustand.veraltet = true;
  speichernLokal("einstellungen", zustand.einstellungen);
  if (vorher.halbbreite !== zustand.einstellungen.halbbreite || vorher.ohne_ungepruefte !== zustand.einstellungen.ohne_ungepruefte) {
    await ansichtLaden();
  }
  allesZeichnen();
  if (zustand.auto) ausfuehren();
}
async function ausfuehren() {
  if (!zustand.paket || (zustand.lauf && ["laeuft", "wartet"].includes(zustand.lauf.zustand))) return;
  const e = zustand.einstellungen;
  try {
    zustand.lauf = await api(`/api/paket/${zustand.paket}/lauf`, { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ halbbreite: e.halbbreite, merkmale: e.merkmale, lerner: e.lerner, alpha: e.alpha,
        bootstrap: e.bootstrap, ohne_ungepruefte: e.ohne_ungepruefte }) });
  } catch (err) {
    zustand.lauf = { zustand: "fehler", fehler: err.message };
    status(`Fehler: ${err.message}`);
    allesZeichnen();
    return;
  }
  allesZeichnen();
  beobachten(zustand.lauf.id);
}
async function beobachten(id) {
  const schritt = zustand.lauf && zustand.lauf.schritt;
  const z = await api(`/api/lauf/${id}`).catch((err) => ({ zustand: { zustand: "fehler", fehler: err.message } }));
  zustand.lauf = z.zustand;
  if (["laeuft", "wartet"].includes(z.zustand.zustand)) {
    status(`${SCHRITT_TEXT[z.zustand.schritt] || "wartet"} …`, true);
    if (z.zustand.schritt !== schritt) {                            // nur beim Wechsel des Schritts, sonst verliert die Seite Fokus und Tooltip
      laufLeiste(); kastenZeichnen();
      if (["ueberblick", "workflow"].includes(zustand.offen)) fensterZeigen();
    }
    setTimeout(() => beobachten(id), 700);
    return;
  }
  if (z.zustand.zustand === "fertig") {
    zustand.ergebnis = z;
    zustand.veraltet = false;
    status(`Fertig: Lauf ${id} · ${new Date().toLocaleTimeString("de-DE")}`);
  } else {
    status(`Fehler im Lauf: ${z.zustand.fehler}`);
  }
  allesZeichnen();
}

// ---- Übergabe aus GroundTunnel (?pkg=): die Seite holt, der Server nie (ML8) -----------------------------------------
async function uebernehmen(url) {
  const band = $("uebergabe");
  band.hidden = false; band.className = "band";
  band.textContent = "";
  band.append(el("span", { klasse: "kreisel" }), el("span", { text: ` Paket aus GroundTunnel wird geholt: ${url}` }));
  const dateien = new Map();
  async function holen(manifestUrl, praefix, tiefe) {
    if (tiefe > 6) throw new Error("zu tief geerbt");
    const r = await fetch(manifestUrl);
    if (!r.ok) throw new Error(`${manifestUrl}: ${r.status}`);
    const text = await r.text();
    dateien.set(praefix + "ground-package.json", new Blob([text], { type: "application/json" }));
    const m = JSON.parse(text);
    for (const f of m.files || []) {
      const rf = await fetch(new URL(f.path, manifestUrl));
      if (!rf.ok) throw new Error(`${f.path}: ${rf.status}`);
      dateien.set(praefix + f.path, await rf.blob());
    }
    for (const e of m.inherits || []) {
      if (/^[a-z]+:\/\//.test(e.manifest)) continue;
      const ordner = e.manifest.includes("/") ? e.manifest.slice(0, e.manifest.lastIndexOf("/") + 1) : "";
      if (!dateien.has(praefix + e.manifest)) await holen(new URL(e.manifest, manifestUrl).href, praefix + ordner, tiefe + 1);
    }
    return m;
  }
  try {
    const m = await holen(url, "", 0);
    const fd = new FormData();
    const pfade = [...dateien.keys()];
    for (const p of pfade) fd.append("dateien", dateien.get(p), p.split("/").pop());
    fd.append("pfade", JSON.stringify(pfade));
    fd.append("quelle", url);
    const p = await api("/api/paket/dateien", { method: "POST", body: fd });
    band.textContent = "";
    band.append(el("span", { text: `✓ Paket ${m.project} von ${m.from} übernommen (${pfade.length} Dateien${p.gueltig ? "" : ", ungültig: " + p.befunde.join("; ")}).` }),
      el("button", { klasse: "knopf klein", type: "button", text: "▶ Ausführen", onclick: () => { band.hidden = true; ausfuehren(); } }),
      el("button", { klasse: "knopf zweit klein", type: "button", text: "Schließen", onclick: () => { band.hidden = true; } }));
    history.replaceState(null, "", location.pathname + location.hash);
    await paketeLaden();
    await paketWaehlen(p.id, { datenlageZeigen: true });
  } catch (err) {
    band.className = "band fehler";
    band.textContent = `Paket nicht übernommen: ${err.message}. GroundTunnel erreichbar? Sonst das ZIP im Widget Ground-Paket öffnen.`;
  }
}

// ---- Start ----------------------------------------------------------------------------------------------------------
async function start() {
  zustand.positionen = ladenLokal("positionen.v4", {});
  zustand.auto = ladenLokal("auto", false);
  const ausAdresse = () => { const id = location.hash.slice(1); return nachKennung(id) ? id : null; };
  const erste = ausAdresse() || ladenLokal("offen", "ueberblick");
  ansichtMerken(nachKennung(erste) ? erste : "ueberblick", "gleich");
  window.addEventListener("popstate", () => oeffnen(ausAdresse() || "ueberblick", ""));
  zustand.einstellungen = { ...zustand.einstellungen, ...ladenLokal("einstellungen", {}) };
  $("filter").addEventListener("input", kastenZeichnen);
  $("positionen").addEventListener("click", (e) => { e.preventDefault(); zustand.positionen = {}; speichernLokal("positionen.v4", {}); oeffnen("workflow"); });
  try {
    zustand.info = await api("/api/info");
  } catch (err) {
    status(`Server nicht erreichbar: ${err.message}`);
    return;
  }
  $("info").textContent = `GroundML ${zustand.info.version} · ${zustand.info.woerterbuch}`;
  $("wb").textContent = zustand.info.woerterbuch;
  $("quellcode").href = zustand.info.quellcode;
  familie();
  await paketeLaden();
  const suche = new URLSearchParams(location.search);
  const pkg = suche.get("pkg");
  if (pkg) {
    allesZeichnen();
    await uebernehmen(pkg);
  } else if (suche.get("beispiel") || !zustand.pakete.length) {
    if (suche.get("beispiel")) history.replaceState(null, "", location.pathname);
    try {
      await beispielLaden();
    } catch (err) {
      status(`Beispiel nicht geladen: ${err.message}`);
    }
    return;
  } else {
    const gemerkt = ladenLokal("paket", null);
    const id = zustand.pakete.some((p) => p.id === gemerkt) ? gemerkt : (zustand.pakete[0] || {}).id || null;
    await paketWaehlen(id);
  }
  const laufend = zustand.paket ? (await api(`/api/paket/${zustand.paket}/laeufe`)).find((l) => ["laeuft", "wartet"].includes(l.zustand)) : null;
  if (laufend) beobachten(laufend.id);
  else status(zustand.paket ? (zustand.veraltet ? "Bereit · noch nicht gerechnet: ▶ Ausführen" : "Bereit") : "Bereit · ein Paket öffnen oder den Beispielvortrieb laden");
}
document.addEventListener("DOMContentLoaded", start);
