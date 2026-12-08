#!/usr/bin/env python3
"""Scenes for screenshots and GIFs: test/scenes/play.py T1 [M1 ...]   on a local server, with bots, for one real client.

Prints what to do and when. --check plays the scenes without a client (a bot stands in), --list names them,
--no-build skips the build. Never start this while test/run.py of someone else is running.
"""
import argparse, json, os, shutil, subprocess, sys, time, zipfile
from pathlib import Path
from stage import AIR, GLASS, GRASS, LAVA, LEAVES, STONE, WATER, PORT, Failed, Guide, SceneControl, Stage, harness, use

GEAR_USE = "hold right mouse on the ground block for 4 s"
SCENES = {}


def scene(name, about, mods=()):
    def add(f):
        SCENES[name] = (f, about, mods)
        return f
    return add


def ghost_of(s, name="Funia", dx=8, dz=0, above=1, **config):
    """A ghost a few blocks east of the camera. Returns its bot."""
    ghost = s.bot(name)
    use(s.w, "Ghost", **{"Ghost.Visible": "WispAndEcho", "Time.Duration": "24h", "Place.Radius": 0, **config})
    s.put(ghost, dx, dz)
    s.lose(ghost)
    s.put(ghost, dx, dz, above)
    s.expect(ghost, dx, dz)
    state = ghost.state()
    if state["look"] != config.get("Ghost.Visible", "WispAndEcho"):
        raise Failed(f"{name} looks like {state['look']}")
    return ghost


def zombie_of(s, name="Funia", dx=5, dz=0, **config):
    zombie = s.bot(name)
    use(s.w, "Drifter", **{"Time.Duration": "24h", **config})
    s.put(zombie, dx, dz)
    s.lose(zombie, "Survival")
    s.put(zombie, dx, dz)
    s.age_revive()
    s.expect(zombie, dx, dz)
    if zombie.state()["form"] not in ("Drifter", "Zombie"):
        raise Failed(f"{name} is {zombie.state()['form']}")
    return zombie


def become(s, form, preset="Ghost", **config):
    """The camera player loses the last life."""
    use(s.w, preset, **{"Time.Duration": "24h", **config})
    s.lose(s.camera, "Spectator" if form == "Ghost" else "Survival")


def room(s, who, half=7, height=5, depth=18):
    """A dark cave below someone; moves them into it."""
    who.go(0, -depth, 0)
    s.box(who, STONE, -half - 2, -2, -half - 2, half + 2, height + 2, half + 2)
    s.box(who, AIR, -half, 0, -half, half, height, half)
    who.go(0, 0, 0)


# ---------- the pilot ----------

def meadow(s):
    """Moves the camera to a flat spot among natural land."""
    found = s.arrive(s.camera, "meadow " + s.camera.name)
    if not found["found"] or found["range"] > 4:
        s.note(f"no flat spot near here: {found}")
    return found


def level(s, r=10):
    """A flat, empty square of grass around the camera, so bots put beside it stand level with it, not in a hollow."""
    meadow(s)
    s.box(s.camera, GRASS, -r, -3, -r, r, -1, r)
    s.box(s.camera, AIR, -r, 0, -r, r, 6, r)


def pilot_people(s):
    """Settings, weather and Funia, before the camera player looks around."""
    s.bot("Funia")
    use(s.w, "Ghost", **{"Time.Duration": "24h", "Ghost.Visible": "WispAndEcho", "Ritual.Where": "NearPlayer", "Ritual.ReviveAt": "InPlace"})
    s.weather("clearsky")


# The pilot's hour: late dusk with sky light. None: the first half hour from 18:00 whose daylight falls below PILOT_DAYLIGHT
# (on a real client 19:30 gave 0.79, which looked too dark at night-adapted brightness).
PILOT_TIME = "18:45"
PILOT_DAYLIGHT = 0.95


def pilot_place(s):
    """Funia where the camera player looks now, dusk, a gear in the first slot."""
    cam, funia = s.camera, s.bots["Funia"]
    s.arrive(funia, f"front Funia {cam.name} 5")
    s.age_revive()
    if PILOT_TIME:
        s.time(PILOT_TIME)
    else:
        # Sunset depends on the season and the latitude.
        for half in range(36, 46):
            s.time(f"{half // 2}:{half % 2 * 3}0")
            if s.w.trt("view " + cam.name)["daylight"] < PILOT_DAYLIGHT:
                break
    for _ in range(cam.state()["gears"], 1):
        s.wear(cam, "game:gear-temporal")
    if cam.state()["gears"] != 1:
        raise Failed("no gear in the first slot")


def pilot_action(s, at_death=lambda: None):
    cam, funia = s.camera, s.bots["Funia"]
    s.w.console("/rebirth setlives Funia 1")
    funia.until(lives=1)
    at_death()
    home = funia.state()
    funia.kill()
    funia.until(mode="Spectator", alive=True, lives=0, timeout=10)
    if funia.state()["look"] != "WispAndEcho":
        raise Failed("no echo")
    if s.stand_ins:
        time.sleep(1)
        if not cam.gear():
            raise Failed("the ritual did not work")
    funia.until(mode="Survival", alive=True, timeout=90)
    if harness.distance(funia.state(), home) > 3:
        raise Failed("Funia came back somewhere else")


@scene("PILOT", "M1 in short: last death, wisp, gear, echo, ritual, back (about 13 s); recorded with record.py")
def pilot(s):
    meadow(s)
    pilot_people(s)
    s.do("Look where Funia shall stand; nothing in hand.", "key 2")
    pilot_place(s)
    s.note("Wisp for 2 s, key 1 (gear, echo) for 2 s, then hold the right mouse button on the ground in front of her for 4 s.")
    s.cue("the pilot", 8)
    pilot_action(s)
    time.sleep(2)
    s.note("Funia is back. Stop recording.")


# ---------- to judge ----------

@scene("T1", "the wisp by day, at night, in a cave, in fog and from afar")
def t1(s):
    funia = ghost_of(s)
    s.weather("clearsky")
    s.do("Face east (+x): the wisp is 8 blocks away. No gear in hand.", "turn with the mouse")
    s.shot("wisp by day")
    s.do("Walk around it once.", "W/A/D")
    s.time("23:30")
    s.shot("wisp at night, its light on the ground")
    s.time("19:00")
    s.shot("wisp at dusk")
    s.time("8:00")
    s.weather("stronghaze")
    s.shot("wisp in fog")
    s.weather("clearsky")
    for far in (30, 60, 90):
        s.put(funia, far, 0, 2)
        s.expect(funia, far, 0)
        s.shot(f"wisp {far} blocks away, day")
        s.time("23:30")
        s.shot(f"wisp {far} blocks away, night")
        s.time("12:00")
    room(s, s.camera)
    since = s.camera.state()
    bx = funia.state()
    funia.go(round(since["x"] - bx["x"]) + 5, round(since["y"] - bx["y"]) + 1, round(since["z"] - bx["z"]))
    s.expect(funia, 5, 0, 1)
    s.shot("wisp in a cave, the only light")


@scene("T2", "the echo near water, glass and leaves, close and from behind, taking and putting away the gear")
def t2(s):
    funia = ghost_of(s, dx=6)
    s.weather("clearsky")
    s.w.trt(f"wear {s.camera.name} game:gear-temporal")
    s.note("A temporal gear is in the active hotbar slot.")
    s.do("Face east. Scroll to an empty slot, then back to the gear, three times.", "key 2, wait 1.5 s, key 1, wait 1.5 s, three times")
    s.shot("taking and putting away the gear, 6 blocks")
    s.do("Walk up to one block from the echo.", "hold W about 1 s")
    s.shot("echo close up")
    s.do("Walk around it to the other side.", "W/A/D")
    s.shot("echo from behind")
    s.put(funia, 6, 0, 1)
    s.box(s.camera, GLASS, 3, 0, -2, 3, 2, 2)
    s.shot("echo behind glass")
    s.box(s.camera, LEAVES, 3, 0, -2, 3, 2, 2)
    s.shot("echo behind leaves")
    s.box(s.camera, AIR, 3, 0, -2, 3, 2, 2)
    s.box(s.camera, WATER, 2, -1, -4, 9, -1, 4)
    s.shot("echo above water")
    s.do("Put your head under water and look at the echo.", "walk into the pool, hold Shift")
    s.shot("echo from under water")
    s.time("23:30")
    s.shot("echo at night")


@scene("T3", "the leash from afar, close, when hit, on a slope and underground")
def t3(s):
    s.weather("clearsky")
    become(s, "Ghost", **{"Place.Radius": 24})
    s.do("You are a ghost with a leash of 24 blocks. Stay in the middle and look around.", "turn 360 degrees")
    s.shot("leash from afar (24 blocks)")
    s.do("Fly east until 6 blocks from the wall, then until you touch it.", "hold W")
    s.shot("leash close up, then hit it")
    s.do("Slide along the wall.", "hold W and D")
    s.shot("sliding along the wall")
    s.do("Fly up to the top of the sphere and hit it.", "hold Space")
    s.shot("the top")
    s.time("23:30")
    s.shot("hit it at night")
    s.time("12:00")
    s.back(s.camera)
    for step in range(6):
        s.box(s.camera, GRASS, 2 + step * 2, 0, -3, 14, step, 3)
    become(s, "Exile", "Afterlife", **{"Place.At": "Body", "Place.Radius": 8, "Return.DieAtEnd": "false"})
    s.do("You are a normal player with a leash of 8 blocks. Walk east up the slope into the wall.", "hold W, jump when needed")
    s.shot("hitting it on a slope")
    s.back(s.camera)
    room(s, s.camera, half=10)
    become(s, "Ghost", **{"Place.Radius": 8})
    s.do("You are a ghost in a cave with a leash of 8 blocks. Fly into the wall.", "hold W")
    s.shot("leash underground")


@scene("T4", "a zone of three land claims: walls, corners, trying to leave")
def t4(s):
    s.weather("clearsky")
    finn = s.bot("Finn")
    s.put(finn, 0, 0)
    use(s.w, "Afterlife", **{"Place.At": "Zone", "Time.Duration": "24h", "Return.DieAtEnd": "false"})
    # An L: the middle, one to the east, one to the south of it.
    for dx, dz in ((0, 0), (16, 0), (-16, 16)):
        if (dx, dz) != (0, 0):
            s.put(finn, dx, dz, of=finn)
        s.w.trt("claim Finn afterlife 8 false")
    s.put(finn, 0, -16, of=finn)
    point(s, finn, "start")
    become(s, "Exile", "Afterlife", **{"Place.At": "Zone", "Return.DieAtEnd": "false"})
    s.do("You are held in an L-shaped zone: 8 blocks around you, more to the east (+x) and south (+z). Show the claims.", "/land claim list, or the claim overlay if there is one")
    s.shot("walk west into the wall")
    s.shot("walk into the inner corner, south-east of the middle")
    s.shot("walk east through to the next claim and into its far wall")
    s.do("Sprint and jump at the wall, then try the top of a hill or a pillar.", "hold Ctrl+W, Space")
    s.shot("trying to leave")
    s.w.console(f"/rebirth revive {s.camera.name}")
    s.camera.until(form=None, mode="Survival", alive=True, timeout=20)
    s.do("Back: walk out of the zone freely.", "hold W")


@scene("T5", "the timer with Downed texts, chat, open inventory, small and large interface", mods=("downed",))
def t5(s):
    use(s.w, "Drifter", **{"Time.Duration": "24h"})
    s.lose(s.camera, "Survival")
    if s.camera.state()["seconds"] < 0:
        raise Failed("no timer")
    s.do("The timer is at the top. Open the chat and type something.", "T")
    s.shot("timer and chat")
    s.do("Close the chat, open the inventory and the handbook.", "Esc, E, H")
    s.shot("timer and dialogs")
    s.do("Look at a block so its name shows at the top centre, then at a creature.", "")
    s.shot("timer and block names")
    for scale in ("0.75", "1", "1.5", "2"):
        s.do(f"Set the interface scale to {scale} (Settings, Interface).", "Esc, Settings, Interface, GUI scale")
        s.shot(f"timer at scale {scale}")
    use(s.w, "Ghost", **{"Lives.Count": "Downs"})
    time.sleep(6)
    s.w.trt(f"hurt {s.camera.name} 500")
    s.cue("downed while out of lives: Downed's texts and the timer")
    s.w.console(f"/downed revive {s.camera.name}")
    s.back(s.camera)
    s.note("Alive with one life, no timer.")


@scene("T6", "a zombie by day and night, in armour, with a torch")
def t6(s):
    s.weather("clearsky")
    funia = zombie_of(s)
    s.do("Face east: the zombie is 5 blocks away.")
    s.time("12:00")
    s.shot("zombie by day")
    s.time("23:30")
    s.shot("zombie at night")
    s.wear(funia, "game:armor-body-plate-iron", "game:armor-head-plate-iron", "game:armor-legs-plate-iron")
    s.shot("in armour at night")
    s.time("12:00")
    s.shot("in armour by day")
    s.wear(funia, "game:torch-basic-lit-up")
    s.time("23:30")
    s.shot("with a torch at night")
    finn = s.bot("Finn")
    s.put(finn, 5, 3)
    s.time("12:00")
    s.shot("next to a normal player")
    s.back(funia)
    s.age_revive()
    s.time("12:00")
    s.shot("back to normal: no tint, no glow")


@scene("T7", "the death screen: second last life, last life, downs at no lives", mods=("downed",))
def t7(s):
    use(s.w, "Ghost")
    cam = s.camera
    s.w.console(f"/rebirth setlives {cam.name} 2")
    cam.until(lives=2)
    s.cue("dying on the second last life; the death screen opens after 2.5 s")
    cam.kill()
    cam.until(alive=False, lives=1)
    s.do("Read the death screen (1 life), then press Respawn.", "click Respawn")
    time.sleep(3 if s.stand_ins else 0)
    cam.respawn()
    cam.until(alive=True, timeout=30)
    s.cue("dying on the last life: no death screen, a ghost after 1.5 s")
    cam.kill()
    cam.until(mode="Spectator", alive=True, timeout=10)
    s.back(cam)
    use(s.w, "Ghost", **{"Lives.Count": "Downs"})
    s.w.console(f"/rebirth setlives {cam.name} 1")
    cam.until(lives=1)
    s.cue("a down that takes the last life, bleeding out after 15 s")
    s.w.trt(f"hurt {cam.name} 500")
    cam.until(downed=True, lives=0)
    cam.until(alive=False, timeout=30)
    s.do("The death screen at 0 lives must offer a respawn. Press it.", "click Respawn")
    time.sleep(3 if s.stand_ins else 0)
    cam.respawn()
    cam.until(alive=True, mode="Survival", lives=0, timeout=30)
    s.cue("a fatal hit at 0 lives: the last one")
    s.w.trt(f"hurt {cam.name} 500")
    cam.until(mode="Spectator", alive=True, timeout=15)


@scene("T8", "a zombie dying in lava and in water: no death loop")
def t8(s):
    for liquid, name in ((WATER, "water"), (LAVA, "lava")):
        # Not at the spawn point: that is where the zombie is moved.
        funia = zombie_of(s, dx=0, dz=-40)
        before = funia.state()
        s.cue(f"zombie dies in {name}, 40 blocks north (-z); watch for 40 s")
        s.box(funia, STONE, -5, -4, -5, 5, 0, 5)
        s.box(funia, liquid, -4, -2, -4, 4, 0, 4)
        for _ in range(3):
            if not funia.state()["liquid"]:
                s.note(f"moved to safe ground at {funia.state()['x']:.0f} {funia.state()['z']:.0f}")
            time.sleep(6)
            funia.kill()
            funia.until(alive=False)
            funia.until(alive=True, timeout=20)
            time.sleep(2)
        after = funia.state()
        time.sleep(15)
        deaths = funia.state()["deaths"]
        s.note(f"{name}: {after['deaths'] - before['deaths']} deaths asked for or caused, {deaths - after['deaths']} more in the next 15 s, now in liquid: {funia.state()['liquid']}")
        if deaths != after["deaths"] or funia.state()["liquid"]:
            raise Failed("keeps dying or was left in the liquid")
        s.back(funia)


@scene("T9", "relog while becoming a ghost, while returning, in exile")
def t9(s):
    cam = s.camera
    relog = "Esc, Leave world, then join again"

    def leave_and_join(text):
        s.do(text, relog)
        if s.stand_ins:
            cam.relog()
        while cam.name not in s.w.trt("players"):
            time.sleep(0.5)
        time.sleep(2)

    use(s.w, "Ghost", **{"Time.Duration": "24h"})
    s.cue("dying for good: leave the world within 1.5 s")
    s.last_death(cam)
    leave_and_join("Leave the world at once and join again.")
    cam.until(mode="Spectator", alive=True, lives=0, timeout=20)
    s.shot("a ghost with wisp, leash and timer after the relog")
    s.cue("returning: leave the world as soon as you are moved")
    s.w.console("/rebirth revive " + cam.name)
    leave_and_join("Leave the world at once and join again.")
    cam.until(mode="Survival", alive=True, timeout=20)
    s.note("Alive, no timer, no leash.")
    exile(s, radius=24)
    leave_and_join("In exile: leave the world and join again.")
    cam.until(mode="Survival", form="Exile", lives=0, timeout=20)
    s.shot("still in exile: timer and leash")


@scene("T10", "nothing hurts for 5 s after rising")
def t10(s):
    cam = s.camera
    use(s.w, "Drifter", **{"Time.Duration": "24h"})
    s.cue("rising as a zombie; hits of 2 every second from the start")
    s.last_death(cam)
    cam.until(alive=False)
    cam.until(alive=True, mode="Survival", timeout=20)
    for second in range(8):
        hit = s.w.trt(f"hurt {cam.name} 2")["received"]
        s.note(f"{second} s: {'hurt' if hit else 'protected'}, health {cam.state()['health']}")
        time.sleep(1)


@scene("T11", "three ghosts at once: frame rate")
def t11(s):
    use(s.w, "Ghost")
    s.weather("clearsky")
    s.do("Show the frame rate and note it.", "Ctrl+F3 or .debug fps")
    for name, dx, dz in (("Funia", 5, -3), ("Finn", 6, 0), ("Mira", 5, 3)):
        ghost_of(s, name, dx, dz)
    s.wear(s.camera, "game:gear-temporal")
    s.do("Face east. Frame rate with three wisps (other slot), then three echoes (gear in hand).", "keys 2 and 1")
    s.time("23:30")
    s.shot("three echoes at night")


@scene("T12", "0.10 rituals on a client: hint, hold (sound, motes, bar, end sound), aiming at a ghost, chooser, cooldown, rift")
def t12(s):
    cam = s.camera
    level(s)
    gear = "game:gear-temporal"
    # The test harness pins rituals at rifts for the Ghost preset; the preset itself has them next to the ghost.
    here = {"Time.Duration": "24h", "Ritual.Where": "NearPlayer", "Ritual.ReviveAt": "InPlace"}
    s.weather("clearsky")
    use(s.w, "Ghost", **here)
    s.wear(cam, gear)
    s.do("A gear is in the first hotbar slot; nobody is out of lives. Take it in hand, read its hint (above the hotbar) and its description in the inventory.", "key 1, then E and hover the gear")
    s.note("Expected: the vanilla hint only; the description says it can call back a friend, looking at the ghost.")
    funia = ghost_of(s, "Funia", dx=5, **here)
    s.do("Funia is a ghost 5 blocks east. Hold the gear again: 'Perform the ritual, looking at the ghost (1 waiting)'.", "key 2, then key 1")
    s.do("Walk 15 blocks west, away from Funia: the hint should say you are too far.", "hold S")
    s.do("Come back, look at Funia's wisp (in the air, not at the ground) and hold right mouse until the ritual completes. Rising sound, rust motes gathering on her, a bar, an end sound, a flash.", "hold right mouse")
    s.stand_in(f"/rebirth revive {funia.name}")
    funia.until(mode="Survival", alive=True, timeout=60)
    s.verify("the gear was taken", s.stand_ins or cam.state()["gears"] == 0, f"{cam.state()['gears']} gears")
    s.do("Was the gear taken? Did Funia rise where her ghost was, turned towards you?")
    s.back(funia)
    funia = ghost_of(s, "Funia", dx=5, dz=-2, **here)
    mira = ghost_of(s, "Mira", dx=5, dz=2, **here)
    s.wear(cam, gear)
    s.do("Two ghosts. Look at Mira (south of Funia) and hold the gear: Mira comes back, no chooser.", "key 1, hold right mouse at Mira")
    s.stand_in(f"/rebirth revive {mira.name}")
    mira.until(mode="Survival", alive=True, timeout=60)
    s.back(mira)
    mira = ghost_of(s, "Mira", dx=5, dz=2, **here)
    s.wear(cam, gear)
    s.do("Both are ghosts again. Hold the gear at the ground between them: a chooser opens. Close it with Esc; the gear stays.", "key 1, hold right mouse at the ground, Esc")
    s.verify("the gear stays after closing the chooser", cam.state()["gears"] == 1, f"{cam.state()['gears']} gears")
    s.back(funia, mira)
    use(s.w, "Ghost", **{**here, "Ritual.CooldownHours": 2})
    funia = ghost_of(s, "Funia", dx=5, **{**here, "Ritual.CooldownHours": 2})
    s.wear(cam, gear)
    s.do("A cooldown of 2 hours was just switched on: it must not count the rituals before. Bring Funia back.", "key 1, hold right mouse at her")
    s.stand_in(f"/rebirth revive {funia.name}")
    funia.until(mode="Survival", alive=True, timeout=60)
    s.lose(funia)
    s.wear(cam, gear)
    s.do("Funia is a ghost again. The hint names the cooldown and the hold does not start a ritual.", "key 1, look at the hint, try holding")
    s.back(funia)
    rift = {"Ritual.Where": "Rift", "Ritual.ReviveAt": "Caster"}
    use(s.w, "Rift", **rift)
    funia = ghost_of(s, "Funia", dx=5, **rift)
    s.w.trt("clearrifts")
    s.wear(cam, gear)
    s.do("Rituals at rifts now, no rift around. The hint says you are too far from a rift.", "key 1")
    s.w.trt(f"riftnear {cam.name} 4 1 0 3")
    s.do("A rift opened 4 blocks east of you. The hint changes; perform the ritual.", "look east, hold right mouse")
    s.stand_in(f"/rebirth revive {funia.name}")
    funia.until(mode="Survival", alive=True, timeout=60)
    s.note("Funia is back next to you.")
    s.w.trt("clearrifts")


@scene("T13", "a zombie with real input: weapons, tools, food, blocks, creatures")
def t13(s):
    cam = s.camera
    level(s)
    finn = s.bot("Finn")
    s.put(finn, 4, 0)
    use(s.w, "Drifter", **{"Time.Duration": "24h"})
    s.lose(cam, "Survival")
    s.age_revive()
    for item in ("game:knife-generic-flint", "game:torch-basic-lit-up"):
        try:
            s.wear(cam, item)
        except Exception as e:  # a wrong code should not end the session
            s.note(f"could not give {item}: {e}")
    s.do("You are a zombie. Look at what is in your hands and hotbar; try to use, place and throw things.", "right mouse, Q, scroll")
    s.do("Hit Finn (4 blocks east) bare-handed, then with something in hand.", "left mouse")
    s.do("Find or ask for a creature nearby and try to hit and interact with it.", "left and right mouse")
    s.back(cam)


@scene("T14", "Downed: a drifter downed (timer and Downed texts), then the last death after a Downed revive", mods=("downed",))
def t14(s):
    cam = s.camera
    level(s)
    use(s.w, "Drifter", **{"Time.Duration": "24h"})
    s.lose(cam, "Survival")
    use(s.w, "Ghost", **{"Lives.Count": "Downs"})
    time.sleep(3)
    s.cue("a drifter out of lives gets downed: Downed's texts and the timer together")
    s.w.trt(f"hurt {cam.name} 500")
    s.do("Look at the screen while downed: Downed's texts, the timer, anything overlapping?")
    s.w.console(f"/downed revive {cam.name}")
    s.back(cam)
    # Presets keep the lives section: with Downs left on, a death without a down would still give a respawn.
    use(s.w, "Ghost", **{"Lives.Count": "Deaths"})
    s.w.console(f"/rebirth setlives {cam.name} 1")
    cam.until(lives=1)
    s.cue("the last death after a Downed revive: no death screen, a ghost after 1.5 s")
    cam.kill()
    time.sleep(6)
    st = cam.state()
    s.verify("a ghost after the last death", st["mode"] == "Spectator" and st["lives"] == 0 and st["alive"],
             f"mode {st['mode']}, form {st['form']}, lives {st['lives']}, alive {st['alive']}")
    s.do("Are you a ghost (wisp, timer, leash)? Look around, then say you are done; the server stops after this.")


@scene("T15", "Don't Starve: back alone at a rift, revival without a gear for health, a gear offered to the rift")
def t15(s):
    cam = s.camera
    level(s)
    funia = s.bot("Funia")
    s.weather("clearsky")
    use(s.w, "DontStarve")
    s.w.trt("clearrifts")
    s.lose(cam)
    s.w.trt(f"riftnear {cam.name} 6 1 0 3")
    s.do("You are a ghost. A rift opened 6 blocks east. Fly into it and hang there: a bar fills, then you come back with "
         "2 health less (the health bar is shorter).", "fly east, stay in the rift")
    if s.stand_ins:
        s.w.trt(f"move {cam.name} 6 0 0")
    cam.until(mode="Survival", alive=True, timeout=120)
    s.verify("max health 13 after coming back alone", cam.state()["maxHealth"] == 13, cam.state()["maxHealth"])
    s.w.trt(f"wear {cam.name} game:gear-temporal")
    s.do("You stand at the rift with a gear. Its hint offers it to the rift (+2 health). Hold it: the bar is full again.", "key 1, hold right mouse")
    s.verify("max health 15 after the gear was offered", s.stand_ins or cam.state()["maxHealth"] == 15, cam.state()["maxHealth"])
    # Not in the rift: in Don't Starve a ghost hanging in one comes back alone.
    s.put(funia, 4, -4)
    s.lose(funia)
    s.w.trt(f"riftnear {cam.name} 4 1 0 3")
    s.do("Funia is a ghost by the rift (4 blocks east, 4 north of it). Take an empty slot: a line under the crosshair says you can call her "
         "back. Hold the right button without a gear until she rises.", "key 2, hold right mouse")
    s.stand_in(f"/rebirth revive {funia.name}")
    funia.until(mode="Survival", alive=True, timeout=60)
    s.verify("Funia came back with max health 13", s.stand_ins or funia.state()["maxHealth"] == 13, funia.state()["maxHealth"])
    s.w.trt("clearrifts")
    use(s.w, "Drifter", **{"Time.Duration": "24h"})
    s.lose(cam, "Survival")
    s.age_revive()
    health = cam.state()["maxHealth"]
    s.w.trt(f"riftnear {cam.name} 5 1 0 3")
    s.do("You are a drifter. A rift opened 5 blocks east. Walk into it and stand there: a bar fills, then you come back in "
         "your own body with 2 health less.", "walk east, stay in the rift")
    if s.stand_ins:
        s.w.trt(f"move {cam.name} 5 0 0")
    cam.until(form=None, mode="Survival", alive=True, timeout=120)
    s.verify("back in your own body, 2 max health less", cam.state()["form"] is None and cam.state()["maxHealth"] == health - 2,
             f"form {cam.state()['form']}, max health {cam.state()['maxHealth']} (was {health})")
    s.w.trt("clearrifts")


@scene("T16", "the drifter: look, crawl, thrown stones, zero stability on screen, real drifters at night, back to the seraph", mods=("unstable",))
def t16(s):
    cam = s.camera
    finn = s.bot("Finn")
    s.weather("clearsky")
    s.time("12:00")
    s.put(finn, 7, 0)
    use(s.w, "Drifter", **{"Time.Duration": "24h"})
    s.lose(cam, "Survival")
    s.age_revive()
    s.do("You are a drifter. Third person: look at yourself from all sides. Then first person: does anything block the view, "
         "do you miss the hands?", "F5 (twice back to first person), mouse")
    s.do("Camera height: your eyes are at a player's 1.7 blocks over a body about 1.35 high. Keep it, or lower the eyes and "
         "the collision box to the drifter? Say which.")
    s.do("Sneak, standing and walking: the drifter crawls.", "hold Shift, then Shift+W")
    s.verify("you are a drifter", cam.state()["form"] == "Drifter", cam.state()["form"])
    thrown = s.w.trt(f"stones {cam.name}")["total"]
    s.do("Finn stands 7 blocks east. Take the stones in your hotbar and throw at him the game's way (hold the right button, "
         "let go). Stones vanish after landing.", "the stones' key, hold right mouse")
    if s.stand_ins:
        s.w.trt(f"throw {cam.name}")
    s.verify("stones were thrown", s.w.trt(f"stones {cam.name}")["total"] > thrown,
             s.w.trt(f"stones {cam.name}")["total"] - thrown)
    health = cam.state()["health"]
    s.do("Temporal stability is at zero on your screen: the glitches, fog and sounds; the gear meter in the corner at zero; "
         "your health does not drop.", "look around for a minute")
    s.verify("instability took no health", cam.state()["health"] >= health, f"{health} -> {cam.state()['health']}")
    s.do("The timer at the top says 'Drifter: back to life in ...'.")
    s.time("23:00")
    for dx, dz in ((6, 3), (8, -3), (10, 0)):
        s.w.trt(f"spawn {cam.name} drifter-normal {dx} {dz}")
    s.do("Night, three drifters 6-10 blocks east. They neither attack, throw nor flee. Walk among them. Then hit one: does it "
         "fight back (that is allowed)?", "walk east, left mouse")
    s.time("12:00")
    s.w.console(f"/rebirth revive {cam.name}")
    cam.until(form=None, mode="Survival", alive=True, timeout=20)
    s.verify("back to life, no form left", cam.state()["form"] is None)
    s.do("Back to life: your own body again (skin, hair, clothes), stability on screen back to normal.", "F5")
    funia = zombie_of(s, "Funia", dx=4)
    s.do("Funia is a drifter 4 blocks east: look at her close up, standing still.", "F5 if you like")
    s.back(funia)


# ---------- F: the fixes of the session of 2026-12-06, one scene per group of changes ----------

@scene("F1", "rifts: lost health on the bar, a gear offered looking at the rift, revival without a gear, turned to the helper")
def f1(s):
    cam = s.camera
    level(s)
    funia = s.bot("Funia")
    s.put(funia, -6, 0)
    s.weather("clearsky")
    use(s.w, "DontStarve")
    s.w.trt("clearrifts")
    s.lose(cam)
    s.w.trt(f"riftnear {cam.name} 6 1 0 3")
    s.do("You are a ghost. Fly into the rift 6 blocks east and hang there until you come back.", "fly east, stay in the rift")
    if s.stand_ins:
        s.w.trt(f"move {cam.name} 6 0 0")
    cam.until(mode="Survival", alive=True, timeout=120)
    s.verify("max health 13 after coming back alone", cam.state()["maxHealth"] == 13, cam.state()["maxHealth"])
    s.do("The health bar keeps its full length; its last part (2 of 15) is purple: health lost for good.", "look at the health bar")
    s.w.trt("clearrifts")
    s.w.trt(f"riftnear {cam.name} 4 1 0 3")
    s.wear(cam, "game:gear-temporal")
    s.do("A rift 4 blocks east. Hold the gear looking at the ground beside it: nothing starts, a line says to look at the rift.",
         "key 1, hold right mouse at the ground")
    s.verify("the gear stays", cam.state()["gears"] == 1, f"{cam.state()['gears']} gears")
    s.do("Now look at the rift itself and hold: the gear goes, the bar is whole again (15) and the rift stays.", "hold right mouse at the rift")
    if s.stand_ins:
        s.w.trt(f"facerift {cam.name}")
        s.w.trt(f"gear {cam.name}")
    s.verify("max health 15 after the gear was offered", cam.state()["maxHealth"] == 15, cam.state()["maxHealth"])
    s.put(funia, 4, -4)
    s.lose(funia)
    s.do("Funia is a ghost 4 blocks north of the rift, not in it: she must not come back by herself. Empty slot, stand by the "
         "rift, hold the right button without a gear until she rises.", "key 2, hold right mouse")
    s.stand_in(f"/rebirth revive {funia.name}")
    funia.until(mode="Survival", alive=True, timeout=60)
    s.w.trt("clearrifts")
    use(s.w, "Ghost", **{"Time.Duration": "24h", "Ritual.Where": "NearPlayer", "Ritual.ReviveAt": "InPlace"})
    s.put(funia, 3, 0)
    s.lose(cam)
    s.w.trt(f"face {funia.name} {cam.name}")
    s.cue("Funia performs the ritual on you: you rise turned towards her")
    s.w.trt(f"face {funia.name} {cam.name}")
    s.w.trt(f"gear {funia.name}")
    cam.until(mode="Survival", alive=True, timeout=30)
    s.do("Do you face Funia (3 blocks east)?")


@scene("F2", "the drifter: eyes at a drifter's height, stones in the inventory thrown the game's way, swings at its pace")
def f2(s):
    cam = s.camera
    level(s)
    finn = s.bot("Finn")
    s.weather("clearsky")
    s.time("12:00")
    s.put(finn, 5, 0)
    use(s.w, "Drifter", **{"Time.Duration": "24h"})
    s.lose(cam, "Survival")
    s.age_revive()
    s.do("You are a drifter: your eyes are lower than a player's (a drifter's 1.3 blocks). Sneak: the view sinks smoothly to the "
         "crawl, and rises again.", "Shift, then let go")
    end = time.monotonic() + 8
    while s.w.trt(f"stones {cam.name}")["held"] < 1 and time.monotonic() < end:
        time.sleep(0.5)
    s.verify("stones in the inventory", s.w.trt(f"stones {cam.name}")["held"] >= 1, s.w.trt(f"stones {cam.name}"))
    thrown = s.w.trt(f"stones {cam.name}")["total"]
    s.do("A hotbar slot has loose stones of the rock here (up to 5, one more every 3 s). Take them and throw at Finn (5 east) "
         "the game's way: hold the right button, aim with the crosshair, let go. Landed stones vanish; you cannot pick them up.",
         "the stones' key, hold and let go right mouse")
    if s.stand_ins:
        s.w.trt(f"throw {cam.name}")
    s.verify("stones were thrown", s.w.trt(f"stones {cam.name}")["total"] > thrown, s.w.trt(f"stones {cam.name}")["total"] - thrown)
    s.do("Hit Finn bare-handed, clicking as fast as you can: about one swing in 0.7 s, each swing plays through, no restarts.",
         "an empty slot, click fast")
    s.w.console(f"/rebirth revive {cam.name}")
    cam.until(form=None, mode="Survival", alive=True, timeout=20)
    time.sleep(1.5)
    s.verify("the stones left with the drifter", s.w.trt(f"stones {cam.name}")["held"] == 0, s.w.trt(f"stones {cam.name}"))
    s.do("Back to life: eyes at a player's height again, no stones in the inventory.")


@scene("F3", "the barrier: bolts stay on the wall, no jumps or black smears, standing on its bottom, a zone's corner")
def f3(s):
    cam = s.camera
    level(s, 12)
    s.weather("clearsky")
    become(s, "Exile", "Afterlife", **{"Place.At": "Body", "Place.Radius": 8, "Return.DieAtEnd": "false"})
    s.do("A leash of 8 blocks. Walk into the wall, then along it: each bolt strikes in one place of the wall and stays there "
         "while you move; nothing slides along with you.", "W, then A or D")
    s.do("Stand at the wall for half a minute: it changes smoothly, no sudden jumps; no big black smears, no dotted haze.", "look at the wall")
    s.back(cam)
    level(s, 12)
    become(s, "Exile", "Afterlife", **{"Place.At": "Body", "Place.Radius": 6, "Return.DieAtEnd": "false"})
    floor = cam.state()["y"]
    s.cue("the ground under you goes: you fall onto the bottom of the barrier")
    s.box(cam, AIR, -9, -12, -9, 9, -1, 9)
    time.sleep(3)
    st = cam.state()
    s.verify("held up by the barrier", st["alive"] and floor - st["y"] < 8, f"{floor - st['y']:.1f} blocks down")
    s.do("You stand on the barrier with nothing under you. Walk around on it, jump, walk up its curve to the edge.", "W A S D, Space")
    s.back(cam)
    level(s, 12)
    finn = s.bot("Finn")
    s.put(finn, 0, 0)
    use(s.w, "Afterlife", **{"Place.At": "Zone", "Time.Duration": "24h", "Return.DieAtEnd": "false"})
    for dx, dz in ((0, 0), (16, 0), (-16, 16)):
        if (dx, dz) != (0, 0):
            s.put(finn, dx, dz, of=finn)
        s.w.trt("claim Finn afterlife 8 false")
    s.put(finn, 0, -16, of=finn)
    point(s, finn, "start")
    become(s, "Exile", "Afterlife", **{"Place.At": "Zone", "Return.DieAtEnd": "false"})
    s.do("An L-shaped zone (east and south of you). Walk into the inner corner, south-east of the middle, and look at both "
         "walls: bolts stay on their own wall; none run long and level across the other.", "W, D")
    s.w.console(f"/rebirth revive {cam.name}")
    cam.until(form=None, mode="Survival", alive=True, timeout=20)
    s.w.trt("unclaim")


@scene("F4", "Downed: a downed drifter lies and crawls like a drifter", mods=("downed",))
def f4(s):
    cam = s.camera
    level(s)
    use(s.w, "Drifter", **{"Time.Duration": "24h"})
    s.lose(cam, "Survival")
    use(s.w, "Ghost", **{"Lives.Count": "Downs"})
    time.sleep(3)
    s.cue("a drifter gets downed")
    s.w.trt(f"hurt {cam.name} 500")
    s.do("Downed as a drifter: lying low, and crawling when you move, as the drifter crawls. Look in third person too.", "W, F5")
    s.w.console(f"/downed revive {cam.name}")
    s.back(cam)
    use(s.w, "Ghost", **{"Lives.Count": "Deaths"})


@scene("F5", "Time.Offline off: the wait counts only the time in the game")
def f5(s):
    cam = s.camera
    level(s)
    become(s, "Ghost", **{"Time.Duration": "0.1h", "Time.Offline": "false"})
    s.do("A ghost for 6 minutes of time in the game. Note the timer, leave to the main menu, wait a minute, join the same "
         "server again (Multiplayer).", "Esc, Leave; Multiplayer, join")
    if not s.stand_ins:
        cam.until(alive=True, timeout=600)
    s.do("The timer shows about what it did when you left: the minute away did not count.")
    s.verify("still a ghost", cam.state()["mode"] == "Spectator", cam.state()["mode"])
    use(s.w, "Ghost", **{"Time.Offline": "true"})
    s.back(cam)


@scene("G1", "the second look: turned to the helper both ways, how back after death, purple bar, crawl view, swings in time")
def g1(s):
    cam = s.camera
    level(s)
    funia, finn = s.bot("Funia"), s.bot("Finn")
    s.weather("clearsky")
    s.time("12:00")
    use(s.w, "DontStarve")
    s.w.trt("clearrifts")
    s.lose(cam)
    s.do("You are a ghost. The chat says when you come back and the ways back here: a ritual at a rift, without a gear for "
         "health, alone in a rift.", "T to read the chat")
    s.w.trt(f"riftnear {cam.name} 4 1 0 3")
    s.do("Fly into the rift 4 blocks east and hang there: the bar fills with the ritual's rising sound; you come back.",
         "fly east, stay in the rift")
    if s.stand_ins:
        s.w.trt(f"move {cam.name} 4 0 0")
    cam.until(mode="Survival", alive=True, timeout=120)
    s.do("The end of the health bar (2 of 15) is purple.", "look at the health bar")
    s.w.trt("clearrifts")
    use(s.w, "Ghost", **{"Time.Duration": "24h", "Ritual.Where": "NearPlayer", "Ritual.ReviveAt": "InPlace"})
    # A bot's body shows the yaw its own client keeps, not the server's: whether the revived turns is seen from their own
    # view (the next step), never on a bot.
    s.put(funia, 3, 0)
    s.lose(cam)
    s.cue("Funia performs the ritual on you: you rise facing her")
    s.w.trt(f"face {funia.name} {cam.name}")
    s.w.trt(f"gear {funia.name}")
    cam.until(mode="Survival", alive=True, timeout=30)
    s.do("Do you face Funia (3 blocks east)?")
    s.back(funia)
    s.put(finn, 3, 0)
    use(s.w, "Drifter", **{"Time.Duration": "24h"})
    s.lose(cam, "Survival")
    s.age_revive()
    s.do("A drifter. Sneak: the view sinks and moves a little ahead, past the arms.", "hold Shift")
    s.do("Hold the left button on Finn (3 east): one blow a second, each with one whole swing, in time.", "an empty slot, hold left mouse")
    s.back(cam)


@scene("H1", "after 2026-12-08: drifter blows on fast clicks, the bare hand away from rifts, a gear's cost, back alone at a "
             "marked place, a gear offered anywhere")
def h1(s):
    cam = s.camera
    level(s)
    funia, finn = s.bot("Funia"), s.bot("Finn")
    s.weather("clearsky")
    s.time("12:00")
    s.w.trt("clearrifts")
    s.put(finn, 3, 0)
    use(s.w, "Drifter", **{"Time.Duration": "24h"})
    s.lose(cam, "Survival")
    s.age_revive()
    s.do("A drifter. Hit Finn (3 east) bare-handed, clicking as fast as you can: every blow comes with its swing, none "
         "without one.", "an empty slot, click fast")
    s.back(cam)

    ghostly = {"Time.Duration": "24h", "Ghost.Visible": "WispAndEcho", "Ritual.Where": "NearPlayer", "Ritual.ReviveAt": "InPlace",
               "Ritual.HealthCost": 2}
    use(s.w, "Ghost", **ghostly, **{"Ritual.NeedsGear": "false"})
    s.put(funia, 4, 0)
    s.lose(funia)
    s.do("Funia is a ghost 4 blocks east; no rift anywhere. Take an empty slot: a line says 'Hold the right button to call a "
         "player back (they lose 2 health)'. Look at her wisp and hold the right button until she rises.",
         "key 2, look at Funia, hold right mouse")
    s.stand_in(f"/rebirth revive {funia.name}")
    funia.until(mode="Survival", alive=True, timeout=60)
    s.verify("Funia came back with max health 13", s.stand_ins or funia.state()["maxHealth"] == 13, funia.state()["maxHealth"])

    use(s.w, "Ghost", **ghostly, **{"Ritual.GearPaysHealth": "true", "Ritual.Self": "FixedPlace", "Ritual.Offer": "Anywhere"})
    s.put(finn, 8, 0)
    point(s, finn, "self")
    s.lose(cam)
    s.do("You are a ghost. The chat says: a friend with a gear, each revival costs 2 health, and alone at the marked place. "
         "Finn stands on it (8 east). Fly down to his feet and stay there: you come back with 2 health less.", "T to read, then fly east")
    if s.stand_ins:
        cam.go_near(finn)
    cam.until(mode="Survival", alive=True, timeout=120)
    s.verify("max health 13 after coming back alone", cam.state()["maxHealth"] == 13, cam.state()["maxHealth"])
    finn.ask("/rebirth point clear self", "Place 'self' cleared")
    s.wear(cam, "game:gear-temporal")
    s.do("A gear in the first slot, nobody is waiting. Its line offers it for health (+2). Hold the right button on any "
         "block: a window asks what to do with the gear. Click 'Offer the gear: +2 health': the gear goes, the bar is whole.",
         "key 1, hold right mouse, click the button")
    if s.stand_ins:
        cam.gear_keep()
        cam.choose("offer")
    s.verify("max health 15 after the gear was offered", cam.state()["maxHealth"] == 15, cam.state()["maxHealth"])

    before = funia.state()["maxHealth"]
    s.put(funia, 4, 0)
    s.lose(funia)
    s.wear(cam, "game:gear-temporal")
    s.do("Funia is a ghost again (4 east). With the gear in hand the line adds '(they lose 2 health)'. Perform the ritual "
         "on her: she rises.", "key 1, look at Funia, hold right mouse, pick her")
    if s.stand_ins:
        cam.gear_keep()
        cam.choose(funia.name)
    funia.until(mode="Survival", alive=True, timeout=60)
    s.verify("the gear cost Funia 2 more", funia.state()["maxHealth"] == before - 2, f"{funia.state()['maxHealth']} (was {before})")


# ---------- the mod page ----------

@scene("M1", "last death, wisp, a friend with a gear, the echo, ritual, back")
def m1(s):
    funia = s.bot("Funia")
    use(s.w, "Ghost", **{"Ghost.Visible": "WispAndEcho", "Time.Duration": "24h", "Ritual.Where": "NearPlayer", "Ritual.ReviveAt": "InPlace"})
    s.weather("clearsky")
    s.time("19:00")
    s.put(funia, 5, 0)
    s.wear(s.camera, "game:gear-temporal")
    s.do("Face east, Funia in the middle of the picture; empty slot 2 in hand.", "key 2")
    s.cue("recording: Funia dies, becomes a wisp")
    s.last_death(funia)
    funia.until(mode="Spectator", alive=True, timeout=10)
    s.do("Take the gear: the echo with the name Funia.", "key 1")
    s.do("The ritual, looking at the ground in front of the echo.", GEAR_USE)
    if s.stand_ins and not s.camera.gear():
        raise Failed("the ritual did not work")
    s.stand_in(f"/rebirth revive {funia.name}")
    funia.until(mode="Survival", alive=True, timeout=60)
    s.note("Funia is back on the spot. Stop after 2 s.")


@scene("M2", "four shots of 2 s: Ghost, Zombie, Exile, Ban")
def m2(s):
    s.weather("clearsky")
    funia = ghost_of(s, dx=4)
    s.time("19:00")
    s.wear(s.camera, "game:gear-temporal")
    s.do("Face east, gear in hand.", "key 1")
    s.shot("Ghost, 2 s")
    s.back(funia)
    funia = zombie_of(s, dx=3)
    s.time("19:00")
    s.do("Empty hand, face east.", "key 2")
    s.shot("Zombie, 2 s")
    s.back(funia)
    exile(s, radius=24)
    s.time("12:00")
    s.do("Walk to the edge.", "hold W")
    s.shot("Exile: leash and timer, 2 s")
    s.back(s.camera)
    use(s.w, "Timeout")
    s.last_death(s.camera)
    time.sleep(3)
    s.do("You were thrown out. Join again: the join screen says until when. Record it with x11grab, not .vrec.", "Multiplayer, join")
    s.shot("Ban, 2 s")
    s.w.console("/rebirth revive " + s.camera.name)
    s.do("Join again: the ban is lifted.", "join")
    if s.stand_ins:
        s.camera.join()


@scene("M3", "a gear gives a life, lives on the death screen")
def m3(s):
    use(s.w, "Ghost")
    s.time("12:00")
    s.w.console(f"/rebirth setlives {s.camera.name} 2")
    s.wear(s.camera, "game:gear-temporal")
    s.do("Gear in hand, look at the ground.", "key 1")
    s.shot("using the gear")
    s.do("Use it.", GEAR_USE)
    if s.stand_ins:
        s.camera.gear()
    s.camera.until(lives=3, timeout=30)
    s.cue("dying")
    s.camera.kill()
    s.camera.until(alive=False, lives=2)
    s.do("The death screen says 2 lives. Press Respawn after 2 s.", "click Respawn")
    time.sleep(3 if s.stand_ins else 0)
    s.camera.respawn()
    s.camera.until(alive=True, timeout=60)


@scene("M4", "exile: walking to the edge, the leash flares, timer on top")
def m4(s):
    s.weather("clearsky")
    exile(s, radius=24)
    s.time("17:30")
    s.do("Face east, about 10 blocks from the edge.", "hold W about 3 s")
    s.shot("walk into the edge, 5 s")


def point(s, who, name):
    s.w.console(f"/player {who.name} privilege grant temporalrebirth.points")
    time.sleep(0.5)
    who.ask(f"/rebirth point set {name}", f"Place '{name}' marked")


def exile(s, radius):
    """The camera player in a marked place 300 blocks away."""
    finn = s.bot("Finn")
    finn.go(300, 0, 0)
    time.sleep(2)
    s.put(finn, 0, 0, of=finn)
    point(s, finn, "start")
    become(s, "Exile", "Afterlife", **{"Place.Radius": radius, "Return.DieAtEnd": "false"})
    state = s.camera.state()
    if state["form"] != "Exile" or state["leash"] is None or state["seconds"] < 0:
        raise Failed(f"not in exile: {state['form']} {state['leash']} {state['seconds']}")


# W1-W18, for the wiki, go here as further @scene functions.

CLIENT = Path.home() / ".var/app/at.vintagestory.VintageStory/trt-client"
REPO = Path(__file__).resolve().parent.parent.parent


def install_guide():
    """Builds test/guide and puts it into the test client's Mods: the step in the corner of the game, End, chat notes."""
    guide = REPO / "test/guide"
    game = os.environ.get("VINTAGE_STORY")
    dotnet = shutil.which("dotnet") or str(Path.home() / ".dotnet/dotnet")
    subprocess.run([dotnet, "build", "-c", "Release", "-v", "q"], cwd=guide, check=True, env={**os.environ, "VINTAGE_STORY": game})
    (CLIENT / "Mods").mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(CLIENT / "Mods/trtguide.zip", "w") as z:
        for name in ("modinfo.json", "trtguide.dll"):
            z.write(guide / "bin/mod" / name, name)
    # The mod itself, as just built: the client loads its own copy (same file name across builds), and an old one there
    # once made a whole session test the previous build on the client side.
    built = harness.newest(REPO / "dist", "temporalrebirth")
    for old in (CLIENT / "Mods").glob("temporalrebirth_*.zip"):
        old.unlink()
    shutil.copy2(built, CLIENT / "Mods" / built.name)
    if (CLIENT / "Mods" / built.name).read_bytes() != built.read_bytes():
        sys.exit("the client's copy of the mod differs from the build")


def others_running():
    """Servers and test runs that are not ours: the laptop has no memory for both."""
    own = {process.proc.pid for process in harness.RUNNING}
    for line in subprocess.run(["ps", "-eo", "pid,args"], capture_output=True, text=True).stdout.splitlines()[1:]:
        pid, program, *rest = line.split()
        server = program.endswith("dotnet") and any(a.endswith("VintagestoryServer.dll") for a in rest)
        tests = program.endswith(("python3", "python")) and any(a.endswith("test/run.py") for a in rest)
        if (server or tests) and int(pid) not in own:
            return True
    return False


STEPS = Path(os.environ["TRT_WORK"]) / "steps.json"


def launch_client():
    """The test client on this desktop, already connecting; the tester only has to play. TRT_DISPLAY=7 puts it on a
    display of test/scenes/gpu-display.sh instead (for trying the session without a person)."""
    if os.environ.get("TRT_DISPLAY"):
        import auto
        return auto.Client(auto.Display(int(os.environ["TRT_DISPLAY"]), True)).proc
    log = open(Path(os.environ["TRT_WORK"]) / "client.log", "w")
    # Its own session bus: without one (a terminal outside the desktop, an agent) flatpak finds no document portal.
    return subprocess.Popen(["dbus-run-session", "--", "flatpak", "run", "at.vintagestory.VintageStory", "--dataPath", str(CLIENT), "--connect", f"127.0.0.1:{PORT}"],
                            stdout=log, stderr=subprocess.STDOUT, start_new_session=True)


def stop_client(client):
    if client and client.poll() is None:
        import signal
        try:
            os.killpg(client.pid, signal.SIGTERM)
            client.wait(15)
        except Exception:
            pass


def tail(path, lines=300):
    try:
        return "\n".join(Path(path).read_text(encoding="utf8", errors="replace").splitlines()[-lines:]) + "\n"
    except OSError as e:
        return f"({e})\n"


def reporter(stage_of):
    """What goes into a report folder besides the tester's words: the screenshot, everyone's state, the config, the logs."""
    def report(folder, reply):
        stage = stage_of()
        shot = Path(reply.get("Shot") or "")
        if shot.name and shot.exists():
            shutil.move(str(shot), folder / "screen.png")
        state = {"reply": reply, "time": time.strftime("%H:%M:%S")}
        if stage:
            people = [stage.camera, *stage.bots.values()] if stage.camera else list(stage.bots.values())
            state["people"] = {who.name: who.state() for who in people}
            state["registry"] = stage.w.trt("registry")
            if stage.w.config_path.exists():
                (folder / "config.json").write_text(stage.w.config_path.read_text(encoding="utf8"), encoding="utf8")
            (folder / "server.log").write_text(tail(stage.w.dir / "server.log"), encoding="utf8")
        (folder / "state.json").write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf8")
        (folder / "client.log").write_text(tail(CLIENT / "Logs/client-main.log"), encoding="utf8")
        print(f"       report saved in {folder}", flush=True)
    return report


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("names", nargs="*")
    options.add_argument("--check", action="store_true")
    options.add_argument("--list", action="store_true")
    options.add_argument("--no-build", action="store_true")
    options.add_argument("--session", action="store_true",
                         help="a manual session: check the scenes first, then start the client here and keep it connected")
    options.add_argument("--no-check", action="store_true", help="a session without the check by bots first (a restart mid-session)")
    options.add_argument("--from", dest="start", default="", help="resume at a scene or a step: T16 or T16.3")
    args = options.parse_args()
    if args.list or not args.names:
        for name, (_, about, mods) in SCENES.items():
            print(f"{name:4} {about}" + (f"  (server with {', '.join(mods)})" if mods else ""))
        return 0
    unknown = [n for n in args.names if n not in SCENES]
    if unknown:
        sys.exit("no such scene: " + ", ".join(unknown))
    start_scene, _, start_step = args.start.partition(".")
    if start_scene and start_scene not in args.names:
        sys.exit(f"--from {args.start}: {start_scene} is not among the scenes")
    names = args.names[args.names.index(start_scene):] if start_scene else args.names
    if others_running():
        sys.exit("a test server or test/run.py is already running; not starting another one")
    if not args.no_build:
        harness.build()
    if args.session and not args.check and not args.no_check:
        print("Checking the scenes without a client first…", flush=True)
        checked = subprocess.run([sys.executable, __file__, "--check", "--no-build", *names])
        if checked.returncode:
            sys.exit("a scene fails without a client; fix it before the session")
    guide, client = None, None
    if not args.check:
        install_guide()
        guide = Guide(CLIENT / "guide", REPO / "docs/sessions" / time.strftime("%Y-%m-%d") / "notes.md")
        print(f"Test guide installed in the client; notes go to {guide.notes}", flush=True)
    counts = json.loads(STEPS.read_text(encoding="utf8")) if STEPS.exists() else {}
    stage, failed, step_counts = None, [], {}
    if guide:
        guide.on_report = reporter(lambda: stage)
    try:
        index = 0
        while index < len(names):
            name = names[index]
            if args.check and others_running():
                print("stopping: other test servers were started")
                break
            play, about, mods = SCENES[name]
            if stage is None or stage.mods != mods:
                if stage:
                    stage.stop()
                stop_client(client)
                stage = Stage(args.check, mods)
                stage.guide, stage.counts = guide, step_counts
                if args.session and not args.check:
                    client = launch_client()
                stage.wait_for_camera()
            print(f"\n=== {name}: {about} ===", flush=True)
            stage.number, stage.scene, stage.about = 0, name, about
            stage.resume_at = int(start_step) if name == start_scene and start_step.isdigit() else 0
            if guide:
                guide.progress = {"sceneIndex": index + 1, "sceneCount": len(names), "total": counts.get(name, 0)}
                guide.show(scene=name, about=about, number=0, kind="wait")
            began = time.monotonic()
            try:
                stage.reset()
                stage.put(stage.camera, 0, 0)
                play(stage)
                print(f"=== {name} done in {time.monotonic() - began:.0f} s ===", flush=True)
            except SceneControl as e:
                print(f"=== {name}: {e.kind} asked by the tester ===", flush=True)
                if e.kind == "redo":
                    start_step = ""  # a redo plays the whole scene, also the steps --from passed over
                    continue
            except Failed as e:
                failed.append(name)
                print(f"=== {name} FAILED: {e} ===", flush=True)
                if guide:
                    guide.auto(name, f"the scene stopped: {e}")
            index += 1
        if args.check:
            STEPS.write_text(json.dumps({**counts, **step_counts}), encoding="utf8")
    finally:
        if stage and not args.check:
            # Whoever plays should see the end of the last step before the server goes away.
            if guide:
                guide.handle_reports()
                guide.progress = {}
                done = guide.show(scene="", about="", number=0, kind="do", text="All scenes done. End stops the server.")
                try:
                    guide.wait(done, "\nAll scenes done. [Enter or End stops the server] ")
                except SceneControl:
                    pass
                guide.handle_reports()
                guide.summary()
            else:
                try:
                    input("\nAll scenes done. [Enter stops the server] ")
                except (EOFError, KeyboardInterrupt):
                    pass
        if stage:
            stage.stop()
        stop_client(client)
        harness.kill_everything()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
