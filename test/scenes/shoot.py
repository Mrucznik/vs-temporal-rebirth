#!/usr/bin/env python3
"""M and W scenes on a GPU display, one client for many scenes (the pattern of auto.pilot_realtime).

    test/scenes/gpu-display.sh start 7
    TRT_GPU=1 test/scenes/shoot.py M1 W5 W6 --display 7            (scenes that need no extra mod)
    TRT_GPU=1 test/scenes/shoot.py W2 W3A --display 7 --downed     (server and client with the Downed mod)
    TRT_GPU=1 test/scenes/shoot.py D3 --display 7                  (temporal stability and hostile creatures on)

Each scene stages itself from data (a preset, options, who stands where) and a few steps, records with x11grab and
leaves NAME.gif, NAME.mkv and NAME.png (contact sheet) in the folder of its group. Never touches another display.
"""
import argparse, base64, contextlib, json, math, signal, sys, time
from pathlib import Path

import auto, clip
from auto import GROUND, LEVEL, Client, Display, Follow, Sink, aim, close_dialogs, dismiss_intro, film, glide, join, log, restore_screen, stroll
from play import meadow, point
from stage import AIR, GRASS, STONE, Camera, Failed, Stage, harness, use

VIDEOS = Path.home() / "Videos/temporal-rebirth"
RAW = Path.home() / ".cache/trt-gifs/raw"
SCENES = {}
RESULTS = []
# Where the Respawn button of the death screen is (checked on a screenshot of the death screen).
RESPAWN = (640, 400)

DUSK = "18:45"


# The saved setting 'block name overlay' was left off by earlier runs; this run keeps it off while recording and switches it
# on again at the end (the player's original state).
BLOCKINFO_NOW_OFF = True


def tidy(d):
    """Like auto.clean_screen, but the block overlay is already off (see above)."""
    changed = {"minimap": d.minimap_visible(), "blockinfo": True}
    if changed["minimap"]:
        d.key("F6")
        time.sleep(1)
    d.key("ctrl+b")
    time.sleep(1)
    return changed


def tip_off(d):
    """Holding K opens the intro dialog and removes the start tip for this session; Close (not 'never show again')."""
    d.x("keydown", "k")
    time.sleep(1.6)
    d.x("keyup", "k")
    dismiss_intro(d, 3)


def scene(name, folder, mods=(), trim=(0.4, 0.5)):
    def add(f):
        SCENES[name] = (f, folder, mods, trim)
        return f
    return add


class Ctx:
    def __init__(self, s, d):
        self.s, self.d, self.cam = s, d, s.camera
        self.cleaned, self.relaunch = {}, False
        self.started, self.captions = time.monotonic(), []

    # ---------- staging ----------

    def base(self, preset="Ghost", clock=DUSK, people=("Funia",), dist=6, mow=12, **config):
        """Fresh world state, a mown meadow, the settings, the people and the time. The first of `people` stands `dist`
        blocks in front of the camera; the camera looks level with an empty hand."""
        s, d = self.s, self.d
        s.reset()
        meadow(s)
        use(s.w, preset, **{"Time.Duration": "24h", **config})
        for name in people:
            s.bot(name)
        for name, bot in s.bots.items():
            if name not in people:
                s.beside(bot, self.cam, 80, 0, 80)
        s.box(self.cam, GRASS, -mow, -3, -mow, mow, -1, mow)
        s.box(self.cam, AIR, -mow, 0, -mow, mow, 6, mow)
        d.key("2")
        time.sleep(1.5)
        close_dialogs(d)
        s.weather("clearsky")
        tip_off(d)
        self.type(".clearchat", 0.8)
        first = None
        if people:
            first = s.bots[people[0]]
            s.arrive(first, f"front {first.name} {self.cam.name} {dist}")
            a, c = first.state(), self.cam.state()
            if abs(a["y"] - c["y"]) > 0.5:
                s.beside(first, self.cam, round(a["x"] - c["x"]), 0, round(a["z"] - c["z"]))
        s.time(clock)
        aim(s, d, LEVEL)
        return first

    def vectors(self):
        """Unit vector from the camera to where it looks (found with a bot put in front of it) and the one to its right."""
        s = self.s
        probe = s.bot("Finn")
        s.arrive(probe, f"front Finn {self.cam.name} 6")
        a, c = probe.state(), self.cam.state()
        vx, vz = a["x"] - c["x"], a["z"] - c["z"]
        n = math.hypot(vx, vz) or 1
        self.last_vectors = (vx / n, vz / n), (-vz / n, vx / n)
        return self.last_vectors

    def place(self, bot, ahead, side=0.0, up=0):
        """A bot `ahead` blocks in front of the camera and `side` to the right of the view."""
        (fx, fz), (sx, sz) = self.vectors()
        self.s.beside(bot, self.cam, round(fx * ahead + sx * side), up, round(fz * ahead + sz * side))

    def gears(self, n):
        if self.cam.state()["gears"] < n:
            self.s.wear(self.cam, "game:gear-temporal")

    def lose(self, bot, lives=1):
        self.s.w.console(f"/rebirth setlives {bot.name} {lives}")
        bot.until(lives=lives)
        bot.kill()

    def make_ghost(self, bot):
        self.lose(bot)
        bot.until(mode="Spectator", alive=True, lives=0, timeout=20)

    # ---------- the screen ----------

    def type(self, text, pause=1.2):
        d = self.d
        d.key("t")
        time.sleep(0.6)
        d.x("type", "--delay", "35", text)
        time.sleep(0.5)
        d.key("Return")
        time.sleep(pause)

    def hold_gear(self, until, seconds=8, look=None):
        """Gear in hand, looking at the ground (or `look`): hold the right button until `until()` or time is out."""
        s, d = self.s, self.d
        aim(s, d, GROUND if look is None else look, 0.04)
        # Scroll Lock stands in for the right button (test/recorder): a real right click frees the pointer on this display.
        d.x("keydown", "Scroll_Lock")
        end = time.monotonic() + seconds
        try:
            while time.monotonic() < end and not until():
                time.sleep(0.25)
        finally:
            d.x("keyup", "Scroll_Lock")
        return until()

    def respawn(self):
        """Clicks Respawn on the death screen until the player is alive."""
        d = self.d
        for _ in range(8):
            if self.cam.state()["alive"]:
                break
            d.x("mousemove", *RESPAWN, "click", "1")
            time.sleep(1.5)
        d.x("mousemove", auto.WIDTH // 2, auto.HEIGHT // 2)
        self.cam.until(alive=True, timeout=20)

    @contextlib.contextmanager
    def recording(self, name, folder, trim=(0.4, 0.5), intro=True):
        RAW.mkdir(parents=True, exist_ok=True)
        file = RAW / f"{name}-{time.strftime('%H%M%S')}.mkv"
        # The intro dialog can pop up after a death or a respawn; never film it. intro=False where brown ground fills the
        # middle of the screen: intro_open takes it for the dialog, and the click meant for its button lands in the world.
        if intro:
            dismiss_intro(self.d, 1)
        self.d.close_menu()
        recorder = self.film(file)
        time.sleep(0.8)
        try:
            yield
        finally:
            recorder.communicate(b"q", timeout=30)
            self.finish(name, folder, file, trim)

    def film(self, file):
        recorder = film(self.d, file, Sink.NAME)
        self.started, self.captions = time.monotonic(), []
        return recorder

    def caption(self, en, pl, seconds=2.5):
        """A short line put on the video from now on, instead of the chat (hidden while recording): a few words that
        say what the picture cannot. Longer text belongs under the video."""
        self.captions.append({"at": round(time.monotonic() - self.started, 2), "for": seconds, "en": en, "pl": pl})

    def chat(self, shown):
        """The chat is drawn only in clips about commands."""
        self.type(".recchat " + ("show" if shown else "hide"), 0.5)

    def finish(self, name, folder, file, trim):
        out = VIDEOS / folder
        out.mkdir(parents=True, exist_ok=True)
        clip.OUT = out
        before = set(out.iterdir())
        ok = clip.report(file, name, trim=trim, captions=self.captions)
        loud = clip.run("ffmpeg", "-hide_banner", "-i", file, "-map", "0:a:0?", "-af", "volumedetect", "-f", "null", "-").stderr
        peak = next((float(l.split(":")[1].split()[0]) for l in loud.splitlines() if "max_volume" in l), None)
        log(f"{name}: sound peak {peak} dB" if peak is not None and peak > -60 else f"{name}: NO SOUND in the recording")
        for f in [f for f in out.iterdir() if f not in before and f.name.startswith(name + "-")]:
            f.replace(out / (name + f.suffix))
        captions = out / f"{name}.captions.json"
        if self.captions:
            captions.write_text(json.dumps(self.captions, ensure_ascii=False, indent=1), encoding="utf8")
        else:
            captions.unlink(missing_ok=True)
        gif = out / f"{name}.gif"
        info = clip.measure(gif) if gif.exists() else None
        RESULTS.append((name, str(gif), round(gif.stat().st_size / 1e6, 1) if gif.exists() else 0, round(info["seconds"], 1) if info else 0, ok))
        clip.OUT = VIDEOS / "test"


# ---------- shared flows ----------

def revive_by_gear(c, name, folder, *, people=("Funia",), config=None, clock=DUSK, dist=6, before=None, after=2.5, trim=(0.8, 1.0), hold=8, fly=True, look=None,
                   ritual=("Ritual: hold the gear", "Rytuał: przytrzymaj zębatkę")):
    """The pilot: the last death, a ghost, the gear, the ritual, the way back. Used by M1, W15, W16."""
    s, d = c.s, c.d
    funia = c.base(people=people, dist=dist, clock=clock, **(config or {}))
    c.gears(1)
    if before:
        before(c, funia)
    (fx, fz), (sx, sz) = c.vectors()
    # The probe bot of vectors() stands in the picture; Finn leaves it.
    away(c, "Finn")
    d.key("2")
    time.sleep(1)
    aim(s, d, LEVEL)
    with c.recording(name, folder, trim):
        time.sleep(0.6)
        c.make_ghost(funia)
        c.caption("Last life lost: a ghost", "Ostatnie życie: duch")
        time.sleep(0.8)
        if fly:
            glide(s, funia, sx * 2.5, 2.5, sz * 2.5, 1.8)
        d.key("1")
        c.caption("A gear in hand shows the echo", "Z zębatką w ręce widać echo")
        time.sleep(0.8)
        if fly:
            glide(s, funia, -sx * 2.5, -2.5, -sz * 2.5, 1.6)
            time.sleep(0.3)
        done = lambda: funia.state()["mode"] == "Survival" and funia.state()["alive"]
        # hold=0: no mouse at all. On the GPU display a held right button frees the pointer instead of using the gear
        # (Xwayland), which leaves seconds of a cursor and an open chat in the picture; the helper does the ritual.
        c.caption(*ritual, seconds=3)
        if hold <= 0:
            aim(s, d, look if look is not None else LEVEL, 0.04)
            time.sleep(1.2)
            s.w.trt("gear " + c.cam.name)
        elif not c.hold_gear(done, hold, look):
            log(f"{name}: the held gear did nothing; the helper does the ritual")
            s.w.trt("gear " + c.cam.name)
        funia.until(mode="Survival", alive=True, timeout=30)
        c.caption("Back to life", "Z powrotem wśród żywych")
        aim(s, d, LEVEL, 0.04)
        time.sleep(after)
    d.key("2")
    return funia


def away(c, name):
    """Finn (the probe of vectors) is moved out of the picture: behind the camera. Sent far away, the client sometimes
    never heard of the move and kept drawing him where he stood."""
    (fx, fz), _ = getattr(c, "last_vectors", None) or c.vectors()
    c.s.beside(c.s.bots[name], c.cam, round(-fx * 12), 0, round(-fz * 12))


# ---------- M: the mod page ----------

# The Ghost preset as players get it: rituals next to the ghost (the harness pins rituals at rifts for old scenarios), and
# the gear held looking at the wisp, so the motes gather on it.
GHOST_RITUALS = {"Ritual.Where": "NearPlayer", "Ritual.ReviveAt": "InPlace"}


@scene("M1", "modpage")
def m1(c):
    revive_by_gear(c, "M1", "modpage", config=GHOST_RITUALS, look=LEVEL)


@scene("M2", "modpage", trim=(0.0, 0.0))
def m2(c):
    s, d = c.s, c.d
    # Ghost: the echo, close, gear in hand.
    funia = c.base(dist=4)
    c.gears(1)
    c.make_ghost(funia)
    s.arrive(funia, f"front Funia {c.cam.name} 4")
    d.key("1")
    time.sleep(1.5)
    aim(s, d, LEVEL)
    with c.recording("M2-ghost", "modpage", (0, 0)):
        time.sleep(2.2)
    d.key("2")
    # Zombie.
    funia = c.base("Drifter", dist=3)
    s.lose(funia, "Survival")
    s.age_revive()
    s.time(DUSK)
    s.arrive(funia, f"front Funia {c.cam.name} 3")
    aim(s, d, LEVEL)
    with c.recording("M2-drifter", "modpage", (0, 0)):
        c.caption("A drifter after the last life", "Dryfter po ostatnim życiu", 2.2)
        time.sleep(2.2)
    s.back(funia)
    # Exile: the camera at the edge of its place.
    # Open, flat ground well past the edge, so nothing hides the barrier; the camera walks the 16 blocks to it and stays.
    c.base("Afterlife", clock="17:30", mow=44, **{"Place.At": "Body", "Place.Radius": 16, "Return.DieAtEnd": "false"})
    s.lose(c.cam, "Survival")
    time.sleep(2)
    d.x("keydown", "w")
    d.x("keydown", "ctrl")
    try:
        time.sleep(3.2)
        with c.recording("M2-exile", "modpage", (0, 0)):
            c.caption("Exile: the barrier holds you in", "Wygnanie: bariera nie wypuszcza", 2.2)
            time.sleep(2.2)
    finally:
        d.x("keyup", "ctrl")
        d.x("keyup", "w")
    s.back(c.cam)


@scene("M2B", "modpage")
def m2_ban(c):
    """Ban: the camera is thrown out and the screen says until when; a new client is started afterwards."""
    s, d = c.s, c.d
    c.base("Timeout", people=())
    s.w.console(f"/rebirth setlives {c.cam.name} 1")
    c.cam.until(lives=1)
    RAW.mkdir(parents=True, exist_ok=True)
    file = RAW / f"M2-ban-{time.strftime('%H%M%S')}.mkv"
    recorder = c.film(file)
    try:
        time.sleep(1)
        c.cam.kill()
        time.sleep(5)
        d.shot("ban-screen")
    finally:
        recorder.communicate(b"q", timeout=30)
    c.finish("M2-ban", "modpage", file, (0.0, 0.0))
    s.w.console(f"/rebirth revive {c.cam.name}")
    c.relaunch = True


@scene("M3", "modpage")
def m3(c):
    s, d = c.s, c.d
    c.base(people=(), clock="12:00", **{"Lives.PerGear": 1, "Lives.Max": -1})
    s.w.console(f"/rebirth setlives {c.cam.name} 2")
    c.cam.until(lives=2)
    c.gears(1)
    d.key("1")
    time.sleep(1)
    with c.recording("M3", "modpage"):
        time.sleep(1)
        c.hold_gear(lambda: c.cam.state()["lives"] == 3, 8)
        c.caption("The gear is used up: +1 life", "Zębatka zużyta: +1 życie")
        time.sleep(2)
        c.cam.kill()
        c.cam.until(alive=False, lives=2)
        c.caption("The death screen shows lives left", "Ekran śmierci pokazuje życia", 4)
        time.sleep(4.5)
        d.shot("death-screen")
    c.respawn()
    d.key("2")


def graveyard(c, cx, cz, r, keep=()):
    """A graveyard as the afterlife: square, `r` blocks from its middle (cx, cz blocks from the camera, the world's axes)
    to the graves' edge. Leaf litter, a gravel path, rows of graves (bony soil, a headstone of skulls in cobble), bones
    lying about, a drystone wall round it and lit pillars at its corners. Nothing is put on the line the camera looks
    along nor near `keep` (offsets of people), so runs and the view stay free."""
    s, cam = c.s, c.cam.name
    (fx, fz), _ = getattr(c, "last_vectors", None) or c.vectors()
    box = lambda code, x1, y1, z1, x2=None, y2=None, z2=None: s.w.trt(
        f"box {cam} game:{code} {x1} {y1} {z1} {x1 if x2 is None else x2} {y1 if y2 is None else y2} {z1 if z2 is None else z2}")

    def free(x, z):
        t = max(0.0, x * fx + z * fz)
        if math.hypot(x - fx * t, z - fz * t) < 2:
            return False
        return all(math.hypot(x - a, z - b) >= 2 for a, b in keep)

    w = r + 2
    box("forestfloor-1", cx - w - 2, -1, cz - w - 2, cx + w + 2, -1, cz + w + 2)
    box("gravel-granite", cx - w, -1, cz, cx + w, -1, cz)
    for row in (-1, 1):
        for gx in range(cx - r + 1, cx + r, 3):
            z0 = cz + row * 2
            spots = [(gx, z0), (gx, z0 + row), (gx, z0 + 2 * row)]
            if all(free(x, z) for x, z in spots):
                box("bonysoil", gx, -1, z0, gx, -1, z0 + row)
                box("cobbleskull-granite", gx, 0, z0 + 2 * row)
    for i, (x, z) in enumerate([(cx - r + 2, cz + 1), (cx + r - 3, cz - 1), (cx + 2, cz + r - 1), (cx - 3, cz - r + 1)]):
        if free(x, z):
            box("bonyremains-cowskull-up" if i % 2 == 0 else "bonyremains-ribcage", x, 0, z)
    # The wall: n is -z, e is +x; the corners turn, the rest runs straight.
    for x in range(cx - w, cx + w + 1):
        for z, side in ((cz - w, "n"), (cz + w, "s")):
            kind = "ew" if cx - w < x < cx + w else ("es" if (x, side) == (cx - w, "n") else "sw" if side == "n" else "ne" if x == cx - w else "nw")
            box(f"drystonefence-granite-{kind}-free", x, 0, z)
    box("drystonefence-granite-ns-free", cx - w, 0, cz - w + 1, cx - w, 0, cz + w - 1)
    box("drystonefence-granite-ns-free", cx + w, 0, cz - w + 1, cx + w, 0, cz + w - 1)
    for x in (cx - w - 1, cx + w + 1):
        for z in (cz - w - 1, cz + w + 1):
            box("cobbleskull-granite", x, 0, z, x, 1, z)
            box("torch-basic-lit-up", x, 2, z)
    s.weather("mediumhaze")


@scene("M4", "modpage")
def m4(c):
    s, d = c.s, c.d
    c.base("Afterlife", clock="17:30", mow=28, people=(), **{"Place.At": "Body", "Place.Radius": 10, "Return.DieAtEnd": "false"})
    c.vectors()
    away(c, "Finn")
    graveyard(c, 0, 0, 9)
    s.lose(c.cam, "Survival")
    time.sleep(2)
    close_dialogs(d)
    # An empty slot again after the death: the arm stays raised otherwise.
    d.key("2")
    time.sleep(0.5)
    aim(s, d, LEVEL)
    # As in M5: from behind, the exile among the graves.
    third_person(d)
    with c.recording("M4", "modpage", intro=False):
        time.sleep(0.6)
        c.caption("The exile plays on, in the afterlife", "Wygnaniec gra dalej, ale w zaświatach", 3.5)
        time.sleep(2.6)
        c.caption("The barrier: no way out until the time is up", "Bariera: nie wyjdziesz przed czasem", 4)
        run_to_edge(d, 3.4)
        log(f"M4: after the run {c.cam.state()}")
        time.sleep(2)
    first_person(d)
    s.back(c.cam)


def in_parts(c, name, folder, parts, trim=(0.4, 0.5)):
    """One clip made of several recordings: `parts` are (setup, film) pairs; setup runs off camera, film is recorded.
    The captions of each part follow on after the parts before it."""
    RAW.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime('%H%M%S')
    files, captions, offset = [], [], 0.0
    for i, (setup, part) in enumerate(parts):
        if setup:
            setup()
        dismiss_intro(c.d, 1)
        c.d.close_menu()
        file = RAW / f"{name}-{stamp}-{i}.mkv"
        recorder = c.film(file)
        time.sleep(0.8)
        try:
            part()
        finally:
            recorder.communicate(b"q", timeout=30)
        captions += [{**x, "at": round(x["at"] + offset, 2)} for x in c.captions]
        offset += clip.measure(file)["seconds"]
        files.append(file)
    listing = RAW / f"{name}-{stamp}.txt"
    listing.write_text("".join(f"file '{f}'\n" for f in files))
    joined = RAW / f"{name}-{stamp}.mkv"
    clip.run("ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(joined))
    c.captions = captions
    c.finish(name, folder, joined, trim)


def run_to_edge(d, seconds):
    """Sprints straight ahead (into the barrier) and keeps pushing."""
    d.x("keydown", "ctrl")
    d.x("keydown", "w")
    try:
        time.sleep(seconds)
    finally:
        d.x("keyup", "w")
        d.x("keyup", "ctrl")


@scene("M5", "modpage")
def m5(c):
    """Afterlife: three exiles stand in a marked place, the barrier around them; the camera (third person) runs into it
    and stops. Then the same in a zone made of land claims."""
    s, d = c.s, c.d
    people = {}

    def setup_sphere():
        funia = c.base("Afterlife", people=("Funia", "Mira"), clock="17:30", mow=24,
                       **{"Place.At": "Fixed", "Place.Radius": 7, "Return.DieAtEnd": "false"})
        mira = s.bots["Mira"]
        people.update(funia=funia, mira=mira)
        point(s, funia, "start")
        middle, cam0 = funia.state(), c.cam.state()
        mx, mz = round(middle["x"] - cam0["x"]), round(middle["z"] - cam0["z"])
        for bot in (funia, mira, c.cam):
            s.lose(bot, "Survival")
        time.sleep(1.5)
        (fx, fz), (sx, sz) = c.vectors()
        away(c, "Finn")
        # The two a little ahead on both sides, so the run passes between them.
        s.beside(funia, c.cam, round(fx * 2 + sx * 2), 0, round(fz * 2 + sz * 2))
        s.beside(mira, c.cam, round(fx * 2 - sx * 2), 0, round(fz * 2 - sz * 2))
        s.w.trt(f"face Funia {c.cam.name}")
        s.w.trt(f"face Mira {c.cam.name}")
        here = c.cam.state()
        graveyard(c, mx, mz, 6, keep=[(round(b.state()["x"] - here["x"]), round(b.state()["z"] - here["z"])) for b in (funia, mira)])
        aim(s, d, LEVEL)
        third_person(d)

    def sphere():
        time.sleep(1.0)
        c.caption("Three exiles in the afterlife", "Trzech wygnańców w zaświatach", 3.2)
        time.sleep(3.4)
        c.caption("The barrier does not let them out", "Bariera ich nie wypuszcza", 4)
        run_to_edge(d, 3.0)
        time.sleep(1.2)

    def setup_zone():
        first_person(d)
        s.back(c.cam, people["funia"], people["mira"])
        finn = c.base("Afterlife", people=("Finn",), clock="13:00", dist=2, mow=30, **{"Place.At": "Zone", "Return.DieAtEnd": "false"})
        # Two claims side by side, the start in the middle of the first: the zone is not round.
        s.put(finn, 0, 0)
        point(s, finn, "start")
        s.w.trt("claim Finn afterlife 8 false")
        s.put(finn, 16, 6, of=finn)
        s.w.trt("claim Finn afterlife 8 false")
        s.lose(c.cam, "Survival")
        time.sleep(2.5)
        away(c, "Finn")
        log(f"M5 zone: camera {c.cam.state()}")
        aim(s, d, LEVEL)
        third_person(d)

    def zone():
        time.sleep(1.0)
        c.caption("Or a zone of land claims: the barrier on its border", "Albo strefa z działek: bariera na jej granicy", 5)
        run_to_edge(d, 4.5)
        time.sleep(1.2)

    try:
        in_parts(c, "M5", "modpage", [(setup_sphere, sphere), (setup_zone, zone)])
    finally:
        first_person(d)
        s.back(c.cam)


@scene("M6", "modpage")
def m6(c):
    """DontStarve: the ghost (an echo: the camera holds a gear) flies to a rift off to the side, the camera turning after
    it; it comes back alone, a little weaker, and steps out of the rift."""
    s, d = c.s, c.d
    funia = c.base("DontStarve", clock="15:30", dist=6)
    c.gears(1)
    (fx, fz), (sx, sz) = c.vectors()
    away(c, "Finn")
    s.w.trt("clearrifts")
    d.key("1")
    time.sleep(0.8)
    aim(s, d, LEVEL)
    rift = (round(sx * 7 + fx * 7), round(sz * 7 + fz * 7))
    with c.recording("M6", "modpage"):
        time.sleep(0.6)
        c.make_ghost(funia)
        c.caption("Last life lost: a ghost", "Ostatnie życie: duch", 2.2)
        time.sleep(1.0)
        s.w.trt(f"riftnear {c.cam.name} {rift[0]} 1 {rift[1]} 3")
        time.sleep(1.0)
        with Follow(s, d, funia, (fx, fz), (sx, sz)):
            c.caption("The ghost finds a rift", "Duch znajduje wyrwę", 3)
            a, cam = funia.state(), c.cam.state()
            glide(s, funia, cam["x"] + rift[0] - a["x"], 1, cam["z"] + rift[1] - a["z"], 2.6)
            funia.until(mode="Survival", alive=True, timeout=20)
            c.caption("Back alone, with less health", "Wraca sam, z mniejszym zdrowiem", 3.5)
            time.sleep(0.8)
            # A couple of steps out of the rift, towards the camera's side.
            a, cam = funia.state(), c.cam.state()
            n = math.hypot(cam["x"] - a["x"], cam["z"] - a["z"]) or 1
            stroll(s, funia, 2.5 * (cam["x"] - a["x"]) / n, 2.5 * (cam["z"] - a["z"]) / n, 1.4)
            time.sleep(1.8)
    d.key("2")
    s.w.trt("clearrifts")


# ---------- W: the wiki ----------

@scene("W1", "wiki")
def w1(c):
    s, d = c.s, c.d
    c.base(people=(), clock="12:00", **{"Lives.Max": 3, "Lives.PerGear": 1})
    s.w.console(f"/rebirth setlives {c.cam.name} 2")
    c.cam.until(lives=2)
    c.gears(1)
    d.key("1")
    time.sleep(1)
    c.chat(True)
    with c.recording("W1", "wiki"):
        time.sleep(1)
        c.hold_gear(lambda: c.cam.state()["lives"] == 3, 8)
        c.caption("+1 life", "+1 życie")
        time.sleep(1.5)
        c.gears(1)
        d.key("1")
        time.sleep(0.5)
        c.hold_gear(lambda: False, 4.5)
        c.caption("At the cap the gear gives nothing", "Przy limicie zębatka nic nie daje")
        time.sleep(1.5)
        c.type("/rebirth lives", 2.5)
    c.chat(False)
    log(f"W1: lives {c.cam.state()['lives']} gears {c.cam.state()['gears']}")
    d.key("2")


@scene("W2", "wiki", mods=("downed",))
def w2(c):
    s, d = c.s, c.d
    c.base(clock="12:00", dist=3, **{"Lives.Count": "Downs"})
    time.sleep(1)
    with c.recording("W2", "wiki"):
        time.sleep(1)
        s.w.trt(f"hurt {c.cam.name} 500")
        c.cam.until(downed=True, lives=2, timeout=10)
        c.caption("Downed: one life less", "Powalenie: jedno życie mniej", 3.5)
        time.sleep(4)
        s.w.console(f"/downed revive {c.cam.name}")
        c.cam.until(downed=False, timeout=10)
        time.sleep(3)
    log(f"W2: lives {c.cam.state()['lives']}")


def bleed(c, name, mode, ghost):
    s, d = c.s, c.d
    c.base(clock="12:00", dist=3, **{"Lives.Count": mode})
    time.sleep(1)
    with c.recording(name, "wiki"):
        time.sleep(1)
        s.w.trt(f"hurt {c.cam.name} 500")
        c.cam.until(downed=True, timeout=10)
        c.caption("Downed", "Powalony", 2)
        c.cam.until(alive=False, timeout=40) if not ghost else c.cam.until(mode="Spectator", alive=True, lives=0, timeout=40)
        c.caption(*(("Bled out: a ghost", "Wykrwawienie: duch") if ghost else ("Bled out", "Wykrwawienie")), 3.5)
        time.sleep(4.5)
        d.shot(name + "-end")
    log(f"{name}: lives {c.cam.state()['lives']}")
    if ghost:
        s.back(c.cam)
    else:
        c.respawn()


@scene("W3A", "wiki", mods=("downed",))
def w3a(c):
    bleed(c, "W3-downs", "Downs", False)


@scene("W3B", "wiki", mods=("downed",))
def w3b(c):
    bleed(c, "W3-final", "DownsFinalDeath", True)


@scene("W4", "wiki")
def w4(c):
    """The ghost as others see it: with nothing in hand a wisp; with a gear in hand the echo, its silhouette; then the
    ritual next to it, looking at it, and it comes back."""
    s, d = c.s, c.d
    # The Ghost preset's own ritual (scenes pin rituals at rifts for Ghost otherwise): next to the ghost, back in place.
    funia = c.base(clock="15:30", dist=6, **{"Ritual.Where": "NearPlayer", "Ritual.ReviveAt": "InPlace"})
    c.gears(1)
    (fx, fz), (sx, sz) = c.vectors()
    away(c, "Finn")
    d.key("2")
    time.sleep(1)
    aim(s, d, LEVEL)
    with c.recording("W4", "wiki"):
        time.sleep(1.0)
        c.make_ghost(funia)
        c.caption("Others see a wisp", "Inni widzą ognik", 3.5)
        glide(s, funia, sx * 2.5, 1.5, sz * 2.5, 2.2)
        glide(s, funia, -sx * 2.5, -1.5, -sz * 2.5, 2.0)
        d.key("1")
        c.caption("A gear in hand shows the echo", "Z zębatką w ręce widać echo", 3.5)
        time.sleep(3.0)
        c.caption("Ritual: look at the ghost, hold the gear", "Rytuał: patrz na ducha, przytrzymaj zębatkę", 3.5)
        done = lambda: funia.state()["mode"] == "Survival" and funia.state()["alive"]
        if not c.hold_gear(done, 8, LEVEL):
            log("W4: the held gear did nothing; the helper does the ritual")
            s.w.trt("gear " + c.cam.name)
        funia.until(mode="Survival", alive=True, timeout=30)
        c.caption("Back to life", "Z powrotem wśród żywych", 3)
        aim(s, d, LEVEL, 0.04)
        time.sleep(3)
    d.key("2")


@scene("W5", "wiki")
def w5(c):
    s, d = c.s, c.d
    funia = c.base(dist=5)
    c.gears(1)
    c.make_ghost(funia)
    s.arrive(funia, f"front Funia {c.cam.name} 5")
    d.key("2")
    aim(s, d, LEVEL)
    with c.recording("W5", "wiki"):
        c.caption("Empty hand: a wisp", "Pusta ręka: ognik", 2)
        time.sleep(2)
        d.key("1")
        c.caption("A gear in hand: the echo", "Zębatka w ręce: echo", 3)
        time.sleep(3)
        d.key("2")
        time.sleep(2)
        d.key("1")
        time.sleep(2.5)
    d.key("2")


def own_ghost(c, form, radius, mow, clock="15:30"):
    """The camera itself out of lives as a ghost or spectator, on open mown ground; returns the view's vectors."""
    s, d = c.s, c.d
    c.base(clock=clock, dist=6, mow=mow, **{"OutOfLives": form, "Place.At": "Body", "Place.Radius": radius})
    vectors = c.vectors()
    away(c, "Finn")
    away(c, "Funia")
    s.w.console(f"/rebirth setlives {c.cam.name} 1")
    c.cam.until(lives=1)
    c.cam.kill()
    c.cam.until(mode="Spectator", alive=True, lives=0, timeout=20)
    time.sleep(2.5)
    dismiss_intro(d, 4)
    aim(s, d, LEVEL)
    return vectors


@scene("W6", "wiki")
def w6(c):
    """Through a ghost's eyes: from the middle of its place it flies out in a widening spiral, turning all the time,
    until the barrier stops it."""
    s, d = c.s, c.d
    own_ghost(c, "Ghost", 12, 34)
    per_px = Follow.calibrate(s, d)
    with c.recording("W6", "wiki"):
        time.sleep(1)
        c.caption("A ghost flies, but the barrier holds it", "Duch lata, ale bariera go trzyma", 5)
        d.x("keydown", "w")
        try:
            # A turn that slows down: a spiral that opens until it meets the edge (12 blocks out).
            end = time.monotonic() + 9
            rate = 1.6
            while time.monotonic() < end:
                d.look(int(rate * 0.1 / abs(per_px)), 0, 0.03)
                rate = max(0.15, rate * 0.955)
                time.sleep(0.07)
        finally:
            d.x("keyup", "w")
        time.sleep(1.2)
    s.back(c.cam)


@scene("W7", "wiki")
def w7(c):
    """A spectator: flies straight through a stone wall, then sinks into the ground and looks around under it."""
    s, d = c.s, c.d
    (fx, fz), (sx, sz) = own_ghost(c, "Spectator", 0, 24)
    # A wall across the way, 5 ahead: 2 thick, 9 wide, 6 high.
    for a in (5, 6):
        for b in range(-4, 5):
            x, z = round(fx * a + sx * b), round(fz * a + sz * b)
            s.box(c.cam, STONE, x, 0, z, x, 5, z)
    aim(s, d, LEVEL)
    per_px = Follow.calibrate(s, d)
    with c.recording("W7", "wiki"):
        time.sleep(1)
        c.caption("A spectator flies through walls", "Obserwator przelatuje przez ściany", 3.5)
        d.x("keydown", "w")
        try:
            time.sleep(3.0)
        finally:
            d.x("keyup", "w")
        c.caption("and looks from under the ground", "i patrzy spod ziemi", 4.5)
        d.x("keydown", "shift")
        try:
            time.sleep(1.4)
        finally:
            d.x("keyup", "shift")
        # Look around down there: a slow half turn.
        for _ in range(30):
            d.look(int(0.1 / abs(per_px)), 0, 0.03)
            time.sleep(0.07)
        time.sleep(1.0)
    s.back(c.cam)


@scene("W8", "wiki")
def w8(c):
    s, d = c.s, c.d
    funia = c.base("Drifter", clock="23:30", dist=7)
    s.lose(funia, "Survival")
    s.age_revive()
    s.time("23:30")
    (fx, fz), (sx, sz) = c.vectors()
    c.place(funia, 6, 2.5)
    away(c, "Finn")
    cx, cz = round(fx * 2), round(fz * 2)
    s.box(c.cam, "game:chest-east", cx, 0, cz, cx, 0, cz)
    s.lose(c.cam, "Survival")
    time.sleep(2)
    aim(s, d, GROUND, 0.04)
    with c.recording("W8", "wiki"):
        time.sleep(2.5)
        d.x("click", "3")
        c.caption("A drifter cannot open chests", "Dryfter nie otworzy skrzyni", 4)
        time.sleep(2.5)
        d.x("click", "3")
        time.sleep(2.5)
    s.back(c.cam, funia)


EXILE24 = {"Place.At": "Body", "Place.Radius": 24, "Return.DieAtEnd": "false"}


@scene("W9", "wiki")
def w9(c):
    s, d = c.s, c.d
    c.base("Afterlife", clock="17:30", mow=28, people=(), **EXILE24)
    c.vectors()
    away(c, "Finn")
    graveyard(c, 0, 0, 9)
    s.lose(c.cam, "Survival")
    # A death within 15 s of rising by the body takes the place for deadly (Rebirth.QuickDeathSeconds) and sends the
    # exile to the spawn point; this clip is about the ordinary death after that. The wait is not filmed.
    time.sleep(17)
    close_dialogs(d)
    aim(s, d, LEVEL)
    # The graveyard's brown ground fools the intro check (see Ctx.recording).
    with c.recording("W9", "wiki", intro=False):
        time.sleep(1.5)
        # Killed outright: a big hit throws the body, and the exile would get up wherever it landed.
        c.cam.kill()
        c.cam.until(alive=False, timeout=10)
        c.caption("A death in exile costs no life", "Śmierć na wygnaniu nie zabiera życia", 3.5)
        time.sleep(4)
        d.shot("exile-dead")
        c.respawn()
        c.caption("Back on the spot, the time runs on", "Wstajesz na miejscu, czas biegnie dalej", 3.5)
        time.sleep(4)
    log(f"W9: {c.cam.state()['form']} {c.cam.state()['seconds']} at {c.cam.state()['leash']}")
    s.back(c.cam)


def wait_and_return(c):
    """W14 then W10, one ghost: it waits at its place (barrier, the timer's last seconds), the time runs out and it comes
    back far off, at a marked place of return before Funia, who then waves to it."""
    s, d = c.s, c.d
    funia = c.base(clock="15:30", dist=30, mow=36, **{"Place.At": "Body", "Place.Radius": 10, "Time.Duration": "0.01h",
                                                      "Return.At": "Fixed"})
    # The place of return a few steps before Funia, on the line the camera looks along: it keeps its yaw when moved, so
    # it comes back facing her.
    c.vectors()
    c.place(s.bots["Finn"], 26)
    point(s, s.bots["Finn"], "return")
    away(c, "Finn")
    s.w.trt(f"face Funia {c.cam.name}")
    s.w.console(f"/rebirth setlives {c.cam.name} 1")
    c.cam.until(lives=1)
    c.cam.kill()
    c.cam.until(mode="Spectator", alive=True, lives=0, timeout=20)
    time.sleep(2.5)
    dismiss_intro(d, 4)
    aim(s, d, LEVEL)
    while 0 <= c.cam.state()["seconds"] > 12:
        time.sleep(0.3)
    with c.recording("W14", "wiki"):
        c.caption("The timer counts down", "Licznik odlicza do powrotu", 3)
        c.cam.until(form=None, mode="Survival", alive=True, timeout=30)
        s.w.trt(f"face Funia {c.cam.name}")
        # From here the camera only watches: a spectator has no arm to swing into the picture.
        s.w.console(f"/gamemode {c.cam.name} spectator")
        time.sleep(0.6)
        c.caption("Time is up: back in the game, somewhere else", "Czas minął: gracz wraca, już gdzie indziej", 3.5)
        time.sleep(4)
    # Off camera: the view after the move is not the one before; find it again and turn to Funia.
    fwd, right = c.vectors()
    away(c, "Finn")
    with Follow(s, d, funia, fwd, right, share=0.5):
        time.sleep(3)
    s.w.trt(f"face Funia {c.cam.name}")
    aim(s, d, LEVEL)
    with c.recording("W10", "wiki"):
        time.sleep(0.8)
        c.caption("Back in the game", "Z powrotem w grze", 3.5)
        for _ in range(2):
            s.w.trt("emote Funia wave")
            time.sleep(2.2)
        time.sleep(1)
    st = c.cam.state()
    log(f"W14/W10: form {st['form']} lives {st['lives']} alive {st['alive']}")
    s.w.console(f"/gamemode {c.cam.name} survival")


@scene("W14", "wiki")
def w14(c):
    wait_and_return(c)


def chooser_row(row, rows):
    """Screen point of the name button in row `row` of the ritual chooser (src/Client/RitualChooser.cs): an autosized
    dialog in the middle, 20 padding, title bar 31, rows 34 apart from 37, buttons 190 wide, at the client's GUI scale."""
    scale = json.loads((auto.CLIENT / "clientsettings.json").read_text())["floatSettings"].get("guiScale", 1.0)
    w, h = 500 + 40, 37 + 34 * rows + 8 + 28 + 40
    left, top = (auto.WIDTH - w * scale) / 2, (auto.HEIGHT - h * scale) / 2
    return round(left + (20 + 95) * scale), round(top + (20 + 37 + 34 * row + 14) * scale)


def pick_in_chooser(c, row, rows, name):
    """Moves the pointer to a row of the open chooser and clicks; on this display the pointer is not drawn and the click
    may not reach the game, so the helper then makes the same pick (and closes the window, as a click would)."""
    d = c.d
    x, y = chooser_row(row, rows)
    for k in range(9):
        d.x("mousemove", str(x - 120 + 15 * k), str(round(y + 60 - 7.5 * k)))
        time.sleep(0.06)
    time.sleep(0.7)
    d.x("click", "1")
    time.sleep(1.5)
    if c.s.w.trt(f"choose {c.cam.name} {name}")["used"]:
        log(f"the click missed the chooser; the helper picked {name}")
    d.x("mousemove", str(auto.WIDTH // 2), str(auto.HEIGHT // 2))


@scene("W11", "wiki")
def w11(c):
    """Timeout with two banned players: the ritual opens a chooser, the click picks Funia, Funia comes back."""
    s, d = c.s, c.d
    funia = c.base("Timeout", people=("Funia", "Mira"), dist=6, **{"Ritual.Where": "Anywhere", "Ritual.CanLiftBan": "true", "Ritual.ReviveAt": "Caster"})
    mira = s.bots["Mira"]
    c.gears(1)
    # The chooser lists them by the time of death: Funia first.
    for bot in (funia, mira):
        s.w.console(f"/rebirth setlives {bot.name} 1")
        bot.until(lives=1)
        bot.kill()
        time.sleep(2.5)
    time.sleep(1.5)
    d.key("1")
    time.sleep(0.5)
    c.chat(True)
    with c.recording("W11", "wiki"):
        time.sleep(1)
        c.type("/rebirth ghosts", 2.5)
        c.caption("Two players banned", "Dwóch graczy ma bana", 2.5)
        c.chat(False)
        c.caption("A ritual: choose whom to bring back", "Rytuał: wybierz, kogo przywrócić", 4)
        c.hold_gear(lambda: False, 4.5)
        time.sleep(1.5)
        pick_in_chooser(c, 0, 2, "Funia")
        c.caption("Funia's ban is lifted", "Ban Funi zdjęty", 3.5)
        funia.join()
        time.sleep(4)
    d.key("2")
    s.w.console("/rebirth revive Mira")
    time.sleep(1)
    mira.join()


@scene("W12", "wiki")
def w12(c):
    s, d = c.s, c.d
    c.base("Afterlife", people=(), clock="12:00", **{"Place.Radius": 24})
    time.sleep(1)
    c.chat(True)
    with c.recording("W12", "wiki"):
        time.sleep(1)
        c.type("/rebirth point set start", 2.5)
        c.type("/rebirth point show", 3)
    c.chat(False)


@scene("W13", "wiki")
def w13(c):
    s, d = c.s, c.d
    finn = c.base("Afterlife", people=("Finn",), clock="12:00", dist=2, **{"Place.At": "Zone", "Return.DieAtEnd": "false"})
    for dx, dz in ((0, 0), (16, 0), (-16, 16)):
        if (dx, dz) != (0, 0):
            s.put(finn, dx, dz, of=finn)
        s.w.trt("claim Finn afterlife 8 false")
    s.put(finn, 0, -16, of=finn)
    point(s, finn, "start")
    s.lose(c.cam, "Survival")
    time.sleep(2.5)
    aim(s, d, LEVEL)
    with c.recording("W13", "wiki"):
        time.sleep(1)
        c.caption("A zone made of land claims", "Strefa z działek", 3)
        d.x("keydown", "w")
        try:
            time.sleep(5)
        finally:
            d.x("keyup", "w")
        time.sleep(1.5)
    s.back(c.cam)


@scene("W15", "wiki")
def w15(c):
    """A ritual at a rift: the ghost in front, the rift off to the side; the camera turns to the rift, holds the gear
    there, and the ghost comes back next to it."""
    s, d = c.s, c.d
    funia = c.base("Rift", clock="15:30", dist=6, **{"Ritual.Where": "Rift", "Ritual.ReviveAt": "Caster"})
    c.gears(1)
    (fx, fz), (sx, sz) = c.vectors()
    away(c, "Finn")
    s.w.trt("clearrifts")
    ox, oz = round(sx * 5 + fx * 3), round(sz * 5 + fz * 3)
    s.w.trt(f"riftnear {c.cam.name} {ox} 1 {oz} 3")
    cam = c.cam.state()
    rift = (cam["x"] + ox, cam["z"] + oz)
    d.key("1")
    time.sleep(1)
    aim(s, d, LEVEL)
    Follow.calibrate(s, d)
    with c.recording("W15", "wiki"):
        time.sleep(0.8)
        c.make_ghost(funia)
        c.caption("Last life lost: a ghost", "Ostatnie życie: duch", 2.5)
        time.sleep(2.5)
        c.caption("A ritual at a rift", "Rytuał przy wyrwie", 4)
        with Follow(s, d, rift, (fx, fz), (sx, sz), share=0.2):
            time.sleep(2.8)
        done = lambda: funia.state()["mode"] == "Survival" and funia.state()["alive"]
        if not c.hold_gear(done, 8):
            log("W15: the held gear did nothing; the helper does the ritual")
            s.w.trt("gear " + c.cam.name)
        funia.until(mode="Survival", alive=True, timeout=30)
        # The used-up gear leaves the arm raised in the corner; an empty slot lowers it.
        d.key("2")
        c.caption("Funia is back, next to you", "Funia wraca obok ciebie", 3)
        aim(s, d, LEVEL, 0.04)
        time.sleep(3)
    s.w.trt("clearrifts")


@scene("W16", "wiki")
def w16(c):
    def second(c, funia):
        s = c.s
        mira = s.bot("Mira")
        s.w.console("/rebirth setlives Mira 1")
        mira.until(lives=1)
        mira.kill()
        mira.until(mode="Spectator", alive=True, timeout=20)
        c.place(mira, 14, -6)
    # Two ghosts: the ritual returns the one looked at (Funia, in front), where she is.
    revive_by_gear(c, "W16", "wiki", config=GHOST_RITUALS, before=second, fly=False, look=LEVEL,
                   ritual=("The ghost you look at comes back", "Wraca duch, na którego patrzysz"))
    c.s.back(c.s.bots["Mira"])


@scene("W17", "wiki")
def w17(c):
    """Anywhere: two ghosts far away; the gear held anywhere opens the chooser, and Funia, the one picked, comes back."""
    s, d = c.s, c.d
    funia = c.base(clock="15:30", people=("Funia", "Mira"), dist=6, **{"Ritual.Where": "Anywhere", "Ritual.ReviveAt": "Caster"})
    mira = s.bots["Mira"]
    c.gears(1)
    for bot in (funia, mira):
        c.make_ghost(bot)
        time.sleep(1)
    s.beside(funia, c.cam, 90, 3, 0)
    s.beside(mira, c.cam, -90, 3, 40)
    away(c, "Finn") if "Finn" in s.bots else None
    d.key("1")
    time.sleep(1)
    aim(s, d, LEVEL)
    with c.recording("W17", "wiki"):
        time.sleep(1.2)
        c.caption("Two ghosts far away", "Dwa duchy daleko stąd", 3)
        time.sleep(3)
        c.caption("A ritual anywhere: choose who comes back", "Rytuał wszędzie: wybierz, kto wraca", 4.5)
        c.hold_gear(lambda: False, 4.5)
        time.sleep(1.5)
        pick_in_chooser(c, 0, 2, "Funia")
        funia.until(mode="Survival", alive=True, timeout=30)
        c.caption("Funia is back, next to you", "Funia wraca obok ciebie", 3)
        aim(s, d, LEVEL, 0.04)
        time.sleep(3)
    d.key("2")
    s.back(mira)


def import_code(preset, **values):
    data = {"v": 1, "p": preset, "s": values}
    return base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode()).decode().rstrip("=")


@scene("Z1", "drifter", trim=(0.0, 0.0))
def z1(c):
    """The zombie as a drifter: a bot from the front and the side, then the camera itself in first and third person,
    standing, walking and crawling (sneak)."""
    s, d = c.s, c.d
    funia = c.base("Drifter", clock="12:00", dist=3)
    s.lose(funia, "Survival")
    s.age_revive()
    s.time("12:00")
    s.arrive(funia, f"front Funia {c.cam.name} 3")
    aim(s, d, LEVEL)
    time.sleep(2)
    d.shot("Z1-bot-front")
    c.place(funia, 3, 1.5)
    time.sleep(2)
    d.shot("Z1-bot-side")
    s.back(funia)
    time.sleep(2)
    d.shot("Z1-bot-back-to-seraph")
    s.beside(funia, c.cam, 80, 0, 80)
    # The camera.
    s.lose(c.cam, "Survival")
    s.age_revive()
    time.sleep(2)
    d.shot("Z1-self-fp")
    d.key("F5")
    time.sleep(2)
    d.shot("Z1-self-tp")
    with c.recording("Z1-self", "drifter", (0, 0)):
        time.sleep(1.5)
        d.x("keydown", "w")
        time.sleep(2.5)
        d.x("keydown", "shift")
        time.sleep(3)
        d.x("keyup", "w")
        time.sleep(1.5)
        d.x("keyup", "shift")
        time.sleep(1.5)
    d.key("F5")
    time.sleep(1)
    d.key("F5")
    time.sleep(1)
    s.back(c.cam)
    time.sleep(2)
    d.shot("Z1-self-back")


@scene("Z2", "drifter", trim=(0.0, 0.0))
def z2(c):
    """The camera as a drifter throws stones at a living player: first person, then third person from behind."""
    s, d = c.s, c.d
    funia = c.base("Drifter", clock="12:00", dist=7)
    s.lose(c.cam, "Survival")
    s.age_revive()
    s.arrive(funia, f"front Funia {c.cam.name} 7")
    aim(s, d, LEVEL)
    time.sleep(1.5)
    with c.recording("Z2-fp", "drifter", (0, 0)):
        time.sleep(0.8)
        d.x("keydown", "Scroll_Lock")
        time.sleep(1.2)
        d.x("keyup", "Scroll_Lock")
        time.sleep(2.5)
    d.key("F5")
    time.sleep(1.5)
    with c.recording("Z2-tp", "drifter", (0, 0)):
        time.sleep(0.8)
        d.x("keydown", "Scroll_Lock")
        time.sleep(1.2)
        d.x("keyup", "Scroll_Lock")
        time.sleep(2.5)
    d.shot("Z2-after")
    d.key("F5")
    time.sleep(1)
    d.key("F5")
    time.sleep(1)
    s.back(c.cam)


# ---------- D: the drifter for 1.0 (recording plan of 2026-12-06) ----------

def third_person(d):
    d.key("F5")
    time.sleep(1.5)


def first_person(d):
    d.key("F5")
    time.sleep(1)
    d.key("F5")
    time.sleep(1)


@scene("D1", "modpage", trim=(0.0, 0.0))
def d1(c):
    """The drifter close up, in third person from behind: standing, walking, then crawling while sneaking."""
    s, d = c.s, c.d
    c.base("Drifter", clock="17:30", people=(), mow=16)
    s.lose(c.cam, "Survival")
    s.age_revive()
    s.time("17:30")
    aim(s, d, LEVEL)
    third_person(d)
    try:
        with c.recording("D1", "modpage", (0, 0)):
            c.caption("After the last life: a drifter", "Po ostatnim życiu: dryfter", 3.5)
            time.sleep(1.5)
            d.x("keydown", "w")
            time.sleep(2.5)
            d.x("keydown", "shift")
            c.caption("Sneaking: it crawls", "Skradanie: czołga się", 3)
            time.sleep(3)
            d.x("keyup", "w")
            time.sleep(1.5)
            d.x("keyup", "shift")
            time.sleep(1)
    finally:
        d.x("keyup", "w")
        d.x("keyup", "shift")
        first_person(d)
    s.back(c.cam)


@scene("D2", "modpage", trim=(0.0, 0.0))
def d2(c):
    """The drifter throws its stones at a living player the game's way: stones of the rock here in the hotbar, a hold of
    the right button, the throw; landed stones vanish."""
    s, d = c.s, c.d
    # Midday: at dusk the zero stability's darkness left only a black screen.
    c.base("Drifter", clock="12:30", dist=6)
    s.lose(c.cam, "Survival")
    s.age_revive()
    end = time.monotonic() + 15
    while s.w.trt(f"stones {c.cam.name}")["held"] < 3 and time.monotonic() < end:
        time.sleep(0.5)
    # The stones go to the first free hotbar slot; the camera's hotbar is empty.
    d.key("1")
    time.sleep(0.8)
    aim(s, d, LEVEL)
    third_person(d)
    try:
        with c.recording("D2", "modpage", (0, 0)):
            time.sleep(0.8)
            c.caption("Its own stones, thrown like any stone", "Własne kamienie, rzucane jak każdy kamień", 3.5)
            for _ in range(2):
                d.x("keydown", "Scroll_Lock")
                time.sleep(0.9)
                d.x("keyup", "Scroll_Lock")
                time.sleep(1.4)
            time.sleep(1.5)
    finally:
        first_person(d)
    s.back(c.cam)


@scene("D3", "modpage", mods=("unstable",))
def d3(c):
    """Funia, out of lives, is a drifter among real drifters, which leave her alone. Seen by the camera, a living player
    in creative mode (drifters do not go for it), so the picture has no zero-stability rust and her name shows who is the
    player. The world has temporal stability and hostile creatures."""
    s, d = c.s, c.d
    funia = c.base("Drifter", clock="12:00", people=("Funia",), dist=7, mow=20)
    s.lose(funia, "Survival")
    (fx, fz), (sx, sz) = c.vectors()
    away(c, "Finn")
    s.w.console(f"/gamemode {c.cam.name} creative")
    s.time("18:30")
    for ahead, side in ((6, -3), (8, 2), (9, -1), (6, 3)):
        s.w.trt(f"spawn {c.cam.name} drifter-normal {round(fx * ahead + sx * side)} {round(fz * ahead + sz * side)}")
    time.sleep(3)
    aim(s, d, LEVEL)
    try:
        with c.recording("D3", "modpage"):
            c.caption("Drifters take her for one of their own", "Dryftery biorą ją za swoją", 4)
            time.sleep(8)
    finally:
        s.w.console(f"/gamemode {c.cam.name} survival")
        s.time("12:00")
    s.back(funia)


@scene("D4", "modpage", mods=("unstable",))
def d4(c):
    """The drifter walks into a rift, the bar fills, and it comes back in its own body (third person)."""
    s, d = c.s, c.d
    c.base("Drifter", clock="12:30", people=(), mow=16)
    s.w.trt("clearrifts")
    s.lose(c.cam, "Survival")
    s.age_revive()
    (fx, fz), _ = c.vectors()
    away(c, "Finn")
    s.w.trt(f"riftnear {c.cam.name} {round(fx * 4)} 1 {round(fz * 4)} 3")
    time.sleep(2)
    aim(s, d, LEVEL)
    third_person(d)
    try:
        with c.recording("D4", "modpage"):
            time.sleep(1)
            c.caption("Into a rift", "Do wyrwy", 2)
            # About 4 blocks at a walk: stop inside the rift (it takes a ghost or a drifter within 2.5 of its middle).
            d.x("keydown", "w")
            try:
                time.sleep(0.95)
            finally:
                d.x("keyup", "w")
            c.cam.until(form=None, mode="Survival", alive=True, timeout=25)
            c.caption("Back in your own body", "Z powrotem we własnym ciele", 3)
            time.sleep(0.8)
            # A couple of steps out of the rift.
            d.x("keydown", "w")
            try:
                time.sleep(1.0)
            finally:
                d.x("keyup", "w")
            time.sleep(2.5)
    finally:
        first_person(d)
        s.w.trt("clearrifts")


def altar(c, ahead, side=0):
    """A small shrine `ahead` blocks in front of the camera and `side` to its right, from the game's own blocks: a white
    marble floor, a dais, the game's altar block in the middle, and red marble pillars with torches at the two back
    corners only, so nothing stands between the camera and the altar. Offsets are taken along the view. Returns the
    altar's offset from the camera."""
    s = c.s
    (fx, fz), (sx, sz) = c.last_vectors
    at = lambda a, b: (round(fx * a + sx * b), round(fz * a + sz * b))
    x, z = at(ahead, side)
    box = lambda code, x1, y1, z1, x2, y2, z2: s.w.trt(f"box {c.cam.name} game:{code} {x1} {y1} {z1} {x2} {y2} {z2}")
    box("polishedrockold-cobbled-whitemarble", x - 3, -1, z - 3, x + 3, -1, z + 3)
    box("rockpolished-whitemarble", x - 1, 0, z - 1, x + 1, 0, z + 1)
    box("altar-north", x, 1, z, x, 1, z)
    for b in (-3, 3):
        px, pz = at(ahead + 3, side + b)
        box("polishedrockold-full-redmarble", px, 0, pz, px, 2, pz)
        box("torch-basic-lit-up", px, 3, pz, px, 3, pz)
    return x, z


@scene("W19", "wiki")
def w19(c):
    """A ritual at a marked place: an altar. Funia is a ghost far away; Finn, at the altar with a gear, brings her back
    and she appears beside him (Ritual.ReviveAt Caster). The altar stands a little to the left, the camera sees it whole."""
    s, d = c.s, c.d
    funia = c.base("Ghost", clock="15:30", people=("Funia",), mow=16, **{"Ritual.Where": "FixedPlace", "Ritual.ReviveAt": "Caster", "Time.Duration": "forever"})
    (fx, fz), (sx, sz) = c.vectors()
    finn = s.bots["Finn"]
    # Funia dies far from here: the altar works wherever the ghost is.
    s.beside(funia, c.cam, 70, 0, 70)
    time.sleep(1)
    c.make_ghost(funia)
    altar(c, 8, -1)
    # Finn on the dais, right of the altar block, facing the camera; the place is marked where he stands.
    s.beside(finn, c.cam, round(fx * 8 + sx * 0), 1, round(fz * 8 + sz * 0))
    time.sleep(1)
    point(s, finn, "ritual")
    facing = s.w.trt(f"face {finn.name} {c.cam.name}")["yaw"]
    # The ritual raises Funia two blocks before the caster, by his yaw as a real client's is meant; this bot's yaw (set
    # by face, so his body looks at the camera) would put her right behind him. A quarter turn: she stands beside him.
    s.w.trt(f"turn {finn.name} {round(math.degrees(facing)) + 90}")
    s.wear(finn, "game:gear-temporal")
    s.weather("clearsky")
    aim(s, d, LEVEL)
    # The camera only watches: as a spectator it has no arm to swing into the corner, and F1 hides the interface.
    s.w.console(f"/gamemode {c.cam.name} spectator")
    time.sleep(1.5)
    aim(s, d, LEVEL)
    d.key("F1")
    time.sleep(0.8)
    try:
        with c.recording("W19", "wiki"):
            c.caption("A ritual at the altar", "Rytuał przy ołtarzu", 3)
            time.sleep(3.2)
            s.w.trt(f"gear {finn.name}")
            funia.until(mode="Survival", alive=True, timeout=30)
            c.caption("Back from far away, beside the caster", "Wraca z daleka, obok przyjaciela", 3.5)
            time.sleep(4)
    finally:
        d.key("F1")
        time.sleep(0.5)
        s.w.console(f"/gamemode {c.cam.name} survival")


@scene("W18", "wiki")
def w18(c):
    s, d = c.s, c.d
    c.base("Ghost", people=(), clock="12:00")
    time.sleep(1)
    code = import_code("Drifter", **{"Time.Duration": "12h", "Lives.Max": 5})
    c.chat(True)
    with c.recording("W18", "wiki"):
        time.sleep(1)
        c.type("/rebirth import " + code, 5)
        time.sleep(3)
    c.chat(False)
    s.w.console("/rebirth preset Ghost")


@scene("Y1", "probe")
def y1(c):
    """Which way a player's body faces for a yaw, seen from a real client: Funia 4 blocks ahead, turned by the helper to
    0/90/180/270 degrees, then turned to the camera, then revived by the camera's ritual (RitualAim.YawTowards)."""
    s, d = c.s, c.d
    funia = c.base(config=GHOST_RITUALS, dist=4, clock="12:00") if False else c.base(dist=4, clock="12:00", **GHOST_RITUALS)
    away(c, "Finn") if "Finn" in s.bots else None
    cam = c.cam.state()
    f = funia.state()
    log(f"Y1: camera {cam['x']:.1f},{cam['z']:.1f}; Funia {f['x']:.1f},{f['z']:.1f}")
    # The pause menu was left open by the start of the run; Back to Game.
    d.key("Escape")
    time.sleep(1.5)
    d.shot("Y1-start")
    for deg in (0, 90, 180, 270):
        s.w.trt(f"turn Funia {deg}")
        time.sleep(2)
        d.shot(f"Y1-yaw{deg}")
    s.w.trt(f"face Funia {c.cam.name}")
    time.sleep(2)
    d.shot("Y1-face-helper")
    s.w.trt("turn Funia 90")
    time.sleep(1)
    c.gears(1)
    c.make_ghost(funia)
    d.key("1")
    time.sleep(1)
    aim(s, d, LEVEL)
    s.w.trt("gear " + c.cam.name)
    funia.until(mode="Survival", alive=True, timeout=30)
    time.sleep(2)
    d.shot("Y1-after-ritual")
    log(f"Y1: Funia yaw after the ritual {s.w.trt('view Funia')['yaw']:.2f}")
    d.key("2")
    # The camera revived by Funia: its own client turns it (FacePacket); she should be in the middle of the picture.
    aim(s, d, LEVEL)
    d.x("mousemove", "--", "0", "0")
    s.w.trt("turn " + c.cam.name + " 0")
    c.make_ghost(c.cam)
    s.beside(funia, c.cam, 4, 0, 0)
    time.sleep(1)
    aim(s, d, LEVEL)
    # Look away first, so a turn is needed.
    d.x("mousemove_relative", "--", "-500", "0")
    time.sleep(1)
    d.shot("Y1-before-revived")
    s.w.trt(f"face Funia {c.cam.name}")
    s.w.trt("gear Funia")
    c.cam.until(mode="Survival", alive=True, timeout=30)
    time.sleep(2)
    d.shot("Y1-camera-revived")


@scene("Y2", "probe")
def y2(c):
    """A drifter holds the left button on Finn for 10 s: when his health drops (polled every 50 ms) and a recording of
    the swings in third person, to compare the blows with the animation."""
    s, d = c.s, c.d
    finn = c.base("Drifter", people=("Finn",), dist=2, clock="12:00", **{"Time.Duration": "24h"})
    s.lose(c.cam, "Survival")
    s.age_revive()
    d.key("Escape")
    time.sleep(1)
    s.arrive(finn, f"front Finn {c.cam.name} 1")
    aim(s, d, LEVEL)
    d.key("2")
    third_person(d)
    hits, last = [], finn.state()["health"]
    with c.recording("Y2", "probe", (0, 0)):
        start = time.monotonic()
        d.x("keydown", "Pause")
        try:
            while time.monotonic() - start < 10:
                h = finn.state()["health"]
                if h < last:
                    hits.append(round(time.monotonic() - start, 2))
                last = h
                time.sleep(0.05)
        finally:
            d.x("keyup", "Pause")
    first_person(d)
    gaps = [round(b - a, 2) for a, b in zip(hits, hits[1:])]
    log(f"Y2: hits at {hits}")
    log(f"Y2: gaps {gaps}")
    s.back(c.cam)


# ---------- the run ----------

def uninstall_recorder():
    """The same client profile is used for test sessions with a person, who needs the hotbar and the minimap."""
    mods = Path.home() / ".var/app/at.vintagestory.VintageStory/trt-client/Mods"
    (mods / "trtrecorder.zip").unlink(missing_ok=True)
    settings = mods.parent / "clientsettings.json"
    if settings.exists():
        text = settings.read_text(encoding="utf8")
        settings.write_text(text.replace('"showMinimapHud": false', '"showMinimapHud": true').replace('"musicLevel": 0', f'"musicLevel": {MUSIC}'), encoding="utf8")


# The music level of the client's own settings; no music in the clips, only the game's sounds.
MUSIC = 20


def install_mod():
    """Builds the mod's zip from the repo and puts it into the recording client's Mods, then checks that the shaders
    inside it are the repo's: a plain `dotnet build` does not remake the zip, and an old zip once got recorded."""
    import hashlib, os, shutil, subprocess, zipfile
    repo = Path(__file__).resolve().parent.parent.parent
    game = os.environ.get("VINTAGE_STORY") or "/var/lib/flatpak/app/at.vintagestory.VintageStory/x86_64/stable/active/files/extra/vintagestory"
    dotnet = shutil.which("dotnet") or str(Path.home() / ".dotnet/dotnet")
    subprocess.run([dotnet, "build", "-c", "Release", "-t:Package", "-v", "q"], cwd=repo, check=True, env={**os.environ, "VINTAGE_STORY": game})
    version = json.loads((repo / "modinfo.json").read_text(encoding="utf8"))["version"]
    built = repo / "dist" / f"temporalrebirth_{version}.zip"
    mods = Path.home() / ".var/app/at.vintagestory.VintageStory/trt-client/Mods"
    for old in mods.glob("temporalrebirth_*.zip"):
        old.unlink()
    shutil.copy2(built, mods / built.name)
    with zipfile.ZipFile(mods / built.name) as z:
        for shader in (repo / "assets/temporalrebirth/shaders").iterdir():
            inside = z.read(f"assets/temporalrebirth/shaders/{shader.name}")
            if hashlib.sha256(inside).digest() != hashlib.sha256(shader.read_bytes()).digest():
                sys.exit(f"the zip in Mods has an old {shader.name}")
    log(f"mod {version} built and installed; its shaders match the repo")
    # The recording helper: the hotbar and the bars above it are not drawn; the minimap is off in the client's settings.
    recorder = repo / "test/recorder"
    subprocess.run([dotnet, "build", "-c", "Release", "-v", "q"], cwd=recorder, check=True, env={**os.environ, "VINTAGE_STORY": game})
    with zipfile.ZipFile(mods / "trtrecorder.zip", "w") as z:
        for name in ("modinfo.json", "trtrecorder.dll"):
            z.write(recorder / "bin/mod" / name, name)
    settings = mods.parent / "clientsettings.json"
    if settings.exists():
        text = settings.read_text(encoding="utf8")
        settings.write_text(text.replace('"showMinimapHud": true', '"showMinimapHud": false').replace(f'"musicLevel": {MUSIC}', '"musicLevel": 0'), encoding="utf8")
    log("recording helper installed, minimap and music off")


def main():
    options = argparse.ArgumentParser()
    options.add_argument("names", nargs="*")
    options.add_argument("--display", type=int, default=7)
    options.add_argument("--downed", action="store_true")
    args = options.parse_args()
    if not args.names:
        print(" ".join(f"{n}{'*' if 'downed' in m else '+' if m else ''}" for n, (_, _, m, _) in SCENES.items()))
        print("* needs --downed; + has a world of its own (run it alone)")
        return 0
    names = [n.upper() for n in args.names]
    install_mod()
    unknown = [n for n in names if n not in SCENES]
    if unknown:
        sys.exit("no such scene: " + ", ".join(unknown))
    # One server for the run, so all scenes need the same world: Downed (W2, W3*), temporal stability on (D3), or neither.
    worlds = {SCENES[n][2] for n in names}
    if len(worlds) > 1:
        sys.exit("these scenes need different worlds, run them apart: " + ", ".join(f"{n} {SCENES[n][2] or '()'}" for n in names))
    mods = worlds.pop()
    if args.downed != ("downed" in mods):
        sys.exit("scenes marked * need --downed, the others must not have it")
    if auto.others_running():
        sys.exit("another test server or test/run.py is running")
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    stage = display = client = c = sink = None
    code = 0
    try:
        display = Display(args.display, True)
        stage = Stage(False, mods)
        stage.do = lambda *a, **k: None
        sink = Sink()
        client = Client(display, Sink.NAME)
        join(stage, display)
        time.sleep(3)
        stage.w.console(f"/op {stage.camera.name}")
        # A fresh world asks a new player to make a character, and that dialog swallows every click of the scenes. Make one
        # on the server and confirm the dialog if it is already open: "Confirm Skin", then "Confirm Class" on its second page,
        # both at the bottom right of it.
        stage.w.trt(f"dress {stage.camera.name} 1")
        time.sleep(2)
        for _ in range(2):
            display.x("mousemove", 972, 636, "click", "1")
            time.sleep(1.5)
        display.x("mousemove", auto.WIDTH // 2, auto.HEIGHT // 2)
        # Whatever the dialog left behind (it kept the mouse free, so clicks went to the interface): Escape closes it, a
        # second Escape closes the menu the first may have opened instead.
        for _ in range(2):
            display.key("Escape")
            time.sleep(1)
        display.shot("after-character")
        c = Ctx(stage, display)
        c.cleaned = tidy(display)
        display.chat(".clearchat")
        time.sleep(15)
        dismiss_intro(display)
        for name in names:
            play = SCENES[name][0]
            log(f"=== {name}")
            c.relaunch = False
            try:
                display.close_menu()
                play(c)
            except Failed as e:
                log(f"{name} FAILED: {e}")
                RESULTS.append((name, "", 0, 0, False))
                display.shot("failed-" + name)
                code = 1
                with contextlib.suppress(Exception):
                    if not stage.camera.state()["alive"]:
                        c.respawn()
            if c.relaunch:
                restore_screen(display, c.cleaned)
                client.stop()
                time.sleep(3)
                client = Client(display, Sink.NAME)
                join(stage, display)
                time.sleep(3)
                stage.camera = Camera(stage.w, stage.camera.name, True)
                c.cam = stage.camera
                c.cleaned = tidy(display)
    except Failed as e:
        log("failed: " + str(e))
        code = 1
    except KeyboardInterrupt:
        code = 130
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        if client and display and c:
            with contextlib.suppress(Exception):
                restore_screen(display, c.cleaned)
        if client:
            client.stop()
        uninstall_recorder()
        if sink:
            sink.close()
        if stage:
            stage.stop()
        for process in harness.RUNNING:
            process.proc.kill()
        for r in RESULTS:
            print("RESULT", r)
        log("stopped")
    return code


if __name__ == "__main__":
    sys.exit(main())
