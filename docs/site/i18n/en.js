// English texts of the mod's page, the same keys as pl.js (the source). The default for browsers in other languages.
(function () {
  const W = "https://github.com/Mrucznik/vs-temporal-rebirth/wiki/";
  const wiki = (page, label) => `<a href="${W}${page}" target="_blank" rel="noopener">${label}</a>`;
  // "1 hour", "2 hours", "1.5 hours".
  const count = (n, one, many) => n + " " + (n === 1 ? one : many);
  // The place of an afterlife or a return, in the forms the sentences below need.
  const places = {
    Body: { with: "to where they died", at: "where they died" },
    Spawn: { with: "to their spawn point", at: "at their spawn point" },
    Fixed: { with: "to a place set by the admin", at: "at a place set by the admin" },
  };

  (window.TR_SITE ??= {}).en = {
    name: "English",
    meta: {
      title: "Temporal Rebirth – a Vintage Story mod",
      description: "A Vintage Story mod. Temporal gears give extra lives. After the last one a player is out of the game for a while, then comes back. You set the form, the time and the way back.",
    },
    nav: {
      skip: "Skip to content", home: "Home", config: "Configurator", wiki: "Wiki", menu: "Contents", language: "Language",
      sections: { rules: "What you set", presets: "Presets", how: "Step by step", forms: "Forms", rituals: "Ritual", install: "Installation" },
    },
    hero: {
      kicker: "A mod for Vintage Story 1.22",
      pitch: "Death doesn't have to be the end.<br>Rise again or <em>haunt the living</em>.",
      lead: "A highly configurable mod that changes what happens after your last death when you play with limited lives. You come back as a ghost or a drifter, end up in the afterlife or are shut out of the server. A friend can bring you back with a ritual. These are just a few of the many options!",
      download: "Download from Mod DB", github: "Releases on GitHub", config: "Configurator", how: "What you can set",
      video: "A friend sees a wisp, takes a gear in hand and sees the echo. They perform the ritual and the player is back in the game.",
      facts: ["Server and single player", "7 ready presets", 'Works with the <a href="https://mods.vintagestory.at/downed" target="_blank" rel="noopener">Downed</a> mod'],
    },
    video: { enlarge: "Enlarge video", close: "Close", play: "Play", soundOn: "Turn the sound on", soundOff: "Turn the sound off", unsupported: "Your browser cannot play this video." },

    rules: {
      title: "What you set",
      lead: "The mod is a few choices. Set each one yourself or take a ready preset.",
      list: [
        { icon: "gear", name: "Lives", text: "How many lives a player starts with and how many each temporal gear gives." },
        { icon: "i-Ghost", name: "What they become after the last death", text: "A ghost, a drifter or a spectator, sent to the afterlife or shut out of the server for a while." },
        { icon: "i-Exile", name: "Where they wait", text: "Where they died, at their spawn point or in a place you build, such as a graveyard." },
        { icon: "i-Timeout", name: "How long", text: "An hour, until morning, a few days or with no limit. Time can pass while the player is offline too, or only while they play." },
        { icon: "i-Rift", name: "How they come back", text: "On their own when the time is up, through a friend's ritual or through a temporal rift." },
      ],
      config: "Open the configurator",
      configNote: "The configurator runs in the browser. It gives you a ready settings file or a command to paste into the game.",
    },

    how: {
      title: "Step by step",
      lead: "What a player sees with the default settings. Click a step to see a video.",
      or: "or",
      steps: [
        { short: "Lives from gears", title: "Gears give lives", video: "M3",
          caption: "A player uses a gear and gets a life. The death screen shows how many are left.",
          text: "A player starts with a few lives. Each <b>temporal gear</b> they use gives one more.",
          more: "How many lives to start with and how many a gear gives, you set in the configurator." },
        { short: "Last death", title: "The last life", video: "W4",
          caption: "A ghost's wisp, as another player sees it.",
          text: "While a player has lives, they respawn as usual. After losing the last one they become a <b>ghost</b> where they died. Others see a floating wisp there.",
          more: "Everyone gets a message that they lost their last life. The inventory follows the world's usual rules." },
        { short: "Ghost", title: "Ghost", video: "W6",
          caption: "A ghost flies, cannot pass through a wall and stops at the barrier.",
          text: "A ghost flies and looks around, but cannot touch anything. It cannot go far from where it died: the <b>barrier</b> stops it.",
          more: "Instead of a ghost you can pick another form. They are all below, in <a href=\"#formy\">Forms</a>." },
        { short: "Waiting", title: "Waiting", video: "W14",
          caption: "The last seconds of the timer. When the time is up, the player comes back somewhere else.",
          text: "A timer on the screen shows how long until they come back. By default the player comes back the next morning.",
          more: "Time also passes while the player is not playing. You can turn that off." },
        { short: "Ritual", title: "A friend's ritual", video: "W16", alt: true,
          caption: "A ritual next to a ghost. The one the friend looks at comes back.",
          text: "A friend can bring them back earlier. They stand next to the ghost with a temporal gear in hand and use it.",
          more: "More in <a href=\"#rytualy\">Ritual</a>." },
        { short: "Back", title: "Back", video: "W10",
          caption: "The player is back and a friend waves hello.",
          text: "The player comes back with one life and can collect gears again.",
          more: "As an admin you can bring a player back earlier. The commands are in the " + wiki("Commands-and-Permissions", "wiki") + "." },
      ],
    },

    presets: {
      title: "Presets",
      lead: "You don't have to set everything one by one. Take a preset and change what you like. Click a preset to see what awaits a player after their last death.",
      rows: { form: "Form", where: "Tether", time: "Time", back: "Return", ritual: "Ritual" },
      configure: "Open this preset in the configurator",
      // Presets that work well in single player get a ribbon.
      single: { ids: ["DontStarve"], label: "#single", title: "Good for single player" },
      videos: { Ghost: "W4", Rift: "W15", Drifter: "D4", Afterlife: "M5", Timeout: "W11", DontStarve: "M6", Hardcore: "M2-ban" },
      captions: {
        Ghost: "A player dies and a wisp stays where they died.", Rift: "A friend performs a ritual at a temporal rift.",
        Drifter: "A drifter walks into a rift and comes back in their own body, 2 health weaker.", Afterlife: "An exile plays as usual in a set place until the time is up.",
        Timeout: "A ritual at a rift lifts a ban.", DontStarve: "A ghost hangs in a rift and comes back alone, a little weaker.", Hardcore: "After the last death the server disconnects the player.",
      },
      // Sentences from the preset's values (schema.js). s = all settings after the preset.
      form: (s) => ({
        Ghost: {
          Nobody: "Ghost. Nobody sees them.",
          Wisp: "Ghost. Others see a wisp.",
          WispAndEcho: "Ghost. Others see a wisp, and a friend with a gear in hand sees their silhouette.",
        }[s["Ghost.Visible"]],
        Spectator: "Spectator. Flies through walls and nobody sees them.",
        Drifter: (s["Drifter.Look"] === "Drifter" ? "Drifter. " : "Zombie. ")
          + (s["Drifter.CanUseItems"] ? "Can use items." : s["Drifter.CanThrow"] ? "Fights bare-handed and throws stones." : "Fights bare-handed and cannot open a chest."),
        Exile: s["Exile.CanUseItems"] ? "Exile. Plays as usual." : "Exile. Their hands are tied.",
        Ban: "Ban. Cannot join the server.",
      })[s.OutOfLives],
      where: (s) => {
        if (s.OutOfLives === "Ban") return "Nothing, they are off the server.";
        if (s["Place.At"] === "Zone") return "To a zone made of land claims. They cannot leave it.";
        const p = places[s["Place.At"]];
        return s["Place.Radius"] === 0
          ? "Nothing. They start " + p.at + " and can go as far as they like."
          : "Bound " + p.with + ". They cannot go further than " + count(s["Place.Radius"], "block", "blocks") + ".";
      },
      time: (d, s) => d.kind === "forever" ? (s && s["Ritual.Self"] !== "Disabled" ? "No limit. They wait for help or find a rift themselves." : "No limit. They wait until someone brings them back.")
        : d.kind === "next" ? "Until " + d.time + " the next day, server time."
        : (d.kind === "h" ? count(d.n, "hour", "hours") : count(d.n, "day", "days")) + " of real time.",
      back: (s, forever) => {
        const lives = s["Return.Lives"] === -1 ? "with all starting lives" : s["Return.Lives"] === 1 ? "with one life" : "with " + s["Return.Lives"] + " lives";
        if (forever) return (s["Ritual.Self"] !== "Disabled" ? "Through a ritual or alone through a rift." : "Only through a ritual or an admin.") + " They come back " + lives + ".";
        const at = places[s["Return.At"]].at;
        return s["Return.DieAtEnd"]
          ? "When the time is up, they die without losing a life and appear " + at + " " + lives + "."
          : "When the time is up, they appear " + at + " " + lives + ".";
      },
      ritual: (s) => {
        const w = s["Ritual.Where"];
        if (w === "Disabled") return "Off.";
        if (s.OutOfLives === "Ban" && (w === "NearPlayer" || !s["Ritual.CanLiftBan"])) return "Does not lift a ban.";
        const where = {
          Rift: "At a temporal rift.",
          NearPlayer: { Drifter: "Next to the drifter.", Exile: "Next to the exile." }[s.OutOfLives] || "Next to the player's ghost.",
          FixedPlace: "At a place you choose.",
          Anywhere: "Anywhere.",
        }[w];
        return s.OutOfLives === "Ban" ? where + " Lifts the ban." : where;
      },
    },

    forms: {
      title: "Forms",
      lead: "The form is what a player becomes after their last death. In every form but the ban they stay within a set area, and dying again costs them no life.",
      more: "More in the wiki",
      list: [
        { id: "Ghost", name: "Ghost", tag: "default", wiki: "Ghost",
          text: ["Flies and looks around, but cannot touch anything or pass through a wall. Others see a <b>wisp</b>. A friend with a temporal gear in hand sees the <b>echo</b>: a silhouette with the player's name."],
          media: [{ v: "W5", label: "Through others' eyes", caption: "A player takes a gear in hand and the wisp turns into an echo." },
            { v: "W6", label: "Through the ghost's eyes", caption: "The ghost flies, but the barrier at the edge of its place stops it." }] },
        { id: "Drifter", name: "Drifter", wiki: "Drifter",
          text: ["Walks the world in a drifter's body, and drifters take them for one of their own. Fights bare-handed and throws stones, but cannot use items or open a chest."],
          media: [{ v: "D1", caption: "The drifter walks, and crawls when sneaking." },
            { v: "D2", label: "Stones", caption: "Throws stones of its own; they vanish where they land." },
            { v: "D3", label: "Among drifters", caption: "Funia is a drifter. Real drifters walk next to her and don't attack." }] },
        { id: "Exile", name: "Exile", wiki: "Exile",
          text: ["Plays as usual, but cannot leave their place until the time is up. You can build such a place yourself: a graveyard, a hell or a haunted part of the world."],
          media: [{ v: "M4", caption: "The barrier at the edge of the exile and the timer at the top of the screen." },
            { v: "W9", label: "Death in exile", caption: "After dying in exile they rise on the spot and the timer keeps counting." }] },
        { id: "Spectator", name: "Spectator", wiki: "Spectator",
          text: ["Like a ghost, but flies through walls and nobody sees them."],
          media: [{ v: "W7", caption: "The spectator flies through walls and looks underground." }] },
        { id: "Ban", name: "Ban", wiki: "Ban",
          text: ["The server disconnects them and says when they may come back. A friend's ritual can lift the ban. Server only."],
          media: [{ v: "M2-ban", caption: "The server disconnects the player and says when they may come back." },
            { v: "W11", label: "A ritual lifts a ban", caption: "Two players are banned. The ritual opens a list and a friend picks whom to bring back." }] },
      ],
    },

    rituals: {
      title: "Ritual",
      lead: "A living player can bring a friend back early. They take a temporal gear in hand, look at the ghost and hold the right mouse button. The gear is gone and the friend is back in the game.",
      whereTitle: "Where the ritual works",
      whereLead: "You choose this in the settings. Click to see a video.",
      places: [
        { id: "NearPlayer", name: "Next to the player", text: "The friend stands next to the ghost or the drifter. This is the default.", video: "W16" },
        { id: "Rift", name: "At a rift", text: "The friend goes to an active temporal rift.", video: "W15" },
        { id: "FixedPlace", name: "At a set place", text: "For example at an altar in the settlement. The ghost can then be far away.", video: "W19" },
        { id: "Anywhere", name: "Anywhere", text: "The friend picks a player from a list and uses the gear wherever they are.", video: "W17" },
      ],
      more: "All about the ritual in the wiki",
    },

    install: {
      title: "Installation",
      lead: "Needs Vintage Story 1.22 (1.22.0 to 1.22.7). Three steps:",
      list: [
        { name: "1. Install", text: 'On the <a href="https://mods.vintagestory.at/show/mod/73648" target="_blank" rel="noopener">mod\'s ModDB page</a> click <b>1-click install</b> or download the file into the <b>Mods</b> folder. On a server, upload it to the server\'s <b>Mods</b> folder: players get the mod on their own when they join.' },
        { name: "2. Limit lives", text: "The mod works only in a world with limited lives. Set them when creating the world, or type <code>/worldconfig playerlives 3</code> and restart the world." },
        { name: "3. Set it up in the configurator", text: 'Pick a preset and change what you like. The <a href="configurator/index.html">configurator</a> gives you a command to paste into the game or a settings file. Without it the Ghost preset is used.' },
        { name: "Good to know", text: "In single player everything works except the ban, and the DontStarve preset lets you come back alone. Don't install the mod together with Temporal Lives: both change players' lives." },
      ],
      more: "Open the configurator",
    },

    footer: {
      vibe: "Vibe coded: made with the help of AI (Claude).",
      tagline: "Temporal Rebirth is a Vintage Story mod by Mrucznik. It is not affiliated with Anego Studios.",
      links: { moddb: "Mod DB", github: "GitHub", issues: "Report a bug", wiki: "Wiki", config: "Configurator" },
      version: "This page describes version 1.0 for Vintage Story 1.22.",
    },
    noscript: "This page needs JavaScript. You will find the same information in the mod's wiki.",
    wikiLink: (page, label) => wiki(page, label),
  };
})();
