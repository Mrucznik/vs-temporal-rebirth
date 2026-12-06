// English texts of the mod's page, the same shape as pl.js. Strings may hold simple HTML (<code>, <b>, <a>); functions
// build sentences from settings.
(function () {
  const W = "https://github.com/Mrucznik/vs-temporal-rebirth/wiki/";
  const wiki = (page, label) => `<a href="${W}${page}" target="_blank" rel="noopener">${label}</a>`;
  // "1 hour", "2 hours", "0.5 hours".
  const count = (n, one, many) => n + " " + (n === 1 ? one : many);
  const blocks = (n) => count(n, "block", "blocks");
  // The place of an afterlife or a return, in the forms the sentences below need.
  const places = {
    Body: { from: "the place of death", at: "at the place of death" },
    Spawn: { from: "your spawn point", at: "at your spawn point" },
    Fixed: { from: "a place set by the admin", at: "at a place set by the admin" },
  };

  (window.TR_SITE ??= {}).en = {
    name: "English",
    meta: {
      title: "Temporal Rebirth – a Vintage Story mod",
      description: "A Vintage Story mod. Temporal gears give extra lives, and after losing the last one you can come back.",
    },
    nav: {
      skip: "Skip to content", home: "Home", config: "Configurator", wiki: "Wiki", menu: "Contents", language: "Language",
      sections: { how: "How it works", presets: "Presets", forms: "Forms", rituals: "Rituals", faq: "Questions" },
    },
    hero: {
      kicker: "A mod for Vintage Story 1.22.7",
      pitch: "A temporal gear is an extra life.<br>After your last death you can <em>come back</em>.",
      lead: "Vintage Story lets a world limit lives. Whoever loses the last one usually stops playing in that world. With this mod, temporal gears give extra lives. After your last death you spend some time as a ghost, a drifter or an exile, depending on the server. You come back when the time is up or when a friend performs a ritual.",
      download: "Download from Mod DB", github: "Releases on GitHub", config: "Configurator", how: "How it works",
      video: "A friend sees a wisp, takes a gear in hand and sees the echo. They perform the ritual and the player is back.",
      facts: ["7 ready presets", "Works with the Downed mod"],
    },
    video: { enlarge: "Enlarge video", close: "Close", play: "Play", unsupported: "Your browser cannot play this video." },

    how: {
      title: "How it works",
      lead: "Click a step to see a video. This describes the default settings. Your server may differ in the details.",
      or: "or",
      steps: [
        { short: "Lives from gears", title: "Gears give lives", video: "M3",
          caption: "A player uses a gear and gets a life. The death screen shows how many are left.",
          text: "You start with as many lives as the server set. Each <b>temporal gear</b> gives one more. Take it in hand and hold the right mouse button on a block for 3.5 seconds. The gear is used up, your spawn point moves there, and you get a life.",
          more: "The death screen and the <code>/rebirth lives</code> command show your lives. The server decides how many lives a gear gives and can limit lives from gears." },
        { short: "Last death", title: "You lose your last life", video: "W4",
          caption: "A ghost's wisp, as another player sees it.",
          text: "While you have lives, you respawn as usual. After the last one you do not respawn. By default you become a <b>ghost</b>, and others see a floating wisp where you died.",
          more: "Everyone on the server gets a message that you lost your last life. What happens to your inventory follows the world's usual rules." },
        { short: "Ghost, drifter…", title: "You become a ghost", video: "W6",
          caption: "A ghost flies, cannot pass through walls and stops at the barrier.",
          text: "As a ghost you fly and look around, but you cannot touch anything or pass through walls. By default you can go at most 24 blocks from where you died. The <b>barrier</b> stops you there. From afar it is almost invisible; up close it is a rusty wall with turning gears.",
          more: "Instead of a ghost, the server can make you a spectator, a drifter, an exile, or ban you for a while. All forms are described below in <a href=\"#formy\">Forms</a>." },
        { short: "Waiting", title: "You wait for the time to pass", video: "W14",
          caption: "The last seconds of the timer.",
          text: "A timer at the top of the screen shows how long is left. By default you come back the next day at 06:00 server time. It counts real time, so it runs even while you are not playing.",
          more: "If you die again meanwhile, nothing changes. You lose no life, and the wait gets neither shorter nor longer." },
        { short: "Ritual", title: "A friend performs a ritual", video: "W16", alt: true,
          caption: "A ritual next to a ghost. The one looked at comes back.",
          text: "A living friend can bring you back earlier. They stand next to your ghost, take a temporal gear in hand, look at you and hold the right mouse button for 3.5 seconds. The gear is used up and you rise where your ghost is.",
          more: "While your friend holds a gear, they see your <b>echo</b> instead of the wisp: a rippling silhouette with your name. That way they know who they are bringing back. More in <a href=\"#rytualy\">Rituals</a>." },
        { short: "Back", title: "You are back in the game", video: "W10",
          caption: "The timer reaches zero and the player comes back.",
          text: "You come back with one life, by default at your spawn point. Everyone on the server gets a message that you are back. You can collect lives from gears again.",
          more: "If the time ran out while you were offline, you come back as soon as you join. An admin can bring you back earlier with <code>/rebirth revive</code>." },
      ],
    },

    presets: {
      title: "Presets",
      lead: "The server owner picks one of the ready presets or sets everything up in the configurator. Click a preset to see what awaits a player after their last death.",
      rows: { form: "Form", where: "Place", time: "Time", back: "Return", ritual: "Ritual" },
      configure: "Open this preset in the configurator",
      videos: { Ghost: "W4", Rift: "W15", Drifter: "M2-zombie", Exile: "M2-exile", Timeout: "W11", DontStarve: "W15", Hardcore: "M2-ban" },
      captions: {
        Ghost: "A player dies and a wisp stays where they died.", Rift: "A friend performs a ritual at a temporal rift.",
        Drifter: "A drifter throws stones and crawls when sneaking.", Exile: "In exile you play as usual, but far from your base and for a set time.",
        Timeout: "A ritual at a rift lifts a ban.", DontStarve: "At a rift a ghost comes back alone or with a living player's help, paying with health.", Hardcore: "After the last death the server disconnects the player.",
      },
      // Sentences from the preset's values (schema.js). s = all settings after the preset.
      form: (s) => ({
        Ghost: {
          Nobody: "Ghost. Nobody sees you.",
          Wisp: "Ghost. Others see a wisp.",
          WispAndEcho: "Ghost. Others see a wisp; a player with a gear in hand sees your echo.",
        }[s["Ghost.Visible"]],
        Spectator: "Spectator. You fly through walls and nobody sees you.",
        Zombie: (s["Zombie.Look"] === "Drifter" ? "Drifter. " : "Zombie. ")
          + (s["Zombie.CanUseItems"] ? "You can use items." : s["Zombie.CanThrow"] ? "You fight bare-handed and throw stones." : "You fight bare-handed and cannot open a chest."),
        Player: s["Exile.CanUseItems"] ? "Exile. You play as usual." : "Exile. Your hands are tied.",
        Ban: "Ban. You cannot join the server.",
      })[s.OutOfLives],
      where: (s) => {
        if (s.OutOfLives === "Ban") return "Off the server.";
        if (s["Place.At"] === "Zone") return "In a zone made of land claims.";
        const p = places[s["Place.At"]];
        return s["Place.Radius"] === 0
          ? "You start " + p.at + ". You can go as far as you like."
          : "Within " + blocks(s["Place.Radius"]) + " of " + p.from + ".";
      },
      time: (d, s) => d.kind === "forever" ? (s && s["Ritual.SelfAtRift"] ? "No limit. You wait for help or find a rift yourself." : "No limit. You wait until someone brings you back.")
        : d.kind === "next" ? "Until " + d.time + " the next day, server time."
        : (d.kind === "h" ? (d.n < 1 ? count(Math.round(d.n * 60), "minute", "minutes") : count(d.n, "hour", "hours")) : count(d.n, "day", "days")) + " of real time.",
      back: (s, forever) => {
        const lives = s["Return.Lives"] === -1 ? "with all starting lives" : s["Return.Lives"] === 1 ? "with one life" : "with " + s["Return.Lives"] + " lives";
        if (forever) return (s["Ritual.SelfAtRift"] ? "By a ritual, an admin, or alone at a rift." : "Only by a ritual or an admin.") + " You come back " + lives + ".";
        const at = places[s["Return.At"]].at;
        return s["Return.DieAtEnd"]
          ? "When the time is up you die, but that death costs no life. Then you appear " + at + " " + lives + "."
          : "When the time is up you appear " + at + " " + lives + ".";
      },
      ritual: (s) => {
        const w = s["Ritual.Where"];
        if (w === "Disabled") return "Off. Nobody can bring you back.";
        const ban = s.OutOfLives === "Ban";
        if (ban && (w === "NearPlayer" || !s["Ritual.CanLiftBan"])) return "Does not lift a ban.";
        const where = {
          Rift: "Works at an active temporal rift.",
          NearPlayer: "A friend has to stand next to you, and you have to be online.",
          FixedPlace: "Works at a place set by the admin.",
          Anywhere: "Works anywhere once a friend picks you with <code>/rebirth target</code>.",
        }[w];
        const at = ban ? "The ban is lifted and you come back the next time you join." : {
          Caster: "You appear next to the friend who performed it.",
          InPlace: "You rise where you are.",
          Body: "You appear at the place of death.",
          Spawn: "You appear at your spawn point.",
        }[s["Ritual.ReviveAt"]];
        const cost = s["Ritual.HealthCost"];
        const bars = cost === 1 ? "1 bar" : cost + " bars";
        const hand = cost > 0 ? " At a rift a living player can call you back without a gear, but you lose " + bars + " of health for good; a gear offered to the rift gives them back." : "";
        const alone = s["Ritual.SelfAtRift"] ? (cost > 0 ? " You can also go into the rift yourself and come back, at the same price." : " You can also go into the rift yourself and come back.") : "";
        return where + " " + at + hand + alone;
      },
    },

    forms: {
      title: "Forms",
      lead: "After your last death you take one of these forms. The server chooses it. In every form but the ban you cannot leave the set area, and another death costs no life and does not shorten the wait.",
      more: "More in the wiki",
      list: [
        { id: "Ghost", name: "Ghost", tag: "default", wiki: "Ghost",
          text: ["You fly and look around, but you cannot touch anything or pass through walls. The barrier keeps you from going too far.",
            "Others see a <b>wisp</b> there: a small dark light with embers inside. It does not show whose ghost it is. A player holding a temporal gear sees your <b>echo</b> instead: your silhouette with your name. That way they know whom to bring back."],
          media: [{ v: "W5", label: "As others see it", caption: "A player takes a gear in hand and the wisp turns into an echo." },
            { v: "W6", label: "As the ghost sees it", caption: "A ghost flies, cannot pass through walls and stops at the barrier." }] },
        { id: "Spectator", name: "Spectator", wiki: "Spectator",
          text: ["Like a ghost, but you fly through walls. You cannot touch anything or go too far.",
            "Nobody sees you. The <code>/rebirth ghosts</code> command lists the players waiting to come back."],
          media: [{ v: "W7", caption: "A spectator flies through walls." }] },
        { id: "Zombie", name: "Drifter or zombie", wiki: "Zombie",
          text: ["You walk the world and can fight, but by default only bare-handed. You cannot use items, build, pick anything up, or open chests and doors. An admin can lift each of these limits.",
            "By default you look like a drifter, and when sneaking you crawl like one. Hold the right button with an empty hand to throw a stone. Drifters take you for one of their own, and you see the world as at zero temporal stability, but it does you no harm. An admin can choose a tinted body with a faint glow instead of the drifter.",
            "If you die, you rise again in the same form and nothing can hurt you for 5 seconds."],
          media: [{ v: "W8", caption: "A zombie tries to open a chest and cannot." }] },
        { id: "Exile", name: "Exile", wiki: "Exile",
          text: ["You play as usual, but at a place set by the admin, usually far from your base. The barrier does not let you out until the time is up. An admin can add a zombie's limits, such as no building or no items.",
            "In the Exile preset, exile lasts 24 hours. At the end you die, but that death costs no life. Then you appear at your spawn point with all starting lives."],
          media: [{ v: "M4", caption: "The barrier at the edge of exile and the timer at the top of the screen." },
            { v: "W9", label: "Death in exile", caption: "After a death in exile you rise on the spot and the timer keeps running." }] },
        { id: "Ban", name: "Ban", wiki: "Ban",
          text: ["Shortly after you die, the server disconnects you and tells you when you can come back. Until then you cannot join.",
            "On some servers a friend can lift the ban with a ritual, even while you are offline. You come back the next time you join."],
          media: [{ v: "M2-ban", caption: "The server disconnects the player and gives the time to come back." },
            { v: "W11", label: "A ritual lifts the ban", caption: "A friend lifts a ban with a ritual at a rift." }] },
      ],
    },

    rituals: {
      title: "How to bring a friend back",
      lead: "A ritual brings back a player who ran out of lives, before their time is up. You need one temporal gear and you must be alive. A ghost, a drifter or an exile cannot perform one.",
      steps: [
        "Take a temporal gear in hand. Instead of the wisp you see your friend's echo with their name. The gear's hint tells you whether a ritual will work and how many players are waiting.",
        "Go where rituals work on your server. By default you stand at most 8 blocks from your friend's ghost and look at it.",
        "Hold the right mouse button for 3.5 seconds. A rising sound plays and a bar under the crosshair fills. If several players are waiting and you look at none of them, you pick one from a list.",
        "The gear is used up, your friend is back in the game, and everyone gets a message.",
      ],
      fail: "If nothing happens, the gear's hint says why: too far, too early for another ritual, or nobody waiting. With nobody waiting the gear works as usual and sets your spawn point.",
      whereTitle: "Where a ritual works",
      whereLead: "The server decides. By default you stand at most 8 blocks from a rift, the player, or the set place.",
      places: [
        { id: "Rift", name: "At a rift", text: "Stand by an active temporal rift.", video: "W15" },
        { id: "NearPlayer", name: "Next to the player", text: "Stand next to the friend waiting to come back. They must be online. This is the default. It does not lift a ban.", video: "W16" },
        { id: "FixedPlace", name: "At a set place", text: "Stand by a place the admin marked, for example an altar in town." },
        { id: "Anywhere", name: "Anywhere", text: "Pick the player with <code>/rebirth target &lt;player&gt;</code>, or from the list the gear opens. Then use the gear wherever you are.", video: "W17" },
      ],
      appearTitle: "Where the revived player appears",
      appear: "By default your friend rises where their ghost is, turned towards you. The server can change that: your friend then appears two blocks from you, at the place of death, or at their spawn point. The server can also set a pause before the same player can be brought back again.",
    },

    faq: {
      title: "Common questions",
      players: "Players", owners: "Server owners",
      list: [
        { who: "players", q: "I logged out as a ghost. Does the time stop?",
          a: "No. It counts real time. It runs while you are offline and even while the server is off. If the time is up, you come back as soon as you join." },
        { who: "players", q: "What happens to my inventory after the last death?",
          a: "The mod leaves it alone. The world's usual rules apply. The same goes for the death at the end of exile." },
        { who: "players", q: "The ritual did not work.",
          a: "Hold the gear and read its hint: it says what is missing. Also check that:<br>– you are alive, not downed, and have lives,<br>– you hold the button the full 3.5 seconds,<br>– you stand where rituals work on the server,<br>– someone is waiting to come back (<code>/rebirth ghosts</code>),<br>– the pause before another ritual for that player is over." },
        { who: "players", q: "I cannot see my friend's ghost.",
          a: "By default a ghost looks like a wisp. Only a player holding a temporal gear sees the echo with the name. The server can also hide ghosts, and nobody sees a spectator." },
        { who: "players", q: "I cannot see the timer.",
          a: "There is no timer when the server turned it off, when the time has no limit, and with a ban. With a ban, the message you get when disconnected says when you can come back." },
        { who: "players", q: "Does being downed in the Downed mod cost a life?",
          a: "That depends on the server. By default only death costs a life. A server with Downed can count every down as a lost life. It can also make a death take all lives at once." },
        { who: "owners", q: "The mod does nothing.",
          a: "Almost certainly the world has unlimited lives. Type <code>/worldconfig playerlives 3</code> and restart the server. If the log says “Lives, ghosts and rituals are DISABLED”, the mod does not support your game version yet. Wait for an update." },
        { who: "owners", q: "I changed the preset and a player is still a ghost.",
          a: "Form, place, time and return are saved at the moment of death. New settings apply only to later deaths. To end someone's wait, use <code>/rebirth revive &lt;player&gt;</code>." },
        { who: "owners", q: "Can a ritual be used to teleport to a friend?",
          a: "Only if the revived player appears next to the caster, as in the Rift preset. If you do not want that, change where they appear in the configurator, or set a pause between rituals." },
        { who: "owners", q: "Players log out to sit out the wait.",
          a: "Time runs offline in every form. If the wait should cost something, choose exile or a ban. In exile the player keeps playing, but far from their base. With a ban they do not play at all." },
        { who: "owners", q: "Do players need to install anything?",
          a: "No. The mod must be on the server and on each player's game, but the game offers to download the server's mods from Mod DB when joining. A version not on Mod DB, such as a test build, has to be given to players by hand." },
      ],
    },

    footer: {
      tagline: "Temporal Rebirth is a Vintage Story mod by Mrucznik. It is not affiliated with Anego Studios.",
      links: { moddb: "Mod DB", github: "GitHub", issues: "Report a bug", wiki: "Wiki", config: "Configurator" },
      version: "This page describes version 1.0 for Vintage Story 1.22.7.",
    },
    noscript: "This page needs JavaScript. The same information is in the mod's wiki.",
    wikiLink: (page, label) => wiki(page, label),
  };
})();
