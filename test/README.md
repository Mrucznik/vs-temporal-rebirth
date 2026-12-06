# Tests

- `node test/configurator/logic.mjs` — config logic of the web configurator.
- `node test/configurator/i18n.mjs [--write]` — translations are complete; `--write` regenerates the config comments.
- `test/run.py [-k TEXT] [-j SERVERS] [--no-build]` — scenarios on a real local server (127.0.0.1, account check off, throwaway
  worlds in `~/.cache/temporalrebirth-test`). Builds the mod, the bots and the helper first.

- `test/shaders/preview.py [output.png]` — compiles the shaders in headless Chrome and draws them over a made-up world (3 s). For
  changing their look without the game; the game's own compiler, light and colors can still differ. New views: `SCENES` in
  `preview.html`.

| | |
|---|---|
| `bots/` | players without graphics: join, chat, respawn, leave |
| `helper/` | server mod for tests only: reads state, uses gears, adds rifts, deals damage, moves clocks |
| `guide/` | client mod for manual sessions (`scenes/play.py` installs it): the current step, progress and the server's own checks (✓/✗) in the top left corner of the game. End (or `.d`) = done, Home = report a problem (screenshot + a few words), Page Down hides it; `.ok`, `.bug`, `.idea <text>`, `.n <text>`, `.skip` (next scene), `.redo` (scene again). Talks to play.py through files in the client's `guide/` folder, so the server never knows. Not F9 or F10: the game took them for its Alt+F9 and Alt+F10 dev keys |
| `harness.py` | starts servers and bots, waits for what should happen |
| `steps.py` | steps the scenarios share: waiting for a phase, setting up a ghost or a zone, changing settings |
| `scenarios/<mechanic>.py` | one file per mechanic: `lives`, `forms`, `places`, `returns`, `rituals`, `bans`, `config`, `downed` |
| `scenarios/races.py` | leaving, rejoining, crashing or acting twice while the mod waits for something |

Groups named `old*` run on a 0.6.x config file: a migrated old config must keep behaving as it did (`-k old`).

Worlds are flat unless a group says `"flat": False` (races in unfinished land need real terrain). Move bots with `Bot.go`, which
waits until they arrive; fixed waits fail at random under load.

`@known_bug(text, failure)` expects the test to fail with `failure`. When the bug is fixed the run reports `FIXED`: remove the mark.

- `node test/configurator/ui.mjs file://$PWD/docs/configurator/index.html <out dir>` — drives the page in headless Chrome, screenshots included.

Manual session: `test/scenes/play.py --session T12 T3 T4 T13 T15 T16 T14` checks the scenes without a client, then starts the
test client on this desktop and reconnects it whenever a scene needs another server. `--from T16.3` resumes there. Notes go to
`docs/sessions/<date>/notes.md`, each report to a folder beside it (screenshot, everyone's state, config, both logs), a summary
at the end. `TRT_DISPLAY=7` puts the client on a display of `scenes/gpu-display.sh` (to try a session without a person). The
helper marks the character of a real client as made, so a fresh world opens no character dialog.

Not covered: anything drawn on a client (timer, wisp, echo, leash, dialogs) and real item input. Bots do not move on their own.

## On another computer

Linux only: the runner uses POSIX signals and replaces paths in server configs. Checked from a fresh clone with an empty work
folder. Everything needed that is not in the repository:

| what | where the tests look for it | how to get it |
|---|---|---|
| .NET 10 SDK | `~/.dotnet/dotnet`, or the path in `DOTNET` | `curl -sSL https://dot.net/v1/dotnet-install.sh \| bash -s -- --channel 10.0` |
| Vintage Story 1.22.7 | `~/Games/VintageStory`, the Flatpak install, or the folder in `VINTAGE_STORY` | the game's own download, or `flatpak install at.vintagestory.VintageStory`; no login is needed for these tests |
| Python 3 | `python3` | used with 3.14, standard library only |
| Node | `node` | used with 22; the configurator tests and some of `config.py` need it, `ui.mjs` needs at least 22 |
| Chrome | `google-chrome` | only for `configurator/ui.mjs` and `shaders/preview.py` |
| Downed 2.9.4 | `~/.cache/temporalrebirth-test/mods/downed_2.9.4.zip` | https://mods.vintagestory.at/downed; only for scenarios with Downed, the others run without |
| ilspycmd | anywhere | `dotnet tool install ilspycmd --tool-path <folder>`; only to look into the game after an update |

`TRT_WORK` moves the work folder. It grows to about 600 MB and can be deleted at any time except for `mods/`; the template
worlds in it are made again on the first run (about 30 s each). After a game update delete them too.

After a game update also change the versions in `bots/Bot.cs` (`MdProtocolVersion`, `NetworkVersion`, `ShortGameVersion`) and
check the packet ids there; bots that "could not join" are the sign.

Seeing what a client draws needs a logged in game as well: see "Level 3 tests and GIFs" in `docs/next-steps.md`.
