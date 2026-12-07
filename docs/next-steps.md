# State and next steps

As of 2026-12-06, `main` has 1.0.0-dev.1. Released: 0.6.1. The next release is 1.0.

## Done

- **Web configurator** (`docs/configurator`) in en, pl, de, ru, picked with flags. Not published. Polish texts are in `schema.js`,
  the other languages in `i18n/`. After changing a text run `node test/configurator/i18n.mjs --write`: it names what is missing
  and regenerates `i18n/comments.json`, the comments the mod writes into its config file (in the server's language).
- **0.7.0 mechanics** (`0.7.0-dev.1`): config with migration, presets, commands, privileges, forms (Ghost, Spectator, Zombie,
  Player, Ban), places, time, return, rituals, lives limit, custom messages (en, pl).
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
- **Review of 0.7.0**: 11 faults, each with a test and fixed.
- **Structure and performance**: `Rebirth.cs` split up, Harmony patches reach the server side through
  `TemporalRebirthModSystem.Server`, how a player comes back is one saved object, less work per frame and tick (not measured).
  Second pass (branch `refactor`, 2026-11-24): settings kept from the time of death come from `schema.js` (`atDeath` on a
  section), the rules of a player out of lives are put together by `Afterlife.Rules`, `Rebirth.Enter` split into steps, one log
  prefix (`ModLog`), scenarios grouped by mechanic with shared steps in `test/steps.py`.
- **Tests**: 116 scenarios on a real server plus configurator tests. Last full run 116/116 in about 10 min.

## Decided by the user

- Lives out: form, place and time are independent. Presets: Ghost (the default), Rift, Drifter, Exile, Timeout, DontStarve, Hardcore.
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
- The next release is 1.0, with the drifter, before the second test session (2026-12-06).
- Preset Drifter (2026-12-06): one life is the world's setting (`playerlives`), not the preset's. After it: a zombie that
  looks like a drifter for half an hour (`0.5h`), no items, building, blocks, creatures or pickup; hits bare-handed and throws
  stones (1 damage, every 3 s, not configurable); temporal stability shown at zero without harm or drifters drawn closer;
  drifters do not attack it. A ritual with a gear next to it brings it back where it stands; standing in a rift brings it
  back alone for 2 bars of maximum health. The tinted zombie stays as `Drifter.Look` Zombie.
- Zombies and normal players out of lives cannot be hurt for 5 s after they rise, in addition to the safe ground and the move to
  the spawn point after a second quick death.

## Next

Done on 2026-12-06: the drifter is on `main`; the configurator is live on GitHub Pages
(https://mrucznik.github.io/vs-temporal-rebirth/configurator/, linked from README and wiki); the wiki has no GIFs any more;
ModDB gallery cuts under 2 MB (M1, M2-ghost, M2-exile, M2-ban, M3, M4, M5) are in `~/Videos/temporal-rebirth/moddb/`
(made from the recordings, not in the repo; M3 only 360 px wide).

1. A second test session on a client (plan as an artifact, agreed with the user): what changed on 2026-11-25 (T12 rituals
   with aiming, motes and the end sound; the barrier at the top, in a cave, near the edge and under the player; zone walls;
   T13 zombie swing; T14 Downed; T15 Don't Starve) and the drifter (see "Not verified"); then one with two real players.
2. Fixes from those sessions. Session 2026-12-06 (`docs/sessions/2026-12-06/notes.md`) fixed: barrier bolts on the
   wall's own grid (no sliding, no stretching over another wall), no time leap, thin rust strands instead of black
   smears, contour lines faded at grazing angles; a gear offered only looking at the rift (test rifts survive the game's
   cap); the revived body turns to the caster; a zombie swings once per 0.7 s; drifter stones in the inventory thrown
   the game's way (`DrifterStones`, the empty-hand throw is gone); drifter eyes at 1.3 (lower crawling); a downed
   drifter crawls; lost health marked in rust on a full-length bar; scenes level the ground. Not mod bugs: T12.7 (a
   pick, not a close), wolves (test worlds have creatureHostility off), T15.3 (Funia stood in the rift).
   Next session: only `play.py --session F1 F2 F3 F4 F5`, one scene per group of changes.
3. Media (plan as an artifact, agreed with the user). M2-zombie (the Drifter preset's video on the site) and W8 still show
   the tinted zombie; M6 (DontStarve: a ghost back alone at a rift) needs an open spot; re-record what changed (barrier,
   rituals); then new ModDB gallery cuts. ModDB takes a YouTube trailer and YouTube embeds in the description; gallery
   images at most 2 MB each (12).
4. Done 2026-12-06: the mod's page in English (`docs/site/i18n/en.js`, the default for browsers not in Polish; preset tags
   and texts come from the configurator's translations), the Polish page brought up to 1.0 (aiming, chooser, the gear's
   hint, 7 presets, the drifter), new ModDB text (`docs/moddb-description.html`), GitHub release notes
   (`docs/release-1.0.md`), README for 1.0. A scenario starts a server with the whole file 0.6.1 wrote (`old061`).
   Recording scenes D1–D4 written in `shoot.py`, M2's drifter clip is now `M2-drifter`; not recorded yet.
   Since then: the recording client draws no chat (except in clips about commands, `.recchat show`); scenes add short
   timed captions (`c.caption`), laid over the page's videos per language and burnt into GIFs in English. The game's
   sound goes to a sink of its own (`auto.Sink`) and is recorded; music is off. So every video on the page is recorded
   again, not only M and D: W4–W7, W9–W11, W14–W16 too. After each clip the log says its sound peak (NO SOUND = the
   flatpak did not take PULSE_SINK).
   Recorded 2026-12-07 (night run): M1–M6, D1, D3, W1, W2, W4–W7, W9–W12, W14–W17, all in `~/Videos/temporal-rebirth/`.
   D2 and D4 again at noon, after their scenes changed. Not recorded: W3A, W3B, W13, W18 (the page does not use them).
   `shoot.py` closes the game's menu before each scene: a client starts with it open, and a scene run first (D2, D4)
   recorded only the menu, while its keys went nowhere. A failed scene still writes its clip over the old one.
   The night run had passed M1, M2 (ghost, drifter, exile), M2B, W2 and D3 with that menu over the whole clip: the report
   only measured smoothness and size. Recorded again on 2026-12-07; `clip.py` now fails a clip that shows the menu.
   D3 has no menu now but shows no drifters either (rust screen and arms only): not on the page until its scene is
   redone (third person, drifters close).
5. Done 2026-12-07: the page's videos (preset Drifter → D4, DontStarve → M6, the drifter form → D1 and D2; M2-zombie and
   W8 are gone); `docs/site/media.py` writes `docs/media/captions.js`; sound stays in M1, W16, M6, D4, D2 (button on the
   video). ModDB gallery: `docs/site/gallery.py` shrinks 11 clips under 2 MB into `~/Videos/temporal-rebirth/moddb/`
   (some only 360–400 px wide at 8 frames a second; a YouTube trailer would look better).
5a. Before the release (asked for on 2026-12-07; sessions of 2026-12-06/07 are done, notes in `docs/sessions/`):
   - Drifter blows on very quick clicks: a blow can still land without its swing. Held button and normal clicking are
     fine (one swing per blow, `DrifterSwing`). Fixed in `b6e7aa2` and probably seen working; check again at the next
     session.
   - Review of every text players read: lang files (4 languages), messages, hints, the mod page, wiki, ModDB text,
     release notes. Then a review of the configurator (texts, layout, what each setting says).
   - The configurator imports right (done 2026-12-07): `every_setting_through_every_way_in` changes every setting and
     sends it by commands in chat and in the console, by the file with and without comments, and reads the server's file,
     the link and the commands back in the configurator. It found that game chat cuts a line at 1024 characters and the
     server console drops longer lines without a word, so a code with a few custom messages could not be imported. Now
     codes are packed (deflate) and a configuration too long for one command is split into a settings code and messages
     codes, each under 1000 characters, in any order. Not seen yet: a long command pasted into a real client's chat.
     Left: a review of the configurator by eye (texts, layout).
   - Done 2026-12-07: a pass through the code. Patches are applied one by one and name other mods on the same methods;
     state for clients is written only on change; corner cases are covered by bot scenarios. Fixed: the lost-health
     patch looked its field up by reflection every 20 ms; the drifter eyes patch wrote an attribute every frame for every
     player (both client only, not seen in the game yet). Left as is: a `/rebirth target` choice survives a relog; zone
     walls sort their boxes every frame.
   - Done 2026-12-07: `play.py --from` runs the stand-ins of the steps it skips, as a check does (`Stage.stand_ins`).
     Not tried in a session yet.
   - Done 2026-12-07: the revived player's own view turns to the caster, seen in the game.
6. Release 1.0 in place of 0.6.1 (GitHub, ModDB, mruserv). mruserv runs 0.6.1 with an old config: watch the migration
   once on the real world.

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

Seen on a client in the session of 2026-11-25 (and working): the gear's hint and its refresh, the hold's sound and bar, the
chooser, the cooldown, the hint at and away from a rift; wisp and echo by day, night, dusk, fog, from 30 and 60 blocks,
through glass, leaves, water and from under it; the barrier from inside and when hit, on a slope; a zone of claims holding the
player; the timer with chat, dialogs, block names and interface scales; zombie item limits with real input; the death screen
with Downed (respawn at 0 lives with downs); three ghosts at 30-35 frames a second on the laptop.

Not yet seen on a client:
- The drifter (seen in scene Z1 only: a bot from the front and side, the camera walking and crawling in third person): coming
  back to the seraph after a revival, items in hand (attachment points may hold them crooked), the throw's arm and stone,
  stability at zero on screen (scene worlds have temporal stability off), the camera 1.7 high over a body about 1.35 high,
  a drifter look for other mods' clothes or armour (dropped).
- Everything changed after the session (see Done): the new barrier and zone walls, aiming at ghosts, motes, the end sound,
  turning to the caster, the gear's description, the zombie swing, the timer texts, the new death screen texts, the new echo.
- A zombie in lava; a zombie in armour or with a torch; relogs (bots cover them on the server); creatures and zombies.
- Loading of privileges after a restart (saving is verified). Client chat length for long `/rebirth import` codes.

## Level 3 tests and GIFs

Xvfb, xdotool and ffmpeg are installed. Software rendering, so screenshots rather than smooth video. The game needs a logged
in data folder: the user logs in once with the same account in a separate folder; never copy their session. The Flatpak client
lives in `at.vintagestory.VintageStory`; `--dataPath` picks the folder.
