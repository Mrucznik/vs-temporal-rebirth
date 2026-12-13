#!/usr/bin/env python3
"""Single player: a real client opens a world of its own (--openWorld), so the mod's server and client sides run in one
process, as for a player without a server.

    test/scenes/gpu-display.sh start 7
    TRT_GPU=1 test/scenes/single.py --display 7

A fresh data folder next to the recording client's, with Temporal Rebirth and the test helper (server side, so it loads
in the client's own server too). Steps: a fresh config starts from DontStarve; limited lives need a restart of the world; then DontStarve (the last death makes
a ghost, which comes back alone at a rift, weaker) and Drifter (a drifter, back by itself when its time is over).
Leaves screenshots in test/scenes/shots and the logs in the data folder.
"""
import argparse, json, os, re, shutil, signal, subprocess, sys, time
from pathlib import Path

import auto
from auto import CLIENT, Display, close_dialogs, dismiss_intro, log
from shoot import RESPAWN

DATA = CLIENT.parent / "trt-single"
REPO = Path(__file__).resolve().parents[2]
WORLD = "trtsingle"
NAME = "Mrucznik"


class Failed(Exception):
    pass


class Single:
    def __init__(self, display):
        self.d = display
        self.proc = None
        self.checks = []

    # ---------- the client ----------

    def prepare(self):
        shutil.rmtree(DATA, ignore_errors=True)
        (DATA / "Mods").mkdir(parents=True)
        # The recording client's settings, but its mods from here.
        settings = json.loads((CLIENT / "clientsettings.json").read_text())
        for key in ("modPaths", "ModPaths"):
            if key in settings.get("stringListSettings", {}):
                settings["stringListSettings"][key] = ["Mods", str(DATA / "Mods")]
        (DATA / "clientsettings.json").write_text(json.dumps(settings, indent=2))
        # The newest build: the recording client's, or a fresh one from dist/.
        mod = max([*(CLIENT / "Mods").glob("temporalrebirth_*.zip"), *(REPO / "dist").glob("temporalrebirth_*.zip")],
                  key=lambda p: p.stat().st_mtime)
        shutil.copy(mod, DATA / "Mods" / mod.name)
        shutil.copytree(REPO / "test/helper/bin/mod", DATA / "Mods/trt")
        log(f"data folder {DATA} with {mod.name} and the test helper")

    def open(self):
        command = ["nice", "-n", "10", "dbus-run-session", "--", "flatpak", "run", "--env=LP_NUM_THREADS=6", "at.vintagestory.VintageStory",
                   "--dataPath", str(DATA), "--openWorld", WORLD, "--playStyle", "preset-surviveandbuild"]
        if os.environ.get("TRT_GPU"):
            command = ["sg", "render", "-c", " ".join(command)]
        self.client_log = open(DATA / "client-stdout.log", "a")
        self.proc = subprocess.Popen(command, env=self.d.env, stdout=self.client_log, stderr=subprocess.STDOUT, start_new_session=True)
        # In game once the helper answers.
        end = time.monotonic() + 240
        while time.monotonic() < end:
            time.sleep(5)
            if int(end - time.monotonic()) % 60 < 5:
                self.d.shot("single-waiting")
            if "joins" in self.server_log() or "Placed player" in self.server_log():
                break
        time.sleep(8)
        close_dialogs(self.d)
        dismiss_intro(self.d, 1)
        self.d.close_menu()
        if self.state() is None:
            self.d.shot("single-not-in-game")
            raise Failed("the world did not open (see the screenshot and the logs in " + str(DATA / "Logs") + ")")

    def close(self):
        if not self.proc:
            return
        try:
            os.killpg(self.proc.pid, signal.SIGTERM)
            self.proc.wait(30)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        self.proc = None
        time.sleep(3)

    # ---------- talking to the game ----------

    def server_log(self):
        p = DATA / "Logs/server-main.log"
        return p.read_text(errors="replace") if p.exists() else ""

    def say(self, line):
        close_dialogs(self.d)
        self.d.chat(line)

    def trt(self, command):
        """A helper command typed in chat; its answer is the next "TRT {json}" line of the server log."""
        before = self.server_log().count("TRT {")
        self.say("/trt " + command)
        for _ in range(20):
            answers = re.findall(r"TRT (\{.*\})", self.server_log())
            if len(answers) > before:
                return json.loads(answers[-1])
            time.sleep(0.5)
        return None

    def state(self):
        return self.trt("state " + NAME)

    def until(self, what, timeout=30, **want):
        end = time.monotonic() + timeout
        got = None
        while time.monotonic() < end:
            got = self.state() or {}
            if all(got.get(k) == v for k, v in want.items()):
                return got
            time.sleep(2)
        self.d.shot("single-" + what.replace(" ", "-"))
        raise Failed(f"{what}: wanted {want}, have {({k: got.get(k) for k in want} if got else None)}")

    def check(self, what, ok, detail=""):
        self.checks.append((what, ok, detail))
        log(("OK   " if ok else "FAIL ") + what + (f" ({detail})" if detail else ""))
        if not ok:
            self.d.shot("single-" + what.replace(" ", "-")[:40])

    def respawn(self):
        for _ in range(8):
            if (self.state() or {}).get("alive"):
                return
            self.d.x("mousemove", *RESPAWN, "click", "1")
            time.sleep(1.5)
        self.d.x("mousemove", auto.WIDTH // 2, auto.HEIGHT // 2)

    def last_death(self):
        self.say(f"/rebirth setlives {NAME} 1")
        time.sleep(1)
        self.trt(f"hurt {NAME} 1000")
        time.sleep(3)
        self.respawn()
        dismiss_intro(self.d, 1)

    # ---------- the steps ----------

    def run(self):
        self.prepare()
        self.open()
        first = self.state()
        log(f"first state: {first}")
        self.check("a fresh survival world has unlimited lives, so the mod waits", "DISABLED" not in self.server_log())
        config = (DATA / "ModConfig/temporalrebirth.json").read_text()
        starts = {k: re.search(rf'"{k}": ([^,\n]+)', config) for k in ("Duration", "Where", "HealthCost")}
        starts = {k: m.group(1) if m else None for k, m in starts.items()}
        self.check("single player starts from the DontStarve preset",
                   starts == {"Duration": '"forever"', "Where": '"NearPlayer"', "HealthCost": "2"}
                   and "written with the DontStarve preset" in self.server_log(), f"{starts}")
        self.say("/worldconfig playerlives 3")
        self.say("/autosavenow")
        time.sleep(5)
        self.close()
        log("world closed; opening it again for playerlives")
        self.open()
        st = self.state()
        self.check("lives after a restart with playerlives 3", st is not None and st.get("lives") == 3, f"state {st}")

        # DontStarve: a ghost with no time limit, back alone at a rift for health.
        self.say("/rebirth preset DontStarve")
        self.last_death()
        st = self.until("ghost after the last death", mode="Spectator", alive=True, lives=0)
        self.check("DontStarve: the last death makes a ghost", True, f"form {st.get('form')}")
        self.d.shot("single-dontstarve-ghost")
        rift = self.trt(f"riftnear {NAME} 0 0 0 3")
        self.check("a rift at the ghost", rift is not None, f"{rift}")
        try:
            st = self.until("back alone at the rift", timeout=40, mode="Survival", alive=True)
            self.check("DontStarve: back alone at a rift", True, f"lives {st.get('lives')}, max health {st.get('maxHealth')}")
        except Failed as e:
            self.check("DontStarve: back alone at a rift", False, str(e))
        self.d.shot("single-dontstarve-back")
        self.trt("clearrifts")

        # Drifter, with a short time: back by itself.
        self.say("/rebirth preset Drifter")
        self.say("/rebirth config Time.Duration 0.01h")
        self.last_death()
        try:
            st = self.until("drifter after the last death", form="Drifter", alive=True, lives=0)
            self.check("Drifter: the last death makes a drifter", True)
            self.d.shot("single-drifter")
            st = self.until("back after the time", timeout=90, form=None, mode="Survival", alive=True)
            self.check("Drifter: back by itself after its time", True, f"lives {st.get('lives')}")
        except Failed as e:
            self.check("Drifter: last death and return", False, str(e))

        bad = [l for l in self.server_log().splitlines() if "[Error]" in l and ("temporalrebirth" in l.lower() or "TemporalRebirth" in l)]
        self.check("no errors from the mod in the log", not bad, bad[0][:200] if bad else "")
        return all(ok for _, ok, _ in self.checks)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--display", type=int, required=True)
    args = ap.parse_args()
    single = Single(Display(args.display, True))
    try:
        ok = single.run()
    except Failed as e:
        log("FAILED: " + str(e))
        ok = False
    finally:
        single.close()
    log("RESULT " + ("all passed" if ok else "something failed") + f"; logs in {DATA / 'Logs'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
