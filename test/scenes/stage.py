"""What all scenes share: one server on a fixed port, the player in front of the camera, steps printed one by one."""
import functools, json, os, select, shutil, subprocess, sys, threading, time, types
from pathlib import Path

os.environ.setdefault("TRT_WORK", str(Path.home() / ".cache/temporalrebirth-gifs"))
os.environ.setdefault("VINTAGE_STORY", "/var/lib/flatpak/app/at.vintagestory.VintageStory/x86_64/stable/active/files/extra/vintagestory")
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent)]

import harness  # noqa: E402
from harness import Bot, Failed, World  # noqa: E402
from steps import settings as use  # noqa: E402

PORT = int(os.environ.get("TRT_PORT", "42430"))
harness.free_port = lambda: PORT
# Ctrl+C in the terminal goes to this script only; it stops server and bots in order.
harness.subprocess = types.SimpleNamespace(**vars(subprocess))
harness.subprocess.Popen = functools.partial(subprocess.Popen, start_new_session=True)

AIR, STONE, WATER, LAVA = "game:air", "game:rock-granite", "game:water-still-7", "game:lava-still-7"
GLASS, LEAVES, GRASS = "game:glass-plain", "game:leaves-placed-oak", "game:soil-medium-normal"


class Camera(Bot):
    """The player whose screen is recorded: a real client, or in a check without one a bot named Viewer."""

    def __init__(self, world, name, real):
        super().__init__(world, name)
        self.real = real

    def respawn(self):
        if not self.real:
            super().respawn()



class SceneControl(Exception):
    """The tester asked to leave the scene (.skip) or start it again (.redo)."""

    def __init__(self, kind):
        super().__init__(kind)
        self.kind = kind


class Guide:
    """The in-game box of test/guide: the step goes to guide/step.json in the client's data folder; End, Home and the chat
    commands come back in guide/replies.jsonl. Notes are appended to docs/sessions/<date>/notes.md as they arrive; a
    report (Home, .bug) gets its own folder there with the screenshot, the state of everyone, the config and both logs."""

    LABELS = {"ok": "OK", "bug": "BŁĄD", "idea": "POMYSŁ", "note": "UWAGA", "auto": "AUTO ✗"}

    def __init__(self, folder, notes):
        self.dir, self.notes = Path(folder), Path(notes)
        (self.dir / "shots").mkdir(parents=True, exist_ok=True)
        self.replies = self.dir / "replies.jsonl"
        self.offset = self.replies.stat().st_size if self.replies.exists() else 0
        self.step, self.next_id, self.done = {}, int(time.time()), set()
        self.progress = {}
        self.control = None
        self.reports, self.on_report = [], None
        self.counts, self.bad = {}, []
        self.lock = threading.Lock()
        threading.Thread(target=self._poll, daemon=True).start()

    def show(self, **step):
        with self.lock:
            self.next_id += 1
            self.step = {"id": self.next_id, "notes": [], "keys": "", "text": "", **self.progress, **step}
            self._write()
            return self.next_id

    def add_note(self, text):
        with self.lock:
            if self.step:
                self.step["notes"].append(text)
                self._write()

    def set_kind(self, kind):
        with self.lock:
            if self.step:
                self.step["kind"] = kind
                self._write()

    def wait(self, step_id, prompt):
        """Until End in the game for this step, or Enter in the terminal when it is one. Reports are handled meanwhile."""
        tty = sys.stdin.isatty()
        # Without a terminal (run by Claude in the background) the prompt is still a line in the log, to be waited for.
        print(prompt, end="" if tty else "\n", flush=True)
        while step_id not in self.done:
            self.handle_reports()
            if self.control:
                kind, self.control = self.control, None
                raise SceneControl(kind)
            if tty and select.select([sys.stdin], [], [], 0.3)[0]:
                sys.stdin.readline()
                return
            if not tty:
                time.sleep(0.3)
        if tty:
            print("(End)", flush=True)

    def handle_reports(self):
        """On the main thread: the server and its log are only asked from here."""
        while self.reports:
            folder, reply = self.reports.pop(0)
            try:
                if self.on_report:
                    self.on_report(folder, reply)
            except Exception as e:  # a report must never end the session
                print(f"       (report incomplete: {e})", flush=True)

    def auto(self, where, text):
        """A check the server made failed: it goes to the notes like a report, without a screenshot."""
        self._append(f"- {time.strftime('%H:%M:%S')} **{where}** {self.LABELS['auto']}: {text}", "auto", where, text)

    def summary(self):
        """Written even after a session without a single note, so its end is on record."""
        self._header()
        counts = ", ".join(f"{self.LABELS[k]}: {n}" for k, n in self.counts.items())
        lines = ["", f"## Podsumowanie ({time.strftime('%H:%M')})", "", counts or "Bez uwag.", ""]
        lines += [f"- {line}" for line in self.bad]
        with open(self.notes, "a", encoding="utf8") as f:
            f.write("\n".join(lines) + "\n")
        print("\n".join(lines), flush=True)

    def close(self):
        (self.dir / "step.json").unlink(missing_ok=True)

    def _write(self):
        temp = self.dir / "step.json.tmp"
        temp.write_text(json.dumps(self.step), encoding="utf8")
        temp.replace(self.dir / "step.json")

    def _poll(self):
        while True:
            time.sleep(0.3)
            if not self.replies.exists():
                continue
            with open(self.replies, encoding="utf8") as f:
                f.seek(self.offset)
                lines = f.readlines()
                self.offset = f.tell()
            for line in lines:
                try:
                    reply = json.loads(line)
                except ValueError:
                    continue
                kind = reply.get("Kind")
                if kind == "next":
                    self.done.add(reply.get("Id"))
                elif kind in ("skip", "redo"):
                    self.control = kind
                elif kind in self.LABELS:
                    self._note(reply)

    def _note(self, reply):
        with self.lock:
            step = dict(self.step) if self.step.get("id") == reply.get("Id") else {}
        where = f"{step['scene']}.{step['number']}" if step.get("number") else (step.get("scene") or "—")
        label, text = self.LABELS[reply["Kind"]], reply.get("Text", "")
        line = f"- {reply.get('Time', '')} **{where}** {label}" + (f": {text}" if text else "")
        if reply["Kind"] == "bug":
            folder = self.notes.parent / "reports" / f"{time.strftime('%H%M%S')}-{where}"
            folder.mkdir(parents=True, exist_ok=True)
            line += f" ([zgłoszenie](reports/{folder.name}/))"
            self.reports.append((folder, {**reply, "where": where, "step": step}))
        if step.get("text"):
            line += f"\n  _krok: {step['text'][:110]}{'…' if len(step['text']) > 110 else ''}_"
        self._append(line, reply["Kind"], where, text)

    def _header(self):
        if not self.notes.exists():
            self.notes.parent.mkdir(parents=True, exist_ok=True)
            self.notes.write_text(f"# Sesja testowa {time.strftime('%Y-%m-%d')} — uwagi\n\n", encoding="utf8")

    def _append(self, line, kind, where, text):
        self._header()
        with open(self.notes, "a", encoding="utf8") as f:
            f.write(line + "\n")
        self.counts[kind] = self.counts.get(kind, 0) + 1
        if kind in ("bug", "auto"):
            self.bad.append(f"**{where}** {self.LABELS[kind]}: {text}")
        print(f"       >> {self.LABELS[kind]} {where}: {text}", flush=True)

class Stage:
    def __init__(self, check, mods=()):
        self.check, self.mods, self.number = check, mods, 0
        self.scene, self.about, self.guide = "", "", None
        # Resuming (--from T16.3): steps of that scene before this number pass without waiting.
        self.resume_at = 0
        # The last step was not played by a human (a check, or passed by --from): stand-ins do its part.
        self.stand_ins = check
        # Steps per scene, counted in a check, for "step 5/14" in the game.
        self.counts = {}
        # "unstable" is no mod: the world gets temporal stability and hostile creatures (scenes of the drifter among drifters).
        real = tuple(m for m in mods if m != "unstable")
        self.w = World("scene", lives=3, mods=real, flat=False, files={"ModConfig/downed.json": {"DurationSeconds": int(os.environ.get("TRT_DOWNED_SECONDS", "15"))}} if "downed" in mods else None)
        self.bots, self.camera = {}, None
        if "unstable" in mods:
            # Temporal stability is added to players when the game loads its assets: only a restart brings it.
            self.w.console("/worldconfig temporalStability true")
            self.w.console("/worldconfig creatureHostility aggressive")
            self.w.restart()
        # The server only listens on this computer.
        self.w.console("/serverconfig whitelistmode off")

    # ---------- people ----------

    def wait_for_camera(self):
        if self.check:
            self.w.join("Viewer")
            self.camera = Camera(self.w, "Viewer", False)
        else:
            print(f"\nServer ready. Connect the test client:  --connect 127.0.0.1:{PORT}", flush=True)
            while not (names := [n for n in self.w.trt("players") if n not in self.bots]):
                time.sleep(1)
            self.camera = Camera(self.w, names[0], True)
            time.sleep(2)
        return self.camera

    def bot(self, name):
        """Funia, Finn, Mira: joins once and stays for all scenes."""
        if name not in self.bots:
            self.bots[name] = self.w.join(name)[0]
            # Without a character a bot has no body on a real client.
            self.w.trt(f"dress {name} {len(self.bots)}")
            self.w.console(f"/op {name}")
        return self.bots[name]

    def put(self, who, dx, dz, above=0, of=None):
        """Puts someone on the ground near the camera (or another player); +x is east, +z is south."""
        name = getattr(who, "name", who)
        since = self.w.server.mark()
        self.w.trt(f"put {name} {getattr(of, 'name', of) or self.camera.name} {dx} {above} {dz}")
        if not self.w.server.wait("ARRIVED " + name + "$", since, 40):
            raise Failed(name + ": the land there did not load")
        time.sleep(0.5)

    def beside(self, who, other, dx, dy, dz):
        """Like put, but at the height of the other player."""
        a, b = who.state(), other.state()
        who.go(*(round(b[k] + d - a[k]) for k, d in zip("xyz", (dx, dy, dz))))

    def box(self, who, block, x1, y1, z1, x2, y2, z2):
        self.w.trt(f"box {who.name} {block} {x1} {y1} {z1} {x2} {y2} {z2}")

    def arrive(self, who, command):
        since = self.w.server.mark()
        answer = self.w.trt(command)
        if not self.w.server.wait("ARRIVED " + who.name + "$", since, 40):
            raise Failed(who.name + ": the land there did not load")
        return answer

    def wear(self, who, *items):
        for item in items:
            self.w.trt(f"wear {who.name} {item}")

    def lose(self, who, form="Spectator"):
        """The last death of someone, until they are what the settings say."""
        self.last_death(who)
        who.until(mode=form, alive=True, lives=0, timeout=20)
        time.sleep(2)

    def last_death(self, who, lives=1):
        self.w.console(f"/rebirth setlives {who.name} {lives}")
        who.until(lives=lives)
        who.kill()

    def back(self, *people):
        for who in people:
            self.w.console(f"/rebirth revive {who.name}")
            who.until(mode="Survival", alive=True, timeout=20)
        time.sleep(1)

    def reset(self):
        """Between scenes: everybody alive with three lives on the ground at the spawn point, noon, clear sky."""
        self.w.console("/rebirth preset Ghost")
        # Presets keep the lives section: a scene that counted downs must not leave it for the next one.
        self.w.console("/rebirth config Lives.Count Deaths")
        for who in [self.camera, *self.bots.values()]:
            lost = self.w.trt("registry").values()
            if any(entry["name"] == who.name for entry in lost):
                self.back(who)
            if not who.state()["alive"]:
                self.do("Press Respawn.", "click the Respawn button")
                who.respawn()
                who.until(alive=True, timeout=60 if who is self.camera else 15)
            self.w.console(f"/rebirth setlives {who.name} 3")
        self.w.trt("unclaim")
        self.w.trt("clearrifts")
        self.time("12:00")

    # ---------- world ----------

    def time(self, clock):
        # Not stopped: the game spawns and moves particles at the speed of time (Calendar.SpeedOfTime / 60), so a stopped
        # clock hides every particle (ritual motes, the flash, a wisp's sparks). A scene lasts a few game minutes.
        self.w.console("/time set " + clock)

    def age_revive(self):
        """The game makes players glow for 2 hours of game time after a revive; a stopped clock would keep that forever."""
        self.w.console("/time add 3 hours")

    def weather(self, pattern):
        """clearsky, stronghaze, overcast, cumulonimbusr ..."""
        # Weather commands need a player; nobody joins just for that and then stands in the picture.
        speaker = next(iter(self.bots.values()), None) or self.bot("Finn")
        speaker.say("/weather acp off")
        time.sleep(0.3)
        speaker.ask("/weather set " + pattern, "Ok weather pattern set")
        if pattern == "clearsky":
            # The pattern alone leaves rain that already falls; no precipitation either.
            speaker.say("/weather setprecip 0")
            time.sleep(0.3)

    # ---------- steps ----------

    def note(self, text):
        print("       " + text, flush=True)
        if self.guide:
            self.guide.add_note(text)

    def _step(self, kind, text, keys, prompt, label):
        """One step for the human: printed, shown in the game, and waited for (End in the game or Enter here)."""
        self.number += 1
        self.counts[self.scene] = self.number
        print(f"  {self.number:2}.  {label}: {text}" + (f"\n       keys: {keys}" if keys else ""), flush=True)
        self.stand_ins = self.check or self.number < self.resume_at
        if self.check:
            return
        if self.stand_ins:
            print("       (passed: resuming later)", flush=True)
            return
        if not self.guide:
            input(prompt)
            return
        step_id = self.guide.show(scene=self.scene, about=self.about, number=self.number, kind=kind, text=text, keys=keys)
        self.guide.wait(step_id, prompt)
        self.guide.set_kind("wait")

    def verify(self, text, ok, have=""):
        """What the server can check by itself: shown in the game as ✓ or ✗; a ✗ also goes to the notes."""
        line = ("✓ " if ok else "✗ ") + text + ("" if ok or have == "" else f" (is: {have})")
        print("       " + line, flush=True)
        if self.guide:
            self.guide.add_note(line)
            if not ok:
                self.guide.auto(f"{self.scene}.{self.number}", text + (f" (is: {have})" if have != "" else ""))

    def stand_in(self, command):
        """In a check or a step passed by --from, a console command does what the human would (a ritual, say); with a human
        it does nothing."""
        if self.stand_ins:
            self.w.console(command)

    def do(self, text, keys=""):
        """What the human or an input script does now. Waits for Enter (or End in the game), so the server never runs ahead."""
        self._step("do", text, keys, "       [Enter or End when done] ", "YOU")

    def expect(self, who, dx, dz, dy=None):
        """Someone is where the scene needs them, also after the mod has had time to pull them back."""
        time.sleep(1.5)
        a, b = who.state(), self.camera.state()
        off = [abs(a["x"] - b["x"] - dx), abs(a["z"] - b["z"] - dz), 0 if dy is None else abs(a["y"] - b["y"] - dy)]
        # Zombies and walking players rise on the nearest safe ground, which can be a few blocks off.
        if max(off) > (6 if who.state()["form"] in ("Drifter", "Zombie") else 2):
            raise Failed(f"{who.name} is {a['x'] - b['x']:.0f} {a['y'] - b['y']:.0f} {a['z'] - b['z']:.0f} from the camera, wanted {dx} {dy} {dz}")

    def shot(self, text):
        """Everything stands ready: record, or look, for as long as it takes."""
        self._step("shot", text, "", "       [Enter or End when recorded] ", "SHOT")

    def cue(self, text, seconds=3):
        """A shot in which the server does something: start recording, then Enter, then it happens."""
        self._step("cue", text, "", "       [Enter or End starts the countdown] ", f"SHOT (it happens {seconds} s after Enter)")
        if not self.stand_ins:
            time.sleep(seconds)

    def stop(self):
        if self.guide:
            self.guide.close()
        # Keep this run's logs: the next run starts in the same folder.
        logs = self.w.dir / "Logs"
        if logs.is_dir():
            kept = Path(os.environ["TRT_WORK"]) / "logs" / time.strftime("%Y%m%d-%H%M%S")
            shutil.copytree(logs, kept, dirs_exist_ok=True)
            if (self.w.dir / "server.log").exists():
                shutil.copy2(self.w.dir / "server.log", kept / "server.log")
            print(f"\nServer logs kept in {kept}", flush=True)
        self.w.stop()
