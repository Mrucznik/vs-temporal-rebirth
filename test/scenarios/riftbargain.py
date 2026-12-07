"""What coming back costs and what buys it back: revivals for health, a gear offered for health, coming back alone (Don't Starve)."""
import math
import time
from harness import check
from steps import consistent, ghost, leave, point, settings, slow

FULL = 15.0
SELF_SECONDS = 5


def max_health(bot):
    return bot.state()["maxHealth"]


@slow(15)
def ghost_comes_back_alone_at_a_rift(w):
    settings(w, "DontStarve")
    ala, = w.join("Gca")
    ghost(w, ala)
    w.trt("clearrifts")
    w.trt("riftnear Gca 0 1 0 3")
    since = w.bots.mark()
    s = ala.until(mode="Survival", alive=True, timeout=20)
    check(s["lives"] >= 1, f"alive with lives: {s}")
    ala.heard("tear yourself out of the rift", since)
    check(max_health(ala) == FULL - 2, f"the rift kept 2 health: {max_health(ala)}")
    w.trt("clearrifts")
    ala.quit()


def a_gear_offered_to_a_rift_gives_health_back(w):
    settings(w, "DontStarve")
    ala, = w.join("Ogb")
    ghost(w, ala)
    w.trt("clearrifts")
    w.trt("riftnear Ogb 0 1 0 3")
    ala.until(mode="Survival", alive=True, timeout=20)
    consistent(w, ala)
    check(max_health(ala) == FULL - 2, f"lost 2 first: {max_health(ala)}")
    # A rift a few blocks ahead, at eye level: the gear goes only to the rift looked at.
    w.trt("clearrifts")
    w.trt("riftnear Ogb 3 1 0 3")
    hint = w.trt("hint Ogb")
    check(hint["state"] == "Offer" and hint["health"] == 2, f"the gear offers itself to the rift: {hint}")
    yaw = w.trt("facerift Ogb")["yaw"]
    w.trt(f"turn Ogb {round(math.degrees(yaw)) + 180}")
    check(not ala.gear(), "looking away from the rift, the gear stays")
    check(max_health(ala) == FULL - 2, f"nothing given back: {max_health(ala)}")
    w.trt("facerift Ogb")
    check(ala.gear(), "looking at the rift, the gear is taken")
    check(max_health(ala) == FULL, f"health back: {max_health(ala)}")
    check(w.trt("hint Ogb")["state"] != "Offer", "nothing more to buy back")
    w.trt("clearrifts")
    ala.quit()


def revival_without_a_gear_costs_health(w):
    settings(w, "DontStarve", **{"Ritual.Self": "Disabled", "Ritual.NeedsGear": "false"})
    ala, ola = w.join("Rwh", "RwhB")
    ghost(w, ala)
    w.trt("clearrifts")
    ala.go_near(ola)
    hint = w.trt("hint RwhB")
    check(hint["byHand"] and hint["health"] == 2, f"next to the ghost the bare hand can bring it back, no rift needed: {hint}")
    w.trt("handhold RwhB 0")
    time.sleep(3.6)
    w.trt("handhold RwhB 2")
    s = ala.until(mode="Survival", alive=True, timeout=20)
    check(max_health(ala) == FULL - 2, f"the revived paid 2 health: {max_health(ala)}")
    check(max_health(ola) == FULL, "the caster paid nothing")
    ala.quit(), ola.quit()


def dont_starve_has_no_revival_for_health(w):
    settings(w, "DontStarve")
    ala, ola = w.join("Nrh", "NrhB")
    ghost(w, ala)
    w.trt("clearrifts")
    w.trt("riftnear NrhB 3 1 0 3")
    ala.go_near(ola)
    check(not w.trt("hint NrhB")["byHand"], "DontStarve: the bare hand offers nothing")
    w.trt("clearrifts")
    leave(w, [ala], [ola])


def letting_go_too_soon_brings_nobody(w):
    settings(w, "DontStarve", **{"Ritual.Self": "Disabled", "Ritual.NeedsGear": "false"})
    ala, ola = w.join("Lgs", "LgsB")
    ghost(w, ala)
    w.trt("clearrifts")
    ala.go_near(ola)
    w.trt("handhold LgsB 0")
    time.sleep(1)
    w.trt("handhold LgsB 2")
    time.sleep(2)
    check(ala.state()["mode"] == "Spectator", "still a ghost")
    leave(w, [ala], [ola])


def too_weak_to_cross_alone(w):
    settings(w, "DontStarve", **{"Ritual.HealthMin": 14})
    ala, ola = w.join("Twc", "TwcB")
    ghost(w, ala)
    w.trt("clearrifts")
    since = w.bots.mark()
    w.trt("riftnear Twc 0 1 0 3")
    ala.heard("too weak to come back alone", since, timeout=10)
    check(ala.state()["mode"] == "Spectator", "still a ghost")
    ola.go_near(ala)
    check(not w.trt("hint TwcB")["byHand"], "no revival for health either")
    check(ola.gear(), "a gear still works")
    ala.until(mode="Survival", alive=True, timeout=20)
    check(max_health(ala) == FULL, f"a gear costs no health: {max_health(ala)}")
    w.trt("clearrifts")
    ala.quit(), ola.quit()


def coming_back_alone_works_in_other_presets(w):
    settings(w, "Ghost", **{"Ritual.Self": "Rift"})
    ala, = w.join("Cba")
    ghost(w, ala)
    w.trt("clearrifts")
    w.trt("riftnear Cba 0 1 0 3")
    ala.until(mode="Survival", alive=True, timeout=20)
    check(max_health(ala) == FULL, f"without a health cost it is free: {max_health(ala)}")
    w.trt("clearrifts")
    ala.quit()


def bare_hand_at_a_marked_place_for_free(w):
    settings(w, **{"Ritual.Where": "FixedPlace", "Ritual.Range": 6, "Ritual.NeedsGear": "false"})
    ala, ola = w.join("Bhm", "BhmB")
    ghost(w, ala)
    w.trt("clearrifts")
    point(w, ola, "ritual")
    ola.go(40, 0, 0)
    check(not w.trt("hint BhmB")["byHand"], "away from the marked place the bare hand does nothing")
    ola.go(-40, 0, 0)
    hint = w.trt("hint BhmB")
    check(hint["byHand"] and hint["health"] == 0, f"at the marked place the bare hand works, free: {hint}")
    w.trt("handhold BhmB 0")
    time.sleep(3.6)
    w.trt("handhold BhmB 2")
    ala.until(mode="Survival", alive=True, timeout=20)
    check(max_health(ala) == FULL, f"free: {max_health(ala)}")
    ala.quit(), ola.quit()


@slow(15)
def coming_back_alone_at_a_marked_place(w):
    # Only "ritual" is marked: coming back alone uses the same place.
    settings(w, **{"Ritual.Where": "Disabled", "Ritual.Self": "FixedPlace", "Ritual.HealthCost": 2})
    ala, ola = w.join("Cbm", "CbmB")
    ghost(w, ala)
    w.trt("clearrifts")
    ola.go_near(ala)
    ola.go(8, 0, 0)
    point(w, ola, "ritual")
    time.sleep(SELF_SECONDS + 1)
    check(ala.state()["mode"] == "Spectator", "away from the place nothing happens")
    since = w.bots.mark()
    ala.go_near(ola)
    ala.until(mode="Survival", alive=True, timeout=20)
    ala.heard("where the dead are let go", since)
    check(max_health(ala) == FULL - 2, f"paid 2 health: {max_health(ala)}")
    ala.quit(), ola.quit()


def a_gear_can_cost_health_too(w):
    settings(w, **{"Ritual.HealthCost": 2, "Ritual.GearPaysHealth": "true"})
    ala, ola = w.join("Gch", "GchB")
    ghost(w, ala)
    w.trt("clearrifts")
    w.trt("riftnear GchB 3 1 0 3")
    check(w.trt("hint GchB")["gearCost"] == 2, "the gear's hint names the cost")
    check(ola.gear(), "the gear brings the ghost back")
    ala.until(mode="Survival", alive=True, timeout=20)
    check(max_health(ala) == FULL - 2, f"and the revived paid 2 health: {max_health(ala)}")
    w.trt("clearrifts")
    ala.quit(), ola.quit()


def a_gear_offered_anywhere_asks_first(w):
    settings(w, "DontStarve", **{"Ritual.Offer": "Anywhere"})
    ala, = w.join("Oan")
    ghost(w, ala)
    w.trt("clearrifts")
    w.trt("riftnear Oan 0 1 0 3")
    ala.until(mode="Survival", alive=True, timeout=20)
    w.trt("clearrifts")
    consistent(w, ala)
    check(max_health(ala) == FULL - 2, f"lost 2 first: {max_health(ala)}")
    ala.go(30, 0, 0)
    hint = w.trt("hint Oan")
    check(hint["state"] == "Offer" and hint["health"] == 2, f"far from any rift the gear offers itself: {hint}")
    used = ala.gear_keep()
    check(not used["consumed"], f"it asks first: {used}")
    check(ala.choose("offer"), "the choice takes the gear")
    check(max_health(ala) == FULL, f"health back: {max_health(ala)}")
    ala.quit()


GROUPS = [
    {"name": "riftbargain", "tests": [
        ghost_comes_back_alone_at_a_rift,
        a_gear_offered_to_a_rift_gives_health_back,
        revival_without_a_gear_costs_health,
        letting_go_too_soon_brings_nobody,
        too_weak_to_cross_alone,
        coming_back_alone_works_in_other_presets,
        bare_hand_at_a_marked_place_for_free,
        coming_back_alone_at_a_marked_place,
        a_gear_can_cost_health_too,
        a_gear_offered_anywhere_asks_first,
    ]},
]
