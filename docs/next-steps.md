# State and next steps

As of 2026-12-13, `main` has 1.0.2, released on GitHub and ModDB. mruserv still runs 0.6.1. Previous release: 0.6.1.

## Done

- **Web configurator** (`docs/configurator`) in en, pl, de, ru, picked with flags. Live on GitHub Pages
  (https://mrucznik.github.io/vs-temporal-rebirth/configurator/). Polish texts are in `schema.js`,
  the other languages in `i18n/`. After changing a text run `node test/configurator/i18n.mjs --write`: it names what is missing
  and regenerates `i18n/comments.json`, the comments the mod writes into its config file (in the server's language).
- **0.7.0 mechanics** (`0.7.0-dev.1`): config with migration, presets, commands, privileges, forms (Ghost, Spectator, Zombie,
  Player, Ban; Zombie and Player are Drifter and Exile since 2026-12-07), places, time, return, rituals, lives limit, custom messages (en, pl).
- **0.8.0** (`0.8.0-dev.1`): zones, `Lives.Count` Downs and DownsFinalDeath, timer, wisp.
- **0.9.0** (`0.9.0-dev.1`): protection after rising, leash on the client, echo.
- **0.10.0** (`0.10.0-dev.1`): rituals you can see. The gear's held help says "Perform the ritual (N waiting)" or why not (too
  far, cooldown, nobody to bring back, caster cannot); with nobody waiting it stays vanilla. The server sends this state to
  whoever holds a gear (each second when it changes, at once on switching to the gear) and decides everything again. Only a hold
  that will be a ritual looks like one: rising sound, rust motes, a bar under the crosshair (others nearby see motes sent by
  the server). With several players to bring back a chooser lists them (name, form, time left, online); the gear is taken
  only when the server accepts the click. One candidate, `/rebirth target` or NearPlayer (nearest) need no chooser. Anywhere
  always opens it while someone waits, because it also offers the vanilla "bind me here". `Messages.RitualChoose` is no longer used.
- **After the test session of 2026-11-25** (notes, screenshots and the crash log in `docs/sessions/2026-11-25/`):
  - Leash on the client (`LeashGuard`): no more freezing where the edge meets blocks (the bottom of a sphere, a crack by a
    cliff): the step tries several ways along the edge and takes the first that is free; the edge from below is ground to
    walk and jump on. A position that is not a number is put back to the last good one (it crashed the game at a zone's
    edge, and a zone handed back an argument that was then moved twice). Spheres hold the player 0.6 blocks inside the drawn
    wall, so the camera no longer slips past it. The "Something holds you here" chat message is gone.
  - Barrier (`leash.fsh`): the noise is taken in 3D on the wall, so the sphere has no pinch at its top and bottom and no seam;
    gears fade out there. The dark veil only near the player. Faint own embers near the player and where it is hit, so it
    shows in a dark cave. Zones (land claims, up to 8 nearest boxes) are drawn too, the same look, from 50 blocks. About
    10 % dearer than right after the optimization, still about 20 % cheaper than before it (`test/shaders/bench.py`, which
    now also looks at the top of a sphere and at an L of claims).
  - Rituals next to ghosts: the ghost looked at is brought back (`RitualAim`; a hold can start in the air at a wisp); several
    and none looked at opens the chooser. The hint says to look at the ghost. Motes are big enough to be seen and gather on
    the ghost; the end is heard (`translocate-breakdimension` and a low bell). The revived player turns to the caster. A
    cooldown switched on later does not count rituals from before (`temporalrebirth-cooldownsince` in the save).
  - The gear's description says it can call back a friend, and where, when the server has rituals.
  - Zombies that may not use items do not swing what they hold, and are told to fight bare-handed.
  - The timer says what is waited for (ghost, undead, exile, ...). The death screen says "1 life" and, at no lives with a
    respawn (lives counted by downs), that the next fatal blow is the last.
  - Echo: the silhouette has the game's player proportions (small head, thin long arms), not a blocky Minecraft one.
  - Scenes: `play.py` waits for Enter before stopping the server, keeps each run's logs in `~/.cache/temporalrebirth-gifs/logs`,
    resets `Lives.Count` between scenes, and the test worlds have temporal stability off. T12 rewritten, T13 and T14 new.
  - Not a bug: "no ghost after the last death" in the session was `Lives.Count` Downs left over from an earlier scene (presets
    keep the lives section); with Downs a death without a down costs a life and the next fatal hit is the last.
- **Recording (2026-11-26)**: particles are spawned and moved at the speed of time (`Calendar.SpeedOfTime / 60`), so the
  scenes' old `/time stop` hid every particle: motes, the flash, the wisp's trail; scenes no longer stop time. The motes were
  also blue (red and blue were swapped on a wrong guess). The wisp's trail is dark smoke now, not a bright streak.
  `test/recorder` is a client mod for recording only: it hides the hotbar and the bars, and Scroll Lock holds the right
  button (a right click sent with xdotool on the GPU display frees the pointer instead). `shoot.py` installs it, switches the
  minimap off, and removes both afterwards. M1 re-recorded with a real gear hold.
- **Don't Starve preset and rift bargains (2026-11-26)**: `Ritual.HealthCost` (bars, 0 off): at an active rift that a ghost is
  at too, a living player holds the right button without a gear and the revived player loses that much maximum health for
  good (`maxhealthExtraPoints`, code `temporalrebirth`, kept by the game; `temporalrebirthHealthLost` on the entity says how
  much). `Ritual.HealthMin` (5): who would drop below comes back only with a gear. A gear offered to a rift (hint state
  `Offer`) gives back as much as a revival takes. `Ritual.SelfAtRift`: a ghost hanging in a rift for 5 s comes back alone,
  paying the health cost (free when it is 0); works with any preset. Preset DontStarve: ghost, free, no time limit, rituals at
  rifts, `InPlace`, cost 2, alone at rifts. The bare-hand hold is watched by the client (no item to hold) and reported with
  `HandHoldPacket`; the server checks again. Scenarios in `test/scenarios/riftbargain.py`, scene T15 for a client.
- **The zombie as a drifter (2026-12-06, branch `drifter`)**:
  - Look (`Client/DrifterShape.cs`, `Client/ZombieLook.cs`): the game's surface drifter shape, read at runtime, stands in for
    the player's. Its bones are renamed where the game looks them up (arms for first person, `Neck`, `root`, `RightHand`,
    `LeftHand`, `Eyes`); its left limbs are the player's right ones (same side, low z). Its animations are copied under the
    player's codes (walk, sprint, idle, hurt, die, hit, throw; sneaking is the crawl). Skin and clothing are dropped; each
    player always gets the same of the three surface textures. Our client behaviour `DrifterBody` is added last to every
    player and swaps the shape in `OnTesselation`. Without the shape or texture: the old tint. Nothing from rpdrifters is
    used (no license); it does the same by hand through Player Model Library, which has no API to set a model from the
    server.
  - `Drifter.Look` (Drifter, Zombie = tint and glow, Normal) replaces `Zombie.Glow`. `Drifter.CanThrow`: the right button
    held 0.7 s with an empty hand throws the game's drifter stone (`thrownstone-<rock under the feet>`, non-collectible: gone a
    second after it lands), 1 damage, once in 3 s; the server checks form, hand and pause (`StoneThrow.cs`).
    `Drifter.Unstable`: its client shows temporal stability at zero, the server keeps it at 1, so no harm and no drifters
    drawn closer (`InstabilityPatch`). `Drifter.DriftersIgnore`: drifters' AI tasks do not take it for a target, nor flee it
    (`DrifterKinPatch`, old and new AI tasks).
  - Preset `Drifter` replaces `Undead` (never released, so no migration).
  - Scenarios in `test/scenarios/drifter.py` (the stability one turns it on in the world and restarts); scenes Z1 (look,
    crawl) and Z2 (throw) for a client.
- **Renames for 1.0 (2026-12-07, `b3f49e3`)**: forms Zombie → Drifter, Player → Exile (`Drifter.*`, `Exile.*`,
  `Messages.Drifter/Exile`, lang keys); preset Exile → Afterlife (a place the admin builds for the dead). The 0.6.1 migration
  is not affected. Below, older entries may still say zombie for the drifter form.
- **`Ritual.ByHand` (2026-12-07)**: the bare-hand revival at a rift is its own setting (on by default, off in DontStarve, whose
  ritual is a gear next to the ghost). Drifters and exiles coming back in survival no longer pass through spectator. The
  drifter's client gets its temporal stability back at once (no red fog after a rift).
- **Coming back for health, everywhere (2026-12-08)**: the bare hand, coming back alone and buying health back were tied
  to rifts. Now `Ritual.NeedsGear` (off: the bare hand works wherever `Ritual.Where` does), `Ritual.HealthCost` (what coming
  back without a gear costs; `Ritual.GearPaysHealth` makes the gear cost it too), `Ritual.Self` (Disabled, Rift,
  FixedPlace) and `Ritual.Offer` (Disabled, Rift, FixedPlace, Anywhere: a chooser between health and binding). Marked
  places `ritual`, `self`, `offer`; one not marked uses another that is. `RiftBargain` is `HealthBargain`. Replaces
  `Ritual.ByHand` and `Ritual.SelfAtRift` (never released, no migration). Scenarios in `riftbargain.py` (10). Not seen on
  a client: the bare-hand hold away from rifts, the offer button in the chooser, the new hints.
- **Configurator stats (2026-12-07)**: a Cloudflare Worker with D1 (`stats/`) counts presets and changed settings when a
  configuration is taken away; free text as `*`, IP hashed with salt and day. Deployed 2026-12-08: `https://tr-stats.mrucznik-role-play.workers.dev/v1/config`, D1 `tr-stats` (EEUR), `STATS_URL` set;
  a test POST was stored, then deleted, and another origin gets 403. Sends only from `mrucznik.github.io`.
- **Session H1 (2026-12-08, `docs/sessions/2026-12-08/`)**: the 2026-12-08 ritual changes seen on a client and fine (bare hand
  away from rifts, back alone at a marked place, a gear offered in the chooser, a gear that costs health, the hints). Only
  the drifter's quick-click blows are still off (after 1.0).
- No test with two real players before 1.0 (decided 2026-12-08).
- **Page views (2026-12-08)**: Cloudflare Web Analytics (site `mrucznik.github.io`, same Cloudflare account as `tr-stats`) on the mod page and the configurator; read it in the dashboard under Web analytics. Wrangler's login cannot manage it (no `rum` scope).
- **ModDB (2026-12-08)**: 1.0.0 zip uploaded (same bytes as GitHub's), description `docs/moddb-description.html` (the
  user's own edit of the text, copied back from the live page; no pictures in it), summary from `modinfo.json`, gallery of
  logo, infographic and 9 GIFs (`docs/site/gallery.py`; the gallery holds 12 files, so W14, W17 and W19 did not fit). ModDB
  refuses GIFs with a transparent colour, whatever their size: "Unable to upload file. Unexpected token '<'".
- **1.22.0 to 1.22.7 (2026-12-08)**: `modinfo.json` asks for game 1.22.0. Built against 1.22.0 without errors; the 18 patched
  game methods and the fields read have the same signatures and IL length in 1.22.0 and 1.22.7; the server tests pass on a
  1.22.0 server (`~/.cache/vs-versions/1.22.0`, `VINTAGE_STORY=` that folder; run groups one by one, -j 3 makes bots time out
  there). The v1.0.0 tag and release were replaced with this build before the mod was announced. 1.23 waits for a stable release.
- **Texts reviewed (2026-12-08)**: configurable messages changed (`5373e1e`), the rest of the lang files read and left as
  they are. D3 shows real drifters walking beside the player drifter: it stays on the page.
- **Test sessions 2026-12-06 and 2026-12-07** (`docs/sessions/`): scenes T3, T4, T12–T16, F1, F2, G1 on a client. Everything
  changed after 2026-11-25 and the drifter were seen; all reports fixed (see Next for the one left to check).
- **Mod page and media (2026-12-06/07)**: Polish page rebuilt for 1.0; en, de and ru brought back as translations of it
  (2026-12-07, `docs/site/i18n/`; video captions: en and pl from `shoot.py`, de and ru from `docs/site/captions-i18n.json`,
  `docs/site/media.py --captions` rewrites `captions.js` without re-encoding). Videos re-recorded with sound and captions (M1–M6, D1, D2, D4, W-scenes, new W19 altar, M4/M5 in a
  graveyard). ModDB gallery cuts under 2 MB in `~/Videos/temporal-rebirth/moddb/` (`docs/site/gallery.py`). New ModDB text
  (`docs/moddb-description.html`), release notes (`docs/release-1.0.md`), README for 1.0.
- **Configurator import (2026-12-07)**: every setting through every way in (chat, console, file with and without comments,
  link). Codes are packed (deflate) and split under 1000 characters (chat cuts at 1024, the console drops longer lines).
- **Code pass (2026-12-07)**: patches applied one by one and naming other mods on the same methods; client state sent only on
  change; two client hot spots fixed. Left as is: a `/rebirth target` choice survives a relog; zone walls sort their boxes
  every frame.
- **Review of 0.7.0**: 11 faults, each with a test and fixed.
- **Structure and performance**: `Rebirth.cs` split up, Harmony patches reach the server side through
  `TemporalRebirthModSystem.Server`, how a player comes back is one saved object, less work per frame and tick (not measured).
  Second pass (branch `refactor`, 2026-11-24): settings kept from the time of death come from `schema.js` (`atDeath` on a
  section), the rules of a player out of lives are put together by `Afterlife.Rules`, `Rebirth.Enter` split into steps, one log
  prefix (`ModLog`), scenarios grouped by mechanic with shared steps in `test/steps.py`.
- **Tests**: 116 scenarios on a real server plus configurator tests. Last full run 116/116 in about 10 min.

- **1.0.1 (2026-12-13): DontStarve in single player.** A world that is not a dedicated server (`IServerAPI.IsDedicated`
  false, also one opened to LAN) starts from the DontStarve preset: a new config file is written with it, and settings a
  file leaves out take its values. A file that exists is not rewritten, so single-player players of 1.0.0 keep Ghost. The
  web configurator and the mod's page still call Ghost the default. Checked by `test/scenes/single.py` (fresh world) and the
  `config` group (a server still starts from Ghost).
- **1.0.2 (2026-12-13, released on GitHub and ModDB)**: fixes from a review, checked and described in
  `docs/review-1.0.2.md` (changelog draft `docs/release-1.0.2.md`). A savegame key the mod cannot read is never written
  over in that session (an unreadable players' list switches lives off, `LifeRules.SaveUnreadable`); online time counts
  from login to leave; badly shaped import codes change nothing; the game disposes mods before its save on shutdown, so
  `Dispose` saves; no compiler warnings. Its P3 (fewer saves) was rejected: `StoreData` only fills memory.
- **Game 1.22.8 (2026-12-22)**: a security release; the released 1.0.2 zip works on it unchanged, so there is no new mod version.
  The game classes the mod patches decompile the same as in 1.22.7, the network version is still 1.22.6, the mod builds
  without warnings, and the full run passes on a 1.22.8 server (`VINTAGE_STORY=~/.cache/vs-versions/1.22.8/vintagestory`,
  `TRT_WORK=~/.cache/temporalrebirth-test-1.22.8`). Not seen on a 1.22.8 client.

## Decided by the user

- Lives out: form, place and time are independent. Presets: Ghost (the default), Rift, Drifter, Afterlife, Timeout, DontStarve, Hardcore.
- Ghost (was Classic): rituals next to the ghost, who rises where the ghost is. Rift (was Rescue): no time limit, rituals at
  rifts, revived next to the caster. A migrated 0.6.x file gets rituals at rifts next to the caster written out, as 0.6 did.
  Test worlds without a config get the same (`harness.World`, `steps.settings`), since most scenarios assume it.
- Old configs must not change behaviour on update: ghost invisible, timer off.
- `/rebirth revive` returns a player to "Return.At". No exception for hosts in bans. No `/rebirth kill`, no character wipe.
- Rituals only by a normal, living player. `InPlace` = nearest safe ground. `NearPlayer` needs the target online.
- Running sentences keep the settings from the time of death; rituals use the current ones.
- `Lives.Count`: Deaths; Downs (3 lives = 3 downs, the next fatal hit is the last; death after a down costs nothing, death
  without one costs a life); DownsFinalDeath (a death takes all lives). Changing it keeps everyone's lives.
- Being downed while out of lives costs nothing.
- Ghost look: no player model needed. Wisp = floating smouldering light in the rift's dark rust, with sparks (was teal; the
  user confirmed the rust look 2026-11-25). Echo = silhouette refracting the world like a rift, rust rim, dissolving downwards, with name; only for players holding a temporal gear. If the shader fails, wisp only.
  Own shader, do not copy the game's. Spectators stay invisible.
- Timer: always visible on screen, top centre to start with; off switch `Time.ShowTimer`.
- Zones: land claims shared with the group `Place.Group`. The mod grants `Place.Access` itself; claims only give the shape.
  Others may enter. No claims = nobody is held, and the log says so.
- Languages at the end: en, pl, ru, de. German and Russian are a nice-to-have, nobody will proofread them. Custom messages replace the text for everyone.
- Limits of walking forms (2026-11-26): six switches each for the zombie (`Drifter.Can...`) and the exile (`Exile.Can...`):
  items in hand, building, using blocks, creatures, picking up, hitting. A zombie has all but hitting off (fights
  bare-handed), an exile has none. Who may not use items does not even swing them, who may not hit does not swing at
  creatures, both with a message. Dropping items stays allowed. What is lost at death follows the world's own setting. Wiki: Settings-Guide `#zombie` and `#normal-player-exile`.
- Rituals next to ghosts (2026-11-25): aim at the ghost; several and none aimed at: the chooser. The revived rises where the
  ghost was, turned to the caster. A cooldown counts only rituals after it was switched on; with nobody waiting the gear's
  hint stays vanilla, also during a cooldown.
- Ranges kept: echo 48 blocks (name 24), wisp 96.
- `/rebirth import` sets everything (what is not in the code is at its default), lists what changed and names the `.bak`.
- Leash: a sphere around the place, for everyone whose movement is limited. Nearly invisible from afar, its wall shows only up
  close; looks akin to a rift (own shader, not a copy); glows where it is hit. The client stops the player at the edge; the
  server only checks now and then for being far outside. Zones (boxes) stop smoothly too and are drawn the same way, visible
  from close (about 50 blocks).
- The next release is 1.0, with the drifter.
- No YouTube trailer (2026-12-07): ModDB gets the gallery cuts and the page's videos.
- Preset Drifter (2026-12-06): one life is the world's setting (`playerlives`), not the preset's. After it: a zombie that
  looks like a drifter for half an hour (`0.5h`), no items, building, blocks, creatures or pickup; hits bare-handed and throws
  stones (1 damage, every 3 s, not configurable); temporal stability shown at zero without harm or drifters drawn closer;
  drifters do not attack it. A ritual with a gear next to it brings it back where it stands; standing in a rift brings it
  back alone for 2 bars of maximum health. The tinted zombie stays as `Drifter.Look` Zombie.
- Rituals and health (2026-12-08): rituals offer every place that makes sense, not rifts only. With or without a gear
  (`Ritual.NeedsGear`), a health cost for coming back without one, optionally with one too (`Ritual.GearPaysHealth`),
  coming back alone at a rift or a marked place, buying health back at a rift, a marked place or anywhere. Each rite may
  have its own marked place; one not marked takes another's. A banned player cannot pay health, so for bans the bare hand
  works only when free and health settings are hidden. The Drifter preset no longer has the bare hand at rifts.
- Zombies and normal players out of lives cannot be hurt for 5 s after they rise, in addition to the safe ground and the move to
  the spawn point after a second quick death.

## Next

Left of the 1.0 release:

1. **mruserv** runs 0.6.1 with an old config: update it to 1.0.0 and watch the migration once on the real world.

After 1.0:

- **Drifter blows on very quick clicks** (G1.6, again H1.1 on 2026-12-08 after `b6e7aa2`): held button and normal clicking
  are fine; spamming sometimes lands a blow without its swing.

## Ideas (not decided)

### Learning the server's rules in the game (user's idea, 2026-11-24)

- A player should be able to find out which mechanics are active on the server (what happens after the last death,
  how long it lasts, where rituals work, ...) without the wiki or knowing the config.
- In the game and in its mood, the way Vintage Story's lore is found (notes, books, tablets, inscriptions), not as a
  chat message.

### Drifter extras (user's idea, 2026-11-26; not before 1.0)

- Other drifter types (deep, tainted, corrupt, nightmare shapes are in the game) and the drifters' voices.
- A stone picked up first (`standgetrock`) instead of out of nowhere.

## Not verified

Seen on a client in the sessions of 2026-11-25, 2026-12-06 and 2026-12-07: rituals (hint, aiming, chooser, cooldown, motes,
end sound, turning to the caster), wisp and echo in many lights and through blocks, the barrier and zone walls, the timer,
zombie item limits with real input, Downed with the timer, the Don't Starve rift bargains and lost health on the bar, the
drifter (eyes and crawl, swing, stones, drifters ignoring it).

Not yet seen on a client:
- Drifter blows on very quick clicks after `b6e7aa2`.
- A drifter with other mods' clothes or armour; a drifter or exile in lava, in armour, with a torch; relogs (bots cover them on
  the server).
- Loading of privileges after a restart (saving is verified). A long `/rebirth import` code pasted into a real client's chat.
- `play.py --from` in a real session.
- Two real players at once.

## Level 3 tests and GIFs

Xvfb, xdotool and ffmpeg are installed. Software rendering, so screenshots rather than smooth video. The game needs a logged
in data folder: the user logs in once with the same account in a separate folder; never copy their session. The Flatpak client
lives in `at.vintagestory.VintageStory`; `--dataPath` picks the folder.
