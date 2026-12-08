// German texts of the mod's page, the same keys as pl.js (the source). Terms follow the configurator's de.js.
(function () {
  const W = "https://github.com/Mrucznik/vs-temporal-rebirth/wiki/";
  const wiki = (page, label) => `<a href="${W}${page}" target="_blank" rel="noopener">${label}</a>`;
  // "1 Stunde", "2 Stunden", "1,5 Stunden".
  const count = (n, one, many) => String(n).replace(".", ",") + " " + (n === 1 ? one : many);
  // The place of an afterlife or a return, in the forms the sentences below need.
  const places = {
    Body: { with: "an den Todesort", at: "am Todesort" },
    Spawn: { with: "an den Wiederbelebungspunkt", at: "am Wiederbelebungspunkt" },
    Fixed: { with: "an einen vom Admin markierten Ort", at: "an einem vom Admin markierten Ort" },
  };

  (window.TR_SITE ??= {}).de = {
    name: "Deutsch",
    meta: {
      title: "Temporal Rebirth – eine Mod für Vintage Story",
      description: "Eine Mod für Vintage Story. Temporale Zahnräder geben zusätzliche Leben. Nach dem letzten ist ein Spieler eine Weile aus dem Spiel und kehrt dann zurück. Form, Zeit und Weg zurück stellst du selbst ein.",
    },
    nav: {
      skip: "Zum Inhalt", home: "Startseite", config: "Konfigurator", wiki: "Wiki", menu: "Inhalt", language: "Sprache",
      sections: { rules: "Was du einstellst", presets: "Vorlagen", how: "Schritt für Schritt", forms: "Formen", rituals: "Ritual", install: "Installation" },
    },
    hero: {
      kicker: "Eine Mod für Vintage Story 1.22",
      pitch: "Der Tod muss nicht das Ende sein.<br>Steh wieder auf oder <em>such die Sterblichen heim</em>.",
      lead: "Eine weitgehend einstellbare Mod, die verändert, was nach deinem letzten Tod passiert, wenn du mit begrenzten Leben spielst. Du kehrst als Geist oder Drifter zurück, landest im Jenseits oder wirst vom Server ausgeschlossen. Ein Freund kann dich mit einem Ritual zurückholen. Das sind nur einige der vielen Möglichkeiten!",
      download: "Bei Mod DB herunterladen", github: "Versionen auf GitHub", config: "Konfigurator", how: "Was du einstellen kannst",
      video: "Ein Freund sieht ein Irrlicht, nimmt ein Zahnrad in die Hand und sieht das Echo. Er führt das Ritual durch, und der Spieler ist zurück im Spiel.",
      facts: ["Server und Einzelspieler", "7 fertige Vorlagen", 'Funktioniert mit der Mod <a href="https://mods.vintagestory.at/downed" target="_blank" rel="noopener">Downed</a>'],
    },
    video: { enlarge: "Video vergrößern", close: "Schließen", play: "Abspielen", soundOn: "Ton einschalten", soundOff: "Ton ausschalten", unsupported: "Dein Browser kann dieses Video nicht abspielen." },

    rules: {
      title: "Was du einstellst",
      lead: "Die Mod besteht aus ein paar Entscheidungen. Triff jede selbst oder nimm eine fertige Vorlage.",
      list: [
        { icon: "gear", name: "Leben", text: "Mit wie vielen Leben ein Spieler beginnt und wie viele jedes temporale Zahnrad gibt." },
        { icon: "i-Ghost", name: "Was er nach dem letzten Tod ist", text: "Ein Geist, ein Drifter oder ein Zuschauer, er landet im Jenseits oder wird eine Weile vom Server ausgeschlossen." },
        { icon: "i-Exile", name: "Wo er wartet", text: "Am Todesort, am Wiederbelebungspunkt oder an einem Ort, den du baust, etwa auf einem Friedhof." },
        { icon: "i-Timeout", name: "Wie lange", text: "Eine Stunde, bis zum Morgen, ein paar Tage oder unbegrenzt. Die Zeit kann auch laufen, während der Spieler offline ist, oder nur, während er spielt." },
        { icon: "i-Rift", name: "Wie er zurückkehrt", text: "Von selbst, wenn die Zeit um ist, durch das Ritual eines Freundes oder durch einen temporalen Riss." },
      ],
      config: "Konfigurator öffnen",
      configNote: "Der Konfigurator läuft im Browser. Er gibt dir eine fertige Einstellungsdatei oder einen Befehl zum Einfügen im Spiel.",
    },

    how: {
      title: "Schritt für Schritt",
      lead: "Was ein Spieler mit den Standardeinstellungen sieht. Klicke auf einen Schritt, um ein Video zu sehen.",
      or: "oder",
      steps: [
        { short: "Leben aus Zahnrädern", title: "Zahnräder geben Leben", video: "M3",
          caption: "Ein Spieler benutzt ein Zahnrad und bekommt ein Leben. Der Todesbildschirm zeigt, wie viele übrig sind.",
          text: "Ein Spieler beginnt mit ein paar Leben. Jedes <b>temporale Zahnrad</b>, das er benutzt, gibt ein weiteres.",
          more: "Wie viele Leben zu Beginn und wie viele ein Zahnrad gibt, stellst du im Konfigurator ein." },
        { short: "Letzter Tod", title: "Das letzte Leben", video: "W4",
          caption: "Das Irrlicht eines Geistes, wie ein anderer Spieler es sieht.",
          text: "Solange ein Spieler Leben hat, wird er wie gewohnt wiederbelebt. Nach dem letzten wird er am Todesort zum <b>Geist</b>. Andere sehen dort ein schwebendes Irrlicht.",
          more: "Alle bekommen eine Nachricht, dass er sein letztes Leben verloren hat. Das Inventar folgt den üblichen Regeln der Welt." },
        { short: "Geist", title: "Geist", video: "W6",
          caption: "Ein Geist fliegt, kommt nicht durch Wände und hält an der Barriere.",
          text: "Ein Geist fliegt und schaut sich um, kann aber nichts berühren. Weit vom Todesort kommt er nicht, denn die <b>Barriere</b> hält ihn auf.",
          more: "Statt eines Geistes kannst du eine andere Form wählen. Alle stehen weiter unten unter <a href=\"#formy\">Formen</a>." },
        { short: "Warten", title: "Warten", video: "W14",
          caption: "Die letzten Sekunden des Timers. Ist die Zeit um, kehrt der Spieler an einem anderen Ort zurück.",
          text: "Ein Timer auf dem Bildschirm zeigt, wie lange es bis zur Rückkehr dauert. Standardmäßig kehrt der Spieler am nächsten Morgen zurück.",
          more: "Die Zeit läuft auch, wenn der Spieler nicht spielt. Das kannst du ausschalten." },
        { short: "Ritual", title: "Das Ritual eines Freundes", video: "W16", alt: true,
          caption: "Ein Ritual neben einem Geist. Zurück kommt der, den der Freund ansieht.",
          text: "Ein Freund kann ihn früher zurückholen. Er stellt sich mit einem temporalen Zahnrad in der Hand neben den Geist und benutzt es.",
          more: "Mehr unter <a href=\"#rytualy\">Ritual</a>." },
        { short: "Rückkehr", title: "Rückkehr", video: "W10",
          caption: "Der Spieler ist zurück, und eine Freundin winkt ihm zur Begrüßung.",
          text: "Der Spieler kehrt mit einem Leben zurück und kann wieder Zahnräder sammeln.",
          more: "Als Admin kannst du einen Spieler früher zurückholen. Die Befehle stehen im " + wiki("Commands-and-Permissions", "Wiki") + "." },
      ],
    },

    presets: {
      title: "Vorlagen",
      lead: "Du musst nicht alles einzeln einstellen. Nimm eine Vorlage und ändere, was du willst. Klicke auf eine Vorlage, um zu sehen, was einen Spieler nach seinem letzten Tod erwartet.",
      rows: { form: "Form", where: "Bindung", time: "Zeit", back: "Rückkehr", ritual: "Ritual" },
      configure: "Diese Vorlage im Konfigurator öffnen",
      // Presets that work well in single player get a ribbon.
      single: { ids: ["DontStarve"], label: "#single", title: "Gut für Einzelspieler" },
      videos: { Ghost: "W4", Rift: "W15", Drifter: "D4", Afterlife: "M5", Timeout: "W11", DontStarve: "M6", Hardcore: "M2-ban" },
      captions: {
        Ghost: "Ein Spieler stirbt, und am Todesort bleibt ein Irrlicht.", Rift: "Ein Freund führt das Ritual an einem temporalen Riss durch.",
        Drifter: "Ein Drifter geht in einen Riss und kehrt in seinen eigenen Körper zurück, 2 Gesundheit schwächer.", Afterlife: "Ein Verbannter spielt normal an einem festen Ort, bis die Zeit um ist.",
        Timeout: "Ein Ritual an einem Riss hebt einen Bann auf.", DontStarve: "Ein Geist schwebt in einem Riss und kehrt allein zurück, etwas schwächer.", Hardcore: "Nach dem letzten Tod trennt der Server den Spieler.",
      },
      // Sentences from the preset's values (schema.js). s = all settings after the preset.
      form: (s) => ({
        Ghost: {
          Nobody: "Geist. Niemand sieht ihn.",
          Wisp: "Geist. Andere sehen ein Irrlicht.",
          WispAndEcho: "Geist. Andere sehen ein Irrlicht, ein Freund mit einem Zahnrad in der Hand sieht seine Silhouette.",
        }[s["Ghost.Visible"]],
        Spectator: "Zuschauer. Fliegt durch Wände, und niemand sieht ihn.",
        Drifter: (s["Drifter.Look"] === "Drifter" ? "Drifter. " : "Zombie. ")
          + (s["Drifter.CanUseItems"] ? "Kann Gegenstände benutzen." : s["Drifter.CanThrow"] ? "Kämpft mit bloßen Händen und wirft Steine." : "Kämpft mit bloßen Händen und öffnet keine Truhe."),
        Exile: s["Exile.CanUseItems"] ? "Verbannter. Spielt normal." : "Verbannter. Ihm sind die Hände gebunden.",
        Ban: "Bann. Kommt nicht auf den Server.",
      })[s.OutOfLives],
      where: (s) => {
        if (s.OutOfLives === "Ban") return "Nirgends, er ist nicht auf dem Server.";
        if (s["Place.At"] === "Zone") return "An eine Zone aus Grundstücken. Er kann sie nicht verlassen.";
        const p = places[s["Place.At"]];
        return s["Place.Radius"] === 0
          ? "Nirgends. Er beginnt " + p.at + " und kann beliebig weit gehen."
          : "Gebunden " + p.with + ". Er kommt nicht weiter als " + count(s["Place.Radius"], "Block", "Blöcke") + ".";
      },
      time: (d, s) => d.kind === "forever" ? (s && s["Ritual.Self"] !== "Disabled" ? "Unbegrenzt. Er wartet auf Hilfe oder sucht selbst einen Riss." : "Unbegrenzt. Er wartet, bis ihn jemand wiederbelebt.")
        : d.kind === "next" ? "Bis " + d.time + " Uhr am nächsten Tag, nach Serverzeit."
        : (d.kind === "h" ? count(d.n, "Stunde", "Stunden") : count(d.n, "Tag", "Tage")) + " Echtzeit.",
      back: (s, forever) => {
        const lives = s["Return.Lives"] === -1 ? "mit allen Startleben" : "mit " + s["Return.Lives"] + " Leben";
        if (forever) return (s["Ritual.Self"] !== "Disabled" ? "Durch ein Ritual oder allein durch einen Riss." : "Nur durch ein Ritual oder einen Admin.") + " Er kehrt " + lives + " zurück.";
        const at = places[s["Return.At"]].at;
        return s["Return.DieAtEnd"]
          ? "Ist die Zeit um, stirbt er, ohne ein Leben zu verlieren, und erscheint " + at + " " + lives + "."
          : "Ist die Zeit um, erscheint er " + at + " " + lives + ".";
      },
      ritual: (s) => {
        const w = s["Ritual.Where"];
        if (w === "Disabled") return "Aus.";
        if (s.OutOfLives === "Ban" && (w === "NearPlayer" || !s["Ritual.CanLiftBan"])) return "Hebt keinen Bann auf.";
        const where = {
          Rift: "An einem temporalen Riss.",
          NearPlayer: { Drifter: "Neben dem Drifter.", Exile: "Neben dem Verbannten." }[s.OutOfLives] || "Neben dem Geist des Spielers.",
          FixedPlace: "An einem Ort, den du festlegst.",
          Anywhere: "Überall.",
        }[w];
        return s.OutOfLives === "Ban" ? where + " Hebt den Bann auf." : where;
      },
    },

    forms: {
      title: "Formen",
      lead: "Die Form ist das, was ein Spieler nach seinem letzten Tod ist. In jeder Form außer dem Bann bleibt er in einem festen Gebiet, und ein weiterer Tod kostet ihn kein Leben.",
      more: "Mehr im Wiki",
      list: [
        { id: "Ghost", name: "Geist", tag: "Standard", wiki: "Ghost",
          text: ["Fliegt und schaut sich um, kann aber nichts berühren und nicht durch Wände gehen. Andere sehen ein <b>Irrlicht</b>. Ein Freund mit einem temporalen Zahnrad in der Hand sieht das <b>Echo</b>, eine Silhouette mit Namen."],
          media: [{ v: "W5", label: "Mit den Augen anderer", caption: "Ein Spieler nimmt ein Zahnrad in die Hand, und das Irrlicht wird zum Echo." },
            { v: "W6", label: "Mit den Augen des Geistes", caption: "Der Geist fliegt, aber die Barriere am Rand seines Ortes hält ihn auf." }] },
        { id: "Drifter", name: "Drifter", wiki: "Drifter",
          text: ["Läuft im Körper eines Drifters durch die Welt, und Drifter halten ihn für einen der ihren. Kämpft mit bloßen Händen und wirft Steine, benutzt aber keine Gegenstände und öffnet keine Truhe."],
          media: [{ v: "D1", caption: "Der Drifter läuft und kriecht beim Schleichen." },
            { v: "D2", label: "Steine", caption: "Wirft eigene Steine; sie verschwinden, wo sie landen." },
            { v: "D3", label: "Unter Driftern", caption: "Funia ist ein Drifter. Echte Drifter gehen neben ihr her und greifen sie nicht an." }] },
        { id: "Exile", name: "Verbannter", wiki: "Exile",
          text: ["Spielt normal, kann seinen Ort aber nicht verlassen, bis die Zeit um ist. So einen Ort kannst du selbst bauen: einen Friedhof, eine Hölle oder einen verfluchten Teil der Welt."],
          media: [{ v: "M4", caption: "Die Barriere am Rand der Verbannung und der Timer oben auf dem Bildschirm." },
            { v: "W9", label: "Tod in der Verbannung", caption: "Nach einem Tod in der Verbannung steht er an Ort und Stelle auf, und der Timer zählt weiter." }] },
        { id: "Spectator", name: "Zuschauer", wiki: "Spectator",
          text: ["Wie ein Geist, fliegt aber durch Wände, und niemand sieht ihn."],
          media: [{ v: "W7", caption: "Der Zuschauer fliegt durch Wände und schaut unter die Erde." }] },
        { id: "Ban", name: "Bann", wiki: "Ban",
          text: ["Der Server trennt ihn und sagt, wann er zurückkommen darf. Das Ritual eines Freundes kann den Bann aufheben. Nur auf Servern."],
          media: [{ v: "M2-ban", caption: "Der Server trennt den Spieler und nennt die Zeit der Rückkehr." },
            { v: "W11", label: "Ein Ritual hebt den Bann auf", caption: "Zwei Spieler sind gebannt. Das Ritual öffnet eine Liste, und ein Freund wählt, wen er zurückholt." }] },
      ],
    },

    rituals: {
      title: "Ritual",
      lead: "Ein lebender Spieler kann einen Freund vorzeitig zurückholen. Er nimmt ein temporales Zahnrad in die Hand, sieht den Geist an und hält die rechte Maustaste. Das Zahnrad verschwindet, und der Freund ist zurück im Spiel.",
      whereTitle: "Wo das Ritual wirkt",
      whereLead: "Das wählst du in den Einstellungen. Klicke, um ein Video zu sehen.",
      places: [
        { id: "NearPlayer", name: "Beim Spieler", text: "Der Freund stellt sich neben den Geist oder den Drifter. So ist es standardmäßig.", video: "W16" },
        { id: "Rift", name: "An einem Riss", text: "Der Freund geht zu einem aktiven temporalen Riss.", video: "W15" },
        { id: "FixedPlace", name: "An einem markierten Ort", text: "Zum Beispiel an einem Altar in der Siedlung. Der Geist kann dann weit weg sein.", video: "W19" },
        { id: "Anywhere", name: "Überall", text: "Der Freund wählt einen Spieler aus einer Liste und benutzt das Zahnrad, wo immer er ist.", video: "W17" },
      ],
      more: "Alles über das Ritual im Wiki",
    },

    install: {
      title: "Installation",
      lead: "Benötigt Vintage Story 1.22 (1.22.0 bis 1.22.7). Drei Schritte:",
      list: [
        { name: "1. Installieren", text: 'Klicke auf der <a href="https://mods.vintagestory.at/show/mod/73648" target="_blank" rel="noopener">Seite der Mod bei ModDB</a> auf <b>1-click install</b> oder lade die Datei in den Ordner <b>Mods</b>. Auf einem Server genügt es, sie in den Ordner <b>Mods</b> des Servers hochzuladen: Spieler bekommen die Mod beim Beitreten von selbst.' },
        { name: "2. Leben begrenzen", text: "Die Mod wirkt nur in einer Welt mit begrenzten Leben. Stell sie beim Erstellen der Welt ein oder gib <code>/worldconfig playerlives 3</code> ein und starte die Welt neu." },
        { name: "3. Im Konfigurator einstellen", text: 'Wähle eine Vorlage und ändere, was du willst. Der <a href="configurator/index.html">Konfigurator</a> gibt dir einen Befehl zum Einfügen im Spiel oder eine Einstellungsdatei. Ohne ihn gilt die Vorlage Ghost.' },
        { name: "Gut zu wissen", text: "Im Einzelspieler funktioniert alles außer dem Bann, und mit der Vorlage DontStarve kommst du allein zurück. Installiere die Mod nicht zusammen mit Temporal Lives: Beide ändern die Leben der Spieler." },
      ],
      more: "Konfigurator öffnen",
    },

    footer: {
      vibe: "Vibe coded: mit Hilfe von KI (Claude) entstanden.",
      tagline: "Temporal Rebirth ist eine Vintage-Story-Mod von Mrucznik. Sie steht in keiner Verbindung zu Anego Studios.",
      links: { moddb: "Mod DB", github: "GitHub", issues: "Fehler melden", wiki: "Wiki", config: "Konfigurator" },
      version: "Diese Seite beschreibt Version 1.0 für Vintage Story 1.22.",
    },
    noscript: "Diese Seite braucht JavaScript. Dieselben Informationen findest du im Wiki der Mod.",
    wikiLink: (page, label) => wiki(page, label),
  };
})();
