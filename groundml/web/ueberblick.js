"use strict";
/* Überblick (ML31): das Ergebnis des letzten Laufs in vier Fragen, mit den Vorbehalten daneben. Er rechnet nichts: jede
   Zahl steht so im Bericht des Laufs oder in der Datenlage des Pakets, die Widgets dahinter zeigen, woher sie kommt. */

function verweis(id, text) {
  const k = nachKennung(id);
  return el("button", { klasse: "verweis", type: "button", title: k.zweck, onclick: () => oeffnen(id), text: text || k.name });
}

/* Eine Frage: Antwort groß, Beleg klein, Verweise auf die Widgets. art: ok | warn | aus | offen */
function frage(titel, art, antwort, einheit, belege, ziele) {
  const marke = { ok: "✓", warn: "!", aus: "×", offen: "·" }[art];
  return el("article", { klasse: `frage ${art}` },
    el("h3", {}, el("span", { klasse: "marke", "aria-hidden": "true", text: marke }), titel),
    el("p", { klasse: "antwort" }, el("b", { text: antwort }), einheit ? ` ${einheit}` : null),
    ...belege.filter(Boolean).map((b) => el("p", { klasse: "beleg", text: b })),
    el("div", { klasse: "verweise" }, ziele.map((z) => verweis(z))));
}

function frageDaten(a) {
  const d = a && a.datenlage;
  if (!d) return frage("Reichen die Daten?", "offen", "–", "", ["Keine Datenlage für dieses Paket."], ["paket"]);
  const ab = d.empfehlung.ablaeufe, n = ab.filter((x) => x.status === "moeglich").length;
  const ref = a.fenster.filter((f) => f.referenz).length;
  return frage("Reichen die Daten?", !d.empfehlung.lernen_moeglich ? "aus" : n < ab.length ? "warn" : "ok",
    `${n} von ${ab.length}`, "Abläufen möglich",
    [`${ref} von ${a.fenster.length} Bohrungsfenstern sind Referenz, ${a.klassen.length} Klassen, ${a.ringe.anzahl} Ringe.`,
      d.empfehlung.lernen_moeglich ? null : "Aus diesen Daten lässt sich kein Boden aus der Maschine lernen."], ["datenlage", "paket"]);
}

function frageModell(b) {
  const titel = "Erkennt die Maschine den Boden?", g = b.bewertung.find((z) => z.gewaehlt), h = b.gegen_huerde;
  if (!g) return frage(titel, "warn", "Kein Modell", "über der Hürde", ["Das ist ein Ergebnis, kein Fehler: es gibt keine Vorhersage je Ring."], ["bewertung"]);
  const zh = h && b.bewertung.find((z) => z.modell === h.huerde);
  return frage(titel, (b.einordnung || []).length ? "warn" : "ok", zahl(g.balanced_accuracy), `balanced accuracy mit ${kurz(g.modell)}`,
    ["Anteil richtig erkannter Fenster, gemittelt über die Klassen, an Bohrungen, die das Modell nicht kannte.",
      `95 %: ${zahl(g.balanced_accuracy_lo)} bis ${zahl(g.balanced_accuracy_hi)} an ${b.bohrungen} Bohrungen.${zh ? ` Hürde ${zahl(zh.balanced_accuracy)}: ${zh.modell.replace("Baseline: ", "")}.` : ""}`,
    ], ["bewertung", "konfusion", "robustheit"]);
}

function frageGeltung(b) {
  const titel = "Wo gilt die Vorhersage?", an = b.anwendbarkeit, k = b.konform;
  if (!b.gewaehlt || !an) return frage(titel, "offen", "Nirgends", "", ["Ohne Modell über der Hürde wird kein Ring vorhergesagt."], ["vorhersage"]);
  return frage(titel, an.ringe_innen < an.ringe ? "warn" : "ok", `${an.ringe_innen} von ${an.ringe}`, "Ringen",
    ["Die übrigen sehen anders aus als jedes Fenster und werden nicht gedeutet.",
      k ? `Die konformen Mengen treffen ${prozent(k.abdeckung)} der Fenster, Soll ${prozent(k.soll)}${k.abdeckung_lo == null ? "" : ` (95 %: ${prozent(k.abdeckung_lo)} bis ${prozent(k.abdeckung_hi)} bei ${k.n} Fenstern)`}.` : null],
    ["vorhersage", "ringe", "abstand"]);
}

function frageAbweichung(b) {
  const titel = "Wo weicht der Vortrieb ab?", bd = b.band;
  if (!bd || !bd.groesse) return frage(titel, "offen", "Kein Band", "", [bd && bd.hinweis ? satz(bd.hinweis) : null], ["band"]);
  const z = bd.zusammenfassung, u = z.urteil;                      // ML32: erst der Anteil je Klasse, dann der Zufall
  if (!u) return frage(titel, "offen", "Nicht verglichen", "", ["Dieser Lauf kommt aus einer älteren Version. Neu ausführen, dann steht hier der Anteil je Klasse."], ["abweichung"]);
  const soll = prozent(z.gegen_soll[0].soll), klassen = z.gegen_soll.slice(1), ueber = klassen.filter((k) => k.ueberschuss), g = z.gegen_zufall.regeln.geplant;
  return frage(titel, { mehr: "warn", nicht_mehr: "ok", offen: "offen" }[u.stand],
    ueber.length ? `${ueber.length} von ${klassen.length}` : u.stand === "mehr" ? "Insgesamt" : "In keiner Klasse", ueber.length ? `Klassen belegt über ${soll}` : `belegt mehr als ${soll}`,
    [`Das Band lässt ohne jede Ursache ${soll} der Ringe außerhalb. Hier: ${klassen.map((k) => `${k.klasse} ${prozent(k.anteil)}${k.ki95 ? ` (95\u00a0%: ${spanne(k.ki95)})` : " (zu wenige Ringe für ein Intervall)"}`).join(", ")}.`,
      g ? `Einen Beleg aus Maschine oder Betrieb haben ${prozent(g.anteil)} der Läufe, zufällig wären es ${prozent(g.zufall)}.` : `Kein Vergleich mit dem Zufall: ${z.gegen_zufall.grund}.`,
      u.gestuetzt ? "Die Zuordnung zu Ursachen ist gestützt." : u.gestuetzt === null ? "Die Zuordnung zu Ursachen ist nicht beurteilbar." : "Die Zuordnung zu Ursachen ist damit nicht gestützt, aber auch nicht widerlegt."],
    ["abweichung", "band"]);
}

/* Während des Laufs: seine Schritte in der Reihenfolge des Kerns */
function schritteListe(lauf) {
  const reihe = lauf.schritte || Object.keys(SCHRITT_TEXT), jetzt = lauf.schritt ? reihe.indexOf(lauf.schritt) : -1;
  return el("ol", { klasse: "schritte" }, reihe.map((s, i) => el("li", { klasse: i < jetzt ? "fertig" : i === jetzt ? "jetzt" : "", "aria-current": i === jetzt ? "step" : null },
    el("span", { klasse: "marke" }, i < jetzt ? "✓" : i === jetzt ? el("span", { klasse: "kreisel" }) : "·"), SCHRITT_TEXT[s] || s)));
}

function ueberblickZeigen(f) {
  const haupt = el("div", { klasse: "hauptbereich ueberblick" });
  const p = zustand.pakete.find((x) => x.id === zustand.paket), a = zustand.ansicht, erg = zustand.ergebnis;
  const laeuft = zustand.lauf && ["laeuft", "wartet"].includes(zustand.lauf.zustand);
  const e = erg && erg.einstellungen, wann = erg && erg.zustand.fertig ? new Date(erg.zustand.fertig).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" }) : null;
  f.append(el("div", { klasse: "fenster-kopf" }, el("span", { klasse: "rund" }, symbol("ueberblick")), el("h2", { text: "Überblick" }),
    el("span", { klasse: "zweck", text: erg ? [p && (p.projekt || p.name), wann && `Lauf vom ${wann}`, `Bohrungsfenster ±${zahl(e.halbbreite, 0)} m`, `${erg.bericht.merkmale.length} Merkmale`].filter(Boolean).join(" · ")
      : "Das Ergebnis eines Laufs in vier Fragen" })), haupt);
  if (!zustand.paket) {
    haupt.append(leer("GroundML fragt, ob die Daten der Maschine den Boden an der Ortsbrust erkennen lassen: gelernt an den Bohrungen, geprüft an Bohrungen, die das Modell nicht kannte. Dazu braucht es ein Paket von GroundTunnel.",
      el("div", { klasse: "leiste" }, el("button", { klasse: "knopf", type: "button", text: "Beispielvortrieb laden", onclick: () => beispielLaden() }),
        el("button", { klasse: "knopf zweit", type: "button", text: "Ground-Paket öffnen", onclick: () => oeffnen("paket") }))));
    return;
  }
  if (zustand.ansichtFehler) haupt.append(el("p", { klasse: "hinweis fehler", text: zustand.ansichtFehler }));
  if (zustand.lauf && zustand.lauf.zustand === "fehler") haupt.append(el("p", { klasse: "hinweis fehler", text: `Lauf mit Fehler: ${zustand.lauf.fehler}` }));
  if (laeuft) haupt.append(el("h3", { text: erg ? "Der Workflow rechnet neu, darunter steht noch der letzte Lauf" : "Der Workflow rechnet" }), schritteListe(zustand.lauf));
  else if (erg && zustand.veraltet) haupt.append(el("p", { klasse: "hinweis info", text: "Einstellungen geändert: das Ergebnis gehört zum letzten Lauf. ▶ Ausführen rechnet neu." }));
  if (!erg) {
    if (!a) { if (!zustand.ansichtFehler) haupt.append(leer("Lädt …")); return; }
    haupt.append(el("div", { klasse: "fragen" }, frageDaten(a)));
    if (!laeuft) haupt.append(leer("Für dieses Paket ist noch nichts gerechnet. Ein Lauf beantwortet, ob die Maschine den Boden erkennt, wo das gilt und wo der Vortrieb abweicht.",
      el("button", { klasse: "knopf", type: "button", text: "▶ Ausführen", onclick: ausfuehren, disabled: !a.datenlage })));
    return;
  }
  const b = erg.bericht;
  haupt.append(el("div", { klasse: "fragen" }, frageDaten(a), frageModell(b), frageGeltung(b), frageAbweichung(b)));
  const vorbehalte = [...(b.einordnung || []), ...(b.hinweise || [])];
  if (vorbehalte.length) haupt.append(el("div", { klasse: "hinweis" }, el("b", { text: "Vorbehalte" }), el("ul", {}, vorbehalte.map((x) => el("li", { text: satz(x) })))));
  const st = erg.ringe.map((r) => r.station_schneidrad ?? r.ring), bereich = [Math.min(...st), Math.max(...st)];
  if (b.gewaehlt) haupt.append(el("section", {}, el("h3", { text: "Vorhersage je Ring gegen den Längsschnitt" }), ringeDiagramm(haupt, erg.ringe, b.klassen, b.lobo.fenster)));
  if (b.band && b.band.groesse) haupt.append(el("section", {}, el("h3", { text: `${groesseName(b.band.groesse)} je Ring gegen das Erwartungsband` }),
    bandDiagramm(haupt, erg.ringe, b.klassen, { groesse: b.band.groesse, hoehe: 230, links: 150, bereich })));
  haupt.append(el("p", { klasse: "leise klein", text: "Die Vorhersage ist eine Prognose. Eine Abweichung ist eine Stelle zum Nachsehen, nie eine Korrektur des Längsschnitts oder des Gutachtens." }));
}
