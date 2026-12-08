Temporal Rebirth 1.0 for Vintage Story **1.22** (1.22.0 to 1.22.7). Install on the **server and every client**.

Mod page with videos: https://mrucznik.github.io/vs-temporal-rebirth/ · Configurator: https://mrucznik.github.io/vs-temporal-rebirth/configurator/ · Wiki: https://github.com/Mrucznik/vs-temporal-rebirth/wiki

## Updating from 0.6.x

The config file is converted on the first start and behaves as before: an invisible ghost that collides with blocks,
back at the spawn point the next day at 06:00, rituals at rifts next to the caster. The old file stays next to it as
`temporalrebirth.json.bak`. Players who are ghosts at the moment of the update stay ghosts and come back under the converted settings.

## What is new since 0.6.1

**What a player becomes after the last life** (`OutOfLives`)
- Ghost (the default), drifter (a plain zombie look also exists), an exile who keeps playing in a place the admin set up (a graveyard, an underworld), spectator, or a ban for a time.
- The drifter wears the game's drifter body, crawls when sneaking, throws stones (it gets its own, of the rock where it
  died), sees temporal stability at zero without harm, and drifters leave it alone. Drifter and exile limits (items,
  building, blocks, creatures, picking up, hitting) can each be switched.
- Others see a ghost as a wisp; a player holding a temporal gear sees its echo, a silhouette with the name.

**Where, for how long, how back**
- Place: where you died, the spawn point, a place marked by an admin, or a zone made of land claims. A barrier you can
  see up close holds you inside.
- Time in real time: hours, days, until a set hour the next day, or until someone brings you back. A timer on screen.
  With `Time.Offline` off only the time spent in the game counts.
- Where you come back, with how many lives, and whether the wait ends with a death that costs no life.

**Rituals**
- Next to the ghost (the default), at a rift, at a marked place, or anywhere. Look at the ghost and hold a temporal gear
  for 3.5 seconds; with several waiting, a list asks whom to bring back. The gear's hint says whether a ritual will work
  and why not. Sound, motes and a bar show the hold.
- Optional: revivals without a gear wherever the ritual works (`Ritual.NeedsGear`), paid in maximum health
  (`Ritual.HealthCost`, also with a gear under `Ritual.GearPaysHealth`); coming back alone at a rift or a marked place
  (`Ritual.Self`); a gear that buys the health back at a rift, a marked place or anywhere (`Ritual.Offer`). A cooldown per
  player.

**Presets**: Ghost, Rift, Drifter, Afterlife, DontStarve, Timeout, Hardcore (`/rebirth preset <name>`).

**Lives**: a cap on lives from gears; with the Downed mod, being downed can cost a life (`Lives.Count`).

**Admin**
- Web configurator that writes the file or `/rebirth import` commands (one, or a few when many custom messages do not fit in one).
- `/rebirth config`, `/rebirth preset`, `/rebirth import`, `/rebirth point`, `/rebirth setlives`, and a privilege for
  each admin action.
- Every message can be replaced. Texts in English, Polish, German and Russian.

## Known limits

- Other mods' clothing and armour are not drawn on the drifter body.
- Tested on a real server with bots (about 140 scenarios) and in manual sessions on a client.
