// Polish texts of the mod's page. Another language is another file like this one, loaded by index.html
// (see docs/site/site.js). Strings may hold simple HTML (<code>, <b>, <a>); functions build sentences from settings.
(function () {
  const W = "https://github.com/Mrucznik/vs-temporal-rebirth/wiki/";
  const wiki = (page, label) => `<a href="${W}${page}" target="_blank" rel="noopener">${label}</a>`;
  const few = (n, a, b) => {
    const t = n % 10, h = n % 100;
    return Number.isInteger(n) && t >= 2 && t <= 4 && (h < 12 || h > 14) ? a : b;
  };
  // "1 godzina", "2 godziny", "5 godzin", "1,5 godziny": a fraction takes its own form.
  const count = (n, one, two, five, part) =>
    String(n).replace(".", ",") + " " + (!Number.isInteger(n) ? part : n === 1 ? one : few(n, two, five));
  // After "w promieniu": "1 bloku", "24 bloków".
  const blocks = (n) => n + (n === 1 ? " bloku" : " bloków");
  // The place of an afterlife or a return, in the forms the sentences below need.
  const places = {
    Body: { with: "z miejscem śmierci", at: "w miejscu śmierci" },
    Spawn: { with: "z punktem odrodzenia", at: "w punkcie odrodzenia" },
    Fixed: { with: "z miejscem wyznaczonym przez admina", at: "w miejscu wyznaczonym przez admina" },
  };

  (window.TR_SITE ??= {}).pl = {
    name: "Polski",
    meta: {
      title: "Temporal Rebirth – mod do Vintage Story",
      description: "Mod do Vintage Story. Zębatki temporalne dają dodatkowe życia. Po ostatnim gracz na jakiś czas wypada z gry, a potem wraca. Formę, czas i sposób powrotu ustawiasz sam.",
    },
    nav: {
      skip: "Przejdź do treści", home: "Strona główna", config: "Konfigurator", wiki: "Wiki", menu: "Spis treści", language: "Język",
      sections: { rules: "Co ustawiasz", presets: "Presety", how: "Krok po kroku", forms: "Formy", rituals: "Rytuał", install: "Instalacja" },
    },
    hero: {
      kicker: "Mod do Vintage Story 1.22",
      pitch: "Śmierć nie musi być końcem.<br>Powstań z żywych lub <em>nawiedzaj śmiertelników</em>.",
      lead: "Szeroko konfigurowalna modyfikacja zmieniająca to, co dzieje się po ostatniej śmierci, gdy grasz z limitem żyć. Wracasz jako duch, dryfter, trafiasz do zaświatów lub zostajesz wyłączony z serwera. Możesz powrócić z pomocą przyjaciela, który odprawi rytuał. To tylko jedne z wielu opcji!",
      download: "Pobierz z Mod DB", github: "Wydania na GitHubie", config: "Konfigurator", how: "Co możesz ustawić",
      video: "Przyjaciel widzi ognik, bierze zębatkę do ręki i widzi echo. Odprawia rytuał, a gracz wraca do gry.",
      facts: ["Serwer i gra jednoosobowa", "7 gotowych presetów", 'Obsługuje mod <a href="https://mods.vintagestory.at/downed" target="_blank" rel="noopener">Downed</a>'],
    },
    video: { enlarge: "Powiększ film", close: "Zamknij", play: "Odtwórz", soundOn: "Włącz dźwięk", soundOff: "Wyłącz dźwięk", unsupported: "Twoja przeglądarka nie odtworzy tego filmu." },

    rules: {
      title: "Co ustawiasz",
      lead: "Mod to kilka wyborów. Każdy ustawiasz osobno albo bierzesz gotowy preset.",
      list: [
        { icon: "gear", name: "Życia", text: "Ile żyć gracz ma na start i ile daje mu każda zębatka temporalna." },
        { icon: "i-Ghost", name: "Kim jest po ostatniej śmierci", text: "Może być duchem, dryfterem, obserwatorem, trafić do zaświatów lub zostać wyłączony z serwera na jakiś czas." },
        { icon: "i-Exile", name: "Gdzie czeka", text: "Przy miejscu śmierci, w punkcie odrodzenia albo w miejscu, które zbudujesz, np. na cmentarzu." },
        { icon: "i-Timeout", name: "Jak długo", text: "Godzinę, do rana, kilka dni albo bez limitu. Czas może płynąć także wtedy, gdy gracz jest offline, albo tylko wtedy, gdy gra." },
        { icon: "i-Rift", name: "Jak wraca", text: "Sam, gdy minie czas, dzięki rytuałowi przyjaciela albo przez wyrwę temporalną." },
      ],
      config: "Otwórz konfigurator",
      configNote: "Konfigurator działa w przeglądarce. Daje gotowy plik ustawień albo komendę do wklejenia w grze.",
    },

    how: {
      title: "Krok po kroku",
      lead: "Co widzi gracz przy domyślnych ustawieniach. Kliknij krok, żeby zobaczyć film.",
      or: "albo",
      steps: [
        { short: "Życia z zębatek", title: "Zębatki dają życia", video: "M3",
          caption: "Gracz używa zębatki i dostaje życie. Ekran śmierci pokazuje, ile mu zostało.",
          text: "Gracz zaczyna z kilkoma życiami. Każda <b>zębatka temporalna</b>, której użyje, daje następne.",
          more: "Ile żyć na start i ile daje zębatka, ustalasz w konfiguratorze." },
        { short: "Ostatnia śmierć", title: "Ostatnie życie", video: "W4",
          caption: "Ognik ducha oczami innego gracza.",
          text: "Dopóki gracz ma życia, odradza się jak zwykle. Po stracie ostatniego zostaje <b>duchem</b> w miejscu śmierci. Inni widzą tam unoszący się ognik.",
          more: "Wszyscy dostają wiadomość, że stracił ostatnie życie. Ekwipunek zostaje na zwykłych zasadach świata." },
        { short: "Duch", title: "Duch", video: "W6",
          caption: "Duch lata, nie przejdzie przez ścianę i zatrzymuje się na barierze.",
          text: "Duch lata i się rozgląda, ale niczego nie dotknie. Daleko od miejsca śmierci nie odejdzie, bo zatrzyma go <b>bariera</b>.",
          more: "Zamiast ducha możesz wybrać inną formę. Wszystkie są niżej, w części <a href=\"#formy\">Formy</a>." },
        { short: "Czekanie", title: "Czekanie", video: "W14",
          caption: "Ostatnie sekundy licznika. Gdy minie czas, gracz wraca w innym miejscu.",
          text: "Licznik na ekranie pokazuje, ile zostało do powrotu. Domyślnie gracz wraca następnego dnia rano.",
          more: "Czas płynie też wtedy, gdy gracz nie gra. Możesz to wyłączyć." },
        { short: "Rytuał", title: "Rytuał przyjaciela", video: "W16", alt: true,
          caption: "Rytuał obok ducha. Wraca ten, na którego patrzy przyjaciel.",
          text: "Przyjaciel może sprowadzić go wcześniej. Staje przy duchu z zębatką temporalną w ręce i jej używa.",
          more: "Więcej w części <a href=\"#rytualy\">Rytuał</a>." },
        { short: "Powrót", title: "Powrót", video: "W10",
          caption: "Gracz wrócił, a przyjaciółka macha mu na powitanie.",
          text: "Gracz wraca z jednym życiem i znowu może zbierać zębatki.",
          more: "Jako admin możesz przywrócić gracza wcześniej. Komendy są w " + wiki("Commands-and-Permissions", "wiki") + "." },
      ],
    },

    presets: {
      title: "Presety",
      lead: "Nie musisz ustawiać wszystkiego po kolei. Weź preset i zmień w nim, co chcesz. Kliknij preset, żeby zobaczyć, co czeka gracza po ostatniej śmierci.",
      rows: { form: "Forma", where: "Związanie", time: "Czas", back: "Powrót", ritual: "Rytuał" },
      configure: "Otwórz ten preset w konfiguratorze",
      // Presets that work well in single player get a ribbon.
      single: { ids: ["DontStarve"], label: "#single", title: "Dobry na grę jednoosobową" },
      videos: { Ghost: "W4", Rift: "W15", Drifter: "D4", Afterlife: "M5", Timeout: "W11", DontStarve: "M6", Hardcore: "M2-ban" },
      captions: {
        Ghost: "Gracz ginie, a w miejscu śmierci zostaje ognik.", Rift: "Przyjaciel odprawia rytuał przy wyrwie temporalnej.",
        Drifter: "Dryfter wchodzi w wyrwę i wraca do własnego ciała, słabszy o 2 zdrowia.", Afterlife: "Wygnaniec gra normalnie w wyznaczonym miejscu, dopóki nie minie czas.",
        Timeout: "Rytuał przy wyrwie zdejmuje bana.", DontStarve: "Duch zawisa w wyrwie i wraca sam, trochę słabszy.", Hardcore: "Po ostatniej śmierci serwer rozłącza gracza.",
      },
      // Sentences from the preset's values (schema.js). s = all settings after the preset.
      form: (s) => ({
        Ghost: {
          Nobody: "Duch. Nikt go nie widzi.",
          Wisp: "Duch. Inni widzą ognik.",
          WispAndEcho: "Duch. Inni widzą ognik, a przyjaciel z zębatką w ręce widzi jego sylwetkę.",
        }[s["Ghost.Visible"]],
        Spectator: "Obserwator. Przelatuje przez ściany i nikt go nie widzi.",
        Drifter: (s["Drifter.Look"] === "Drifter" ? "Dryfter. " : "Zombie. ")
          + (s["Drifter.CanUseItems"] ? "Może używać przedmiotów." : s["Drifter.CanThrow"] ? "Walczy gołymi rękami i rzuca kamieniami." : "Walczy gołymi rękami i nie otworzy skrzyni."),
        Exile: s["Exile.CanUseItems"] ? "Wygnaniec. Gra normalnie." : "Wygnaniec. Ma związane ręce.",
        Ban: "Ban. Nie wejdzie na serwer.",
      })[s.OutOfLives],
      where: (s) => {
        if (s.OutOfLives === "Ban") return "Brak, jest poza serwerem.";
        if (s["Place.At"] === "Zone") return "Ze strefą z zajętych terenów. Nie wyjdzie poza nią.";
        const p = places[s["Place.At"]];
        return s["Place.Radius"] === 0
          ? "Brak. Zaczyna " + p.at + " i może odejść dowolnie daleko."
          : "Związany " + p.with + ". Nie odejdzie dalej niż na " + count(s["Place.Radius"], "blok", "bloki", "bloków", "bloku") + ".";
      },
      time: (d, s) => d.kind === "forever" ? (s && s["Ritual.Self"] !== "Disabled" ? "Bez limitu. Czeka na pomoc albo sam szuka wyrwy." : "Bez limitu. Czeka, aż ktoś go wskrzesi.")
        : d.kind === "next" ? "Do " + d.time + " następnego dnia, według czasu serwera."
        : (d.kind === "h" ? count(d.n, "godzina", "godziny", "godzin", "godziny") : count(d.n, "dzień", "dni", "dni", "dnia")) + " czasu rzeczywistego.",
      back: (s, forever) => {
        const lives = s["Return.Lives"] === -1 ? "z pełną pulą żyć" : s["Return.Lives"] === 1 ? "z jednym życiem" : "z " + s["Return.Lives"] + " życiami";
        if (forever) return (s["Ritual.Self"] !== "Disabled" ? "Przez rytuał albo sam przez wyrwę." : "Tylko przez rytuał albo admina.") + " Wraca " + lives + ".";
        const at = places[s["Return.At"]].at;
        return s["Return.DieAtEnd"]
          ? "Gdy minie czas, ginie bez utraty życia i pojawia się " + at + " " + lives + "."
          : "Gdy minie czas, pojawia się " + at + " " + lives + ".";
      },
      ritual: (s) => {
        const w = s["Ritual.Where"];
        if (w === "Disabled") return "Wyłączony.";
        if (s.OutOfLives === "Ban" && (w === "NearPlayer" || !s["Ritual.CanLiftBan"])) return "Nie zdejmuje bana.";
        const where = {
          Rift: "Przy wyrwie temporalnej.",
          NearPlayer: { Drifter: "Przy dryfterze.", Exile: "Przy wygnańcu." }[s.OutOfLives] || "Przy duchu gracza.",
          FixedPlace: "W miejscu, które wskażesz.",
          Anywhere: "Wszędzie.",
        }[w];
        return s.OutOfLives === "Ban" ? where + " Zdejmuje bana." : where;
      },
    },

    forms: {
      title: "Formy",
      lead: "Forma to to, kim gracz jest po ostatniej śmierci. W każdej oprócz bana zostaje w wyznaczonym obszarze, a kolejna śmierć nie zabiera mu życia.",
      more: "Więcej w wiki",
      list: [
        { id: "Ghost", name: "Duch", tag: "domyślna", wiki: "Ghost",
          text: ["Lata i się rozgląda, ale niczego nie dotknie i nie przejdzie przez ścianę. Inni widzą <b>ognik</b>. Przyjaciel z zębatką temporalną w ręce widzi <b>echo</b>, czyli sylwetkę z nickiem."],
          media: [{ v: "W5", label: "Oczami innych", caption: "Gracz bierze zębatkę do ręki i ognik zmienia się w echo." },
            { v: "W6", label: "Oczami ducha", caption: "Duch lata, ale zatrzymuje go bariera na granicy jego miejsca." }] },
        { id: "Drifter", name: "Dryfter", wiki: "Drifter",
          text: ["Chodzi po świecie w ciele dryftera, a dryftery biorą go za swojego. Walczy gołymi rękami i rzuca kamieniami, ale nie użyje przedmiotów i nie otworzy skrzyni."],
          media: [{ v: "D1", caption: "Dryfter chodzi, a skradając się, czołga się." },
            { v: "D2", label: "Kamienie", caption: "Rzuca własnymi kamieniami; znikają tam, gdzie spadną." },
            { v: "D3", label: "Wśród dryfterów", caption: "Funia jest dryfterem. Prawdziwe dryftery chodzą obok niej i jej nie atakują." }] },
        { id: "Exile", name: "Wygnaniec", wiki: "Exile",
          text: ["Gra normalnie, ale nie wyjdzie ze swojego miejsca, dopóki nie minie czas. Takie miejsce możesz zbudować sam: cmentarz, piekło albo nawiedzoną część świata."],
          media: [{ v: "M4", caption: "Bariera na granicy wygnania i licznik u góry ekranu." },
            { v: "W9", label: "Śmierć na wygnaniu", caption: "Po śmierci na wygnaniu wstaje na miejscu, a licznik odlicza dalej." }] },
        { id: "Spectator", name: "Obserwator", wiki: "Spectator",
          text: ["Jak duch, tylko przelatuje przez ściany i nikt go nie widzi."],
          media: [{ v: "W7", caption: "Obserwator przelatuje przez ściany i zagląda pod ziemię." }] },
        { id: "Ban", name: "Ban", wiki: "Ban",
          text: ["Serwer go rozłącza i mówi, kiedy może wrócić. Rytuał przyjaciela może zdjąć bana. Tylko na serwerze."],
          media: [{ v: "M2-ban", caption: "Serwer rozłącza gracza i podaje czas powrotu." },
            { v: "W11", label: "Rytuał zdejmuje bana", caption: "Dwóch graczy ma bana. Rytuał otwiera listę, a przyjaciel wybiera, kogo przywrócić." }] },
      ],
    },

    rituals: {
      title: "Rytuał",
      lead: "Żywy gracz może sprowadzić przyjaciela przed czasem. Bierze zębatkę temporalną do ręki, patrzy na ducha i przytrzymuje prawy przycisk myszy. Zębatka znika, a przyjaciel wraca do gry.",
      whereTitle: "Gdzie działa rytuał",
      whereLead: "To wybierasz w ustawieniach. Kliknij, żeby zobaczyć film.",
      places: [
        { id: "NearPlayer", name: "Przy graczu", text: "Przyjaciel staje obok ducha albo dryftera. Tak jest domyślnie.", video: "W16" },
        { id: "Rift", name: "Przy wyrwie", text: "Przyjaciel idzie do aktywnej wyrwy temporalnej.", video: "W15" },
        { id: "FixedPlace", name: "W wyznaczonym miejscu", text: "Na przykład przy ołtarzu w osadzie. Duch może być wtedy daleko.", video: "W19" },
        { id: "Anywhere", name: "Wszędzie", text: "Przyjaciel wybiera gracza z listy i używa zębatki, gdziekolwiek jest.", video: "W17" },
      ],
      more: "Wszystko o rytuale w wiki",
    },

    install: {
      title: "Instalacja",
      lead: "Wymaga Vintage Story 1.22 (od 1.22.0 do 1.22.7). Trzy kroki:",
      list: [
        { name: "1. Zainstaluj", text: 'Na <a href="https://mods.vintagestory.at/show/mod/73648" target="_blank" rel="noopener">stronie moda w ModDB</a> kliknij <b>1-click install</b> albo pobierz plik do folderu <b>Mods</b>. Na serwerze wystarczy wgrać go do folderu <b>Mods</b> serwera: gracze dostaną mod sami przy wejściu.' },
        { name: "2. Włącz limit żyć", text: "Mod działa tylko w świecie z ograniczoną liczbą żyć. Ustaw ją przy tworzeniu świata albo wpisz <code>/worldconfig playerlives 3</code> i uruchom świat ponownie." },
        { name: "3. Ustaw w konfiguratorze", text: 'Wybierz preset i zmień w nim, co chcesz. <a href="configurator/index.html">Konfigurator</a> da ci komendę do wklejenia w grze albo plik ustawień. Bez tego działa preset Ghost.' },
        { name: "Warto wiedzieć", text: "W grze jednoosobowej działa wszystko oprócz bana, a wrócić samemu pozwala preset DontStarve. Nie instaluj moda razem z Temporal Lives: oba zmieniają życia graczy." },
      ],
      more: "Otwórz konfigurator",
    },

    footer: {
      vibe: "Vibe coded: mod powstał z pomocą AI (Claude).",
      tagline: "Temporal Rebirth to mod Mrucznika do Vintage Story. Nie jest powiązany z Anego Studios.",
      links: { moddb: "Mod DB", github: "GitHub", issues: "Zgłoś błąd", wiki: "Wiki", config: "Konfigurator" },
      version: "Strona opisuje wersję 1.0 dla Vintage Story 1.22.",
    },
    noscript: "Ta strona wymaga JavaScriptu. Te same informacje znajdziesz w wiki moda.",
    wikiLink: (page, label) => wiki(page, label),
  };
})();
