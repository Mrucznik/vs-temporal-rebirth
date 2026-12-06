"""The zombie as a drifter: how it looks to clients, stones thrown with an empty hand, temporal stability, drifters' AI."""
import time
from harness import check
from steps import consistent, last_life, settings, slow, walks


def drifter(w, bot, **values):
    settings(w, "Drifter", **values)
    last_life(w, bot)
    bot.kill()
    walks(w, bot)


def drifter_looks_as_chosen(w):
    ala, = w.join("Dlk")
    for look, form in (("Drifter", "Drifter"), ("Zombie", "Zombie"), ("Normal", "Player")):
        drifter(w, ala, **{"Zombie.Look": look})
        check(ala.state()["form"] == form, f"{look}: {ala.state()['form']}")
        w.console("/rebirth revive Dlk")
        consistent(w, ala)
        check(ala.state()["form"] is None, "nothing left after coming back")
    ala.quit()


def drifter_throws_stones_that_do_not_stay(w):
    ala, ola = w.join("Dts", "DtsB")
    drifter(w, ala)
    before = w.trt("stones Dts")["total"]
    w.trt("throw Dts 0")
    time.sleep(0.8)
    got = w.trt("throw Dts 2")
    check(got["total"] == before + 1 and got["collectible"] == 0, f"one stone, not to be picked up: {got}")
    # Again at once: too early.
    w.trt("throw Dts 0")
    time.sleep(0.8)
    check(w.trt("throw Dts 2")["total"] == before + 1, "one stone in 3 seconds")
    # Let go too early: nothing.
    time.sleep(2.5)
    w.trt("throw Dts 0")
    check(w.trt("throw Dts 2")["total"] == before + 1, "a hold must be long enough")
    w.trt("throw Dts 0")
    time.sleep(0.8)
    check(w.trt("throw Dts 2")["total"] == before + 2, "after the pause it throws again")
    # A living player cannot.
    w.trt("throw DtsB 0")
    time.sleep(0.8)
    check(w.trt("throw DtsB 2")["total"] == before + 2, "the living do not throw stones")
    end = time.monotonic() + 15
    while (left := w.trt("stones Dts"))["thrown"] or left["items"]:
        check(time.monotonic() < end, f"stones left behind: {left}")
        time.sleep(0.5)
    # Switched off.
    w.console("/rebirth revive Dts")
    consistent(w, ala)
    drifter(w, ala, **{"Zombie.CanThrow": "false"})
    w.trt("throw Dts 0")
    time.sleep(0.8)
    check(w.trt("throw Dts 2")["total"] == before + 2, "Zombie.CanThrow false")
    ala.quit(), ola.quit()


@slow(40)
def drifter_is_unstable_without_harm(w):
    # Test worlds have temporal stability off, and then players have nothing that keeps it.
    w.console("/worldconfig temporalStability true")
    w.restart()
    ala, ola = w.join("Dus", "DusB")
    drifter(w, ala)
    health = w.trt("stability Dus 5")["health"]
    w.trt("stability DusB 5")
    time.sleep(6)
    got, living = w.trt("stability Dus -1"), w.trt("stability DusB -1")
    check(got["stability"] == 1, f"the server keeps it whole, its client shows zero: {got}")
    check(got["health"] == health, f"no harm from instability: {health} -> {got['health']}")
    check(living["stability"] < 0.5, f"the living keep their own: {living}")
    w.console("/rebirth revive Dus")
    consistent(w, ala)
    drifter(w, ala, **{"Zombie.Unstable": "false"})
    w.trt("stability Dus 5")
    time.sleep(2)
    check(w.trt("stability Dus -1")["stability"] < 0.5, "Zombie.Unstable false")
    w.trt("stability DusB 100")
    ala.quit(), ola.quit()


def drifters_leave_drifter_players_alone(w):
    ala, ola = w.join("Dla", "DlaB")
    w.trt("near DlaB Dla")
    living = w.trt("drifterwants DlaB")["wants"]
    check(living, "a drifter goes for a living player")
    drifter(w, ala)
    check(w.trt("drifterwants Dla")["wants"] == [], f"but not for a drifter: {w.trt('drifterwants Dla')}")
    check(w.trt("drifterwants DlaB")["wants"] == living, "the living still")
    w.console("/rebirth revive Dla")
    consistent(w, ala)
    drifter(w, ala, **{"Zombie.DriftersIgnore": "false"})
    check(w.trt("drifterwants Dla")["wants"], "Zombie.DriftersIgnore false")
    ala.quit(), ola.quit()


GROUPS = [
    {"name": "drifter", "tests": [
        drifter_looks_as_chosen,
        drifter_throws_stones_that_do_not_stay,
        drifter_is_unstable_without_harm,
        drifters_leave_drifter_players_alone,
    ]},
]
