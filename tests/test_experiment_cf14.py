# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF14 (docs/cf14.md): the design's commands and safety, the input checks, the plan's pins, the time formula, and
the analysis of synthetic probe and hit-counter logs that follow the engine's model or depart from it. Synthetic
records only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf14_design as D
import analyze_cf14 as A
import run_experiment as harness

LOG = "osp_" + "1" * 32
AVS = {k: ("Health" if k == "health" else f"Av{n}", 0x900 + n) for n, k in enumerate(
    ("health", "cond1", "cond2", "cond3", "cond4", "cond5", "cond6", "ap", "cw", "strength", "endurance", "agility", "dr",
     "er", "pr", "rr", "rads"))}
SETTINGS = {k: dict(physical=v, energy=v) for k, v in
            dict(factor=0.15000000596046448, exponent=0.36500000953674316, min_reduction=0.05000000074505806,
                 max_reduction=0.9900000095367432).items()}
INPUTS = dict(plugin="Fallout4.esm", start_cell="ArenaOne", avs={k: dict(edid=e, id=i) for k, (e, i) in AVS.items()},
              settings=SETTINGS,
              attacker=dict(plugin="Fallout4.esm", base=0x1001, factions=2, aggression=2, inventory=6, outfit_other=1),
              **{r: dict(plugin="Fallout4.esm", base=0x1002 + n, factions=0, aggression=0, inventory=0, outfit_other=0)
                 for n, r in enumerate(("fight_victim", "perk_fighter", "shot_victim", "perk_target", "zero_target",
                                        "dying"))},
              melee=dict(plugin="Other.esm", id=0x2001, base_damage=10),
              gun=dict(plugin="Third.esm", id=0x2002, ammo=0x2003, base_damage=35),
              energy=dict(plugin="Fallout4.esm", id=0x2004, ammo=0x2005, typed_damage=27),
              armour=dict(plugin="Fallout4.esm", id=0x2006, rating=10, energy=5),
              perks=dict(dealt=dict(plugin="Fallout4.esm", id=0x3001, point=35, fn=3, value=2.5, priority=0),
                         taken=dict(plugin="Fallout4.esm", id=0x3002, point=36, fn=3, value=0.8, priority=0),
                         zero=dict(plugin="Fallout4.esm", id=0x3003, point=36, fn=1, value=0.0, priority=0)))
S = INPUTS["settings"]
MELEE_FORM = 0x06000000 | 0x2001


def copy(**change):
    return dict(json.loads(json.dumps(INPUTS)), **change)


class Game:
    """A synthetic run that follows the engine's model (melee D 8.25, the player's shots 2B and 2T at 0 and the
    factor-two model above 0, perks before resistance, the attacker's first), with knobs to depart from it."""

    def __init__(self, d=8.25, gun0=70.0, energy0=54.0, armour_counts=True, bounds=True, taken_post=False,
                 restore_short=False, dead_alive=False, bodies_gone=False, fall=0.0, events=True, actor_hits=12,
                 no_perk_on_actor=False, actor_events=True, slot_reused=False):
        self.k = dict(d=d, gun0=gun0, energy0=energy0, armour_counts=armour_counts, bounds=bounds,
                      taken_post=taken_post, restore_short=restore_short, dead_alive=dead_alive,
                      bodies_gone=bodies_gone, fall=fall, events=events, actor_hits=actor_hits,
                      no_perk_on_actor=no_perk_on_actor, actor_events=actor_events, slot_reused=slot_reused)
        self.t, self.seq, self.lines = 100.0, 0, []
        self.res = {s: dict(dr=0.0, er=0.0, health=100.0) for s in range(8)}
        self.dealt, self.armour = False, set()
        self.perk = {}
        self.dead = {}

    def ev(self, *words):
        self.seq += 1
        self.lines.append("ev " + " ".join(str(w) for w in (words[0], self.seq) + words[1:]))

    def hit_event(self, target, aggressor, health, source=MELEE_FORM):
        if self.k["events"] and (target == 0 or self.k["actor_events"]):
            self.ev("hit", round(self.t, 3), target, aggressor, 7 if aggressor >= 0 else 0, source, 0, 0, 0, 0, 0,
                    round(health, 4), 0)

    def state(self, slot, dead=None, pos=(0.0, 0.0, 0.0), disabled=0, loaded=1):
        dead = self.dead.get(slot, 0) if dead is None else dead
        return f"{slot} {dead} 0 0 {0 if dead else 100} 100 -1 0 {0xFF000000 + slot} 4096 8 {disabled} {loaded} " \
               f"{pos[0]} {pos[1]} {pos[2]}"

    def melee_loss(self, slot, r):
        d = self.k["d"]
        if slot == 3 and self.perk.get(3) == "taken" and not self.k["no_perk_on_actor"]:
            d *= 0.8
        return A.formula("physical", d, r, S, "multiplier" if self.k["bounds"] else "none")

    def shot_loss(self, slot, weapon):
        r = self.res[slot]
        kind = "physical" if weapon == "gun" else "energy"
        l0 = self.k["gun0"] if weapon == "gun" else self.k["energy0"]
        rr = r["dr"] if weapon == "gun" else r["er"]
        if slot in self.armour and self.k["armour_counts"]:
            rr += 10 if weapon == "gun" else 5
        m = 1.0
        if self.dealt:
            m *= 2.5
        p = self.perk.get(slot)
        if p == "zero":
            return 0.0
        post = 1.0
        if p == "taken":
            if self.k["taken_post"]:
                post = 0.8
            else:
                m *= 0.8
        return (A.factor_two(kind, m * l0, rr, S) if rr > 0 else m * l0) * post

    def watch(self, tag, slot, seconds, r):
        base = D.PLAYER_HEALTH if slot == 0 else D.FIGHT_HEALTH
        h, maximum = float(base), float(base)
        self.lines.append(f"{tag} watch {self.t} {h} {base} {maximum} {r} 0 0 0 0 70")
        n = 40 if slot == 0 else self.k["actor_hits"]
        drops = 0
        for i in range(n):
            self.t += seconds / (n + 1)
            loss = self.melee_loss(slot, r)
            before, h = h, h - loss
            drops += 1
            self.hit_event(slot, 1, h)
            self.lines.append(f"{tag} drop {drops} {round(self.t + 0.05, 4)} {before} {h}")
            if h < maximum * 0.5:
                after = maximum - (0.5 if self.k["restore_short"] else 0.0)
                self.lines.append(f"{tag} restore {round(self.t + 0.4, 4)} {h} {after}")
                h = after
        self.t += seconds / (n + 1)
        self.lines.append(f"{tag} watchend 800 {drops} {self.t} {h} 0 0 70")

    def answer(self, r):
        t, q, f = r["tag"], r["question"], r["function"]
        self.t += 1.0
        L = self.lines
        if f == "Player":
            L.append(f"{t} player 1 2 3 0 0 0 1")
        elif q == "arm":
            L.append(f"{t} hitsarm 1")
        elif q == "av":
            L.append(f"{t} hitsav 0 1")
        elif q == "clock":
            L.append(f"{t} clock {self.t}")
        elif q == "status":
            slot = r["slot"]
            if r.get("phase") == "sweep":
                if self.k["bodies_gone"]:
                    L.append(f"{t} status {self.state(slot, disabled=1, loaded=0)}")
                else:
                    x = self.k["fall"] if slot in (3, 6, 7) else 0.0
                    L.append(f"{t} status {self.state(slot, pos=(10.0 + x, 20.0, 30.0))}")
            else:
                L.append(f"{t} status {self.state(slot)}")
        elif q == "adopt":
            L.append(f"{t} adopt {self.state(r['slot'], dead=0)}")
        elif q == "hasperk":
            L.append(f"{t} ask 20 {r['expect']}")
        elif q == "gear":
            if r["weapon"] == "armour":
                self.armour.add(r["slot"])
            L.append(f"{t} gear 1 -1 1 {MELEE_FORM}")
        elif q == "fight":
            L.append(f"{t} fight 1 60.0 1 {r['target']} {MELEE_FORM}")
            if r["target"] in (4, 5):
                self.t += 2.0
                self.hit_event(r["target"], 1, D.DYING_HEALTH - self.k["d"])
                self.die(r["target"], 1)
            if self.k["slot_reused"] and r["target"] == 4:
                # CF14 version 2's run: a victim killed the attacker (slot 1), whose slot a later victim took
                self.t += 1.0
                self.hit_event(1, 4, -1.0)
                self.die(1, 4)
        elif q == "watch":
            self.watch(t, r["slot"], r["seconds"], r["resist"]["dr"])
        elif q == "armour_read":
            L.append(f"{t} watch {self.t} 10000 10000 10000 20 15 0 0 0 -1")
            L.append(f"{t} watchend 14 0 {self.t + 1} 10000 0 0 -1")
        elif q == "setv":
            self.res[r["slot"]][r["av"]] = float(r["value"])
            L.append(f"{t} setv 0 {r['value']} 0 2")
        elif q == "spawn":
            self.res[r["slot"]] = dict(dr=0.0, er=0.0, health=100.0)
            self.perk.pop(r["slot"], None)
            self.dead.pop(r["slot"], None)
            self.armour.discard(r["slot"])
            L.append(f"{t} spawn 1 {self.state(r['slot'], dead=0)}")
        elif q == "remove":
            self.armour.discard(r["slot"])
            L.append(f"{t} removed 1")
        elif q == "shots":
            slot = r["slot"]
            h = float(D.SHOT_HEALTH if r["case"] != "death" else D.DYING_HEALTH)
            for i in range(r["shots"]):
                self.t += 1.5
                missed = self.k["slot_reused"] and slot == 1 and r["case"] == "death"
                loss = 0.0 if self.dead.get(slot) or missed else self.shot_loss(slot, r["weapon"])
                after = h - loss
                if not self.dead.get(slot) and not missed:
                    self.hit_event(slot, 0, after, source=0x07000000 | 0x2002)
                L.append(f"{t} shot {i} {round(self.t, 3)} {h} {after}")
                h = after
                if r["case"] == "death" and h <= 0 and not self.dead.get(slot):
                    self.die(slot, 0)
            L.append(f"{t} shotend {r['shots']}")
        elif q == "kill":
            slot = r["slot"]
            L.append(f"{t} kill {self.t} 0")
            L.append(f"{t} killat 0 {self.state(slot, dead=1, pos=(10.0, 20.0, 30.0))}")
            self.die(slot, r["killer"])
            L.append(f"{t} killat 1 {self.state(slot, dead=1, pos=(10.0, 20.0, 30.0))}")
            L.append(f"{t} killat 3 {self.state(slot, dead=1, pos=(10.0, 20.0, 30.0))}")
        if q == "adopt" and r["case"] in ("perk_fighter", "perk_target", "zero_target"):
            self.perk[r["slot"]] = "zero" if r["case"] == "zero_target" else "taken"
        if q == "hasperk" and r["slot"] == 0:
            self.dealt = bool(r["expect"])

    def die(self, slot, killer):
        if self.k["dead_alive"]:
            return
        self.dead[slot] = 1
        self.ev("dying", round(self.t, 3), slot, killer, 7, 1)
        self.ev("death", round(self.t + 3.2, 3), slot, -1, 0, 1)

    def run(self, inputs=INPUTS):
        _, reads = D.steps("A", inputs, LOG)
        for r in reads:
            self.answer(r)
        return reads


def analyse(game, inputs=INPUTS):
    reads = game.run(inputs)
    with tempfile.TemporaryDirectory() as tmp:
        plan = dict(name="cf14", experiment=dict(name="cf14", part="A", design_version=D.VERSION,
                    design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=inputs,
                    inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
        (Path(tmp)/"plan.json").write_text(json.dumps(plan))
        (Path(tmp)/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in game.lines) + "\n")
        return A.analyse(tmp)


def verdicts(a):
    return {k: v["verdict"] for k, v in a["verdicts"].items()}


class DesignTests(unittest.TestCase):
    def test_commands_and_safety(self):
        st, reads = D.steps("A", INPUTS, LOG)
        self.assertEqual(D.safety(st, INPUTS), [])
        self.assertTrue(st[-1].get("quit"))
        cmds = [c for s in st for c in s.get("commands", []) if not c.startswith("cgf")]
        self.assertEqual([c for c in cmds if c.startswith("coc ")], ["coc ArenaOne"])
        self.assertFalse(any(".moveto" in c or c.startswith("player.moveto") for c in cmds))
        # the load's wait, then the confirmed snapshot, before any probe call
        k = next(n for n, s in enumerate(st) if "coc ArenaOne" in s.get("commands", []))
        j = k + 1
        while "wait_ms" in st[j]:
            j += 1
        self.assertEqual(sum(x["wait_ms"] for x in st[k + 1:j]), D.WAIT_AFTER_LOAD)
        self.assertEqual((st[j]["commands"], st[j]["tag"]), (["ospsnap"], "load-arena"))
        self.assertEqual([x["tag"] for x in st if "tag" in x], ["start", "load-arena"])
        self.assertEqual(sorted(c for c in cmds if "forceav" in c),
                         sorted(f"player.forceav Av12 {r}" for r in D.PLAYER_R + (0,)))
        self.assertEqual(sum(1 for c in cmds if c.startswith("player.placeatme")), 4)
        self.assertEqual([c for c in cmds if "perk" in c],
                         ["addperk 00003002", "player.addperk 00003001", "player.removeperk 00003001",
                          "addperk 00003002", "player.addperk 00003001", "addperk 00003003",
                          "player.removeperk 00003001"])
        q = [r["question"] for r in reads]
        self.assertEqual(q.count("watch"), len(D.PLAYER_R) + len(D.ACTOR_R) + 1)
        self.assertEqual(q.count("shots"), len(D.CONTROL_POINTS) + len(D.DEALT_POINTS) + 2 + len(D.TAKEN_POINTS) + 4)
        self.assertEqual(q.count("kill"), 3)
        self.assertEqual(sum(1 for r in reads if r.get("phase") == "sweep"), 7)
        # version 2: the attacker's health base set once it is held; a Gear of the attacker alone in the batch just
        # before every Fight at a victim; a placed actor's perk added in a batch of its own after its Adopt
        batches = [s for s in st if "commands" in s]
        calls = [[c for c in s["commands"] if c.startswith("cgf") and "osp_probe.Mark" not in c] for s in batches]
        name = lambda c: c.split('"')[1]
        setv = [n for n, cs in enumerate(calls) if any(name(c) == "osp_probe.Setv" and c.split()[-3:] == ["1", "0",
                str(D.ATTACKER_HEALTH)] for c in cs)]
        adopt = next(n for n, cs in enumerate(calls) if any(name(c) == "osp_probe.Adopt" for c in cs))
        self.assertEqual(setv, [adopt + 1])
        fights = [(n, c) for n, cs in enumerate(calls) for c in cs if name(c) == "osp_probe.Fight"]
        at_victims = [(n, c) for n, c in fights if c.split()[-1] != "0"]
        self.assertEqual(len(at_victims), len(D.ACTOR_R) + 1 + 2)
        for n, c in at_victims:
            self.assertEqual(len(calls[n]), 1)
            self.assertEqual([name(x) for x in calls[n - 1]], ["osp_probe.Gear"])
            self.assertEqual(calls[n - 1][0].split()[4:6], ["1", '"Other.esm"'])
        for n, s in enumerate(batches):
            if any(c.startswith("addperk") for c in s["commands"]):
                self.assertEqual(s["commands"][0], "picklastref")
                self.assertEqual(len([c for c in s["commands"] if not c.startswith("cgf")]), 2)
                self.assertIn("osp_probe.Adopt", [name(c) for c in calls[n - 1]])
                self.assertFalse(any(c.startswith("player.placeatme") for c in s["commands"]))
        # the player's health is never lowered by the run; nothing is fired before the attacker is removed
        removed = next(n for n, r in enumerate(reads) if r["question"] == "remove" and r["slot"] == 1)
        self.assertFalse(any(r["question"] == "shots" for r in reads[:removed]))
        self.assertTrue(all(r["question"] != "fight" for r in reads[removed:]))

    def test_safety_refuses(self):
        i = INPUTS
        for c in ("player.setav Health 1", "player.forceav Av12 7", "coc Elsewhere", "player.kill",
                  "player.placeatme 00009999 1", "addperk 00003001", "player.addperk 00003002", "tgm",
                  "player.moveto 00001001", "setav aggression 2"):
            self.assertTrue(D.safety([dict(commands=[c])], i), c)
        call = f'cgf "osp_probe.Ask" "{LOG}" "k1" "near" "Fallout4.esm" 4101 "kill" 0'
        self.assertTrue(D.safety([dict(commands=[call])], i))
        call = f'cgf "osp_probe.Hurt" "{LOG}" "k1" 0'
        self.assertTrue(D.safety([dict(commands=[call])], i))
        call = f'cgf "osp_probe.Ask" "{LOG}" "k1" "near" "Fallout4.esm" 4101 "perk" 12290'
        self.assertEqual(D.safety([dict(commands=[call])], i), [])

    def test_input_checks(self):
        def bad(inputs):
            with self.assertRaises(ValueError):
                D.steps("A", inputs, LOG)
        bad(copy(plugin="Other.esm"))
        victim = lambda base, **k: dict(dict(plugin="Fallout4.esm", base=base, factions=0, aggression=0, inventory=0,
                                             outfit_other=0), **k)
        D.steps("A", copy(fight_victim=victim(0x1009)), LOG)                 # the helper itself passes
        bad(copy(perk_target=victim(0x1003)))                                # two placed actors of one base
        bad(copy(dying=victim(0x1001)))                                      # a spawned actor of a placed base
        # version 2: every actor the attacker or the player hits is of no faction, unaggressive, with no inventory
        # list and an outfit of armour only
        for role in D.VICTIM_ROLES:
            base = INPUTS[role]["base"]
            for k in D.VICTIM_COUNTS:
                bad(copy(**{role: victim(base, **{k: 1})}))
            bad(copy(**{role: dict(plugin="Fallout4.esm", base=base)}))
        bad(copy(attacker=dict(plugin="Other.esm", base=0x1001)))            # the console names the first master
        p = json.loads(json.dumps(INPUTS["perks"])); p["taken"]["fn"] = 1
        bad(copy(perks=p))
        p = json.loads(json.dumps(INPUTS["perks"])); p["dealt"]["value"] = 0.5
        bad(copy(perks=p))
        bad(copy(armour=dict(plugin="Fallout4.esm", id=0x2006, rating=10, energy=0)))
        a = dict(INPUTS["avs"]); a.pop("rads")
        bad(copy(avs=a))
        bad(copy(start_cell="two words"))
        with self.assertRaises(ValueError):
            D.steps("B", INPUTS, LOG)

    def test_describe_uses_the_per_batch_cost(self):
        d = D.describe(INPUTS)
        st, _ = D.steps("A", INPUTS, LOG)
        batches = sum(1 for s in st if "commands" in s)
        self.assertEqual(d["A"]["batches"], batches)
        self.assertEqual(d["A"]["expected_seconds"], int(-(-(D.wait_seconds(st) + 8 * batches + 300) // 1)))
        self.assertLess(d["A"]["expected_seconds"], 55 * 60)


class PlanTests(unittest.TestCase):
    def plan(self, inputs_sha=None, prereg_sha=None, hits=True):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf14.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            if hits:
                (tmp/"osp_hits.pex").write_bytes(b"hits")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf14", prepared=prepared, cf14_part="A", probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves), \
                 mock.patch.object(D, "INPUTS_SHA256", inputs_sha or hashlib.sha256(raw).hexdigest()), \
                 mock.patch.object(D, "PREREGISTRATION_SHA256", prereg_sha or hashlib.sha256(prereg).hexdigest()):
                return harness.prepare_plan(args)

    def test_plan(self):
        e = self.plan()["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf14", "A", D.design_digest()))
        self.assertEqual([x["script"] for x in e["probe"]["extra"]], ["osp_hits"])
        self.assertIn("cf14", harness.PROBE_EXPERIMENTS)
        with self.assertRaisesRegex(ValueError, "osp_hits"):
            self.plan(hits=False)

    def test_pins(self):
        with self.assertRaisesRegex(ValueError, "pre-registration"):
            self.plan(inputs_sha="1" * 64)
        with self.assertRaisesRegex(ValueError, "fixed before the run"):
            self.plan(prereg_sha="1" * 64)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), D.PREREGISTRATION_SHA256)
        text = prereg.decode()
        self.assertIn(D.INPUTS_SHA256, text)
        self.assertIn(D.design_digest(), text)
        for rule in list(D.RULES.values()) + list(D.DROPPED):
            self.assertIn(rule, text)

    def test_the_command_line_takes_cf14(self):
        import contextlib, io
        def said(argv):
            err, out = io.StringIO(), io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                try:
                    harness.main(argv)
                except SystemExit:
                    pass
            return err.getvalue() + out.getvalue()
        self.assertNotIn("invalid choice", said(["CF14", "--cf14-part", "A", "--dry-run"]))
        self.assertIn("invalid choice", said(["CF14", "--cf14-part", "B"]))


class AnalysisTests(unittest.TestCase):
    def test_the_engine_model_confirms(self):
        a = analyse(Game())
        v = verdicts(a)
        expect = {r: "confirmed" for r in D.RULES.values()}
        expect[D.RULES["left_out"]] = "refuted"   # bodies stay (the synthetic game keeps them, as the game should)
        self.assertEqual(v, expect)
        self.assertEqual(a["verdicts"][D.RULES["perks"]]["judged"], 8)
        self.assertEqual(a["verdicts"][D.RULES["outside"]]["judged"], 4)
        self.assertEqual(a["verdicts"][D.RULES["death"]]["judged"], 4)
        self.assertEqual(a["verdicts"][D.RULES["dead"]]["judged"], 7)
        self.assertFalse(a["reported"]["player_died"])
        self.assertEqual(a["reported"]["armour_read"], dict(dr=20.0, er=15.0))

    def test_departures_refute(self):
        v = verdicts(analyse(Game(bounds=False)))
        self.assertEqual((v[D.RULES["bounds"]], v[D.RULES["outside"]]), ("refuted", "confirmed"))
        v = verdicts(analyse(Game(armour_counts=False)))
        self.assertEqual(v[D.RULES["armour"]], "refuted")
        v = verdicts(analyse(Game(taken_post=True)))
        self.assertEqual(v[D.RULES["perks"]], "refuted")
        v = verdicts(analyse(Game(no_perk_on_actor=True)))
        self.assertEqual(v[D.RULES["perks"]], "refuted")
        v = verdicts(analyse(Game(restore_short=True)))
        self.assertEqual(v[D.RULES["health"]], "refuted")
        v = verdicts(analyse(Game(dead_alive=True)))
        self.assertEqual(v[D.RULES["death"]], "refuted")
        v = verdicts(analyse(Game(bodies_gone=True)))
        self.assertEqual((v[D.RULES["left_out"]], v[D.RULES["lying"]]), ("confirmed", "refuted"))
        v = verdicts(analyse(Game(fall=80.0)))
        self.assertEqual(v[D.RULES["lying"]], "refuted")

    def test_a_slot_taken_by_a_later_actor_does_not_inherit_the_earlier_ones_death(self):
        # CF14 version 2's run: the attacker died in slot 1, a later victim took slot 1 and was never hit. Deaths
        # are read by the slot's holder at the read, so the earlier death is left out instead of judged on it.
        a = analyse(Game(slot_reused=True))
        v = a["verdicts"]
        self.assertEqual(v[D.RULES["death"]]["verdict"], "confirmed")
        self.assertEqual(v[D.RULES["death"]]["judged"], 3)
        row = next(r for r in a["reported"]["deaths"] if r["route"] == "shot" and r["slot"] == 1)
        self.assertEqual((row["hits"], row["events"], row["epoch"]), (0, [], 2))
        self.assertEqual(v[D.RULES["dead"]]["verdict"], "confirmed")
        self.assertNotIn(1, a["reported"]["dead_slots"])
        self.assertEqual(a["reported"]["dead_slots_earlier_holder"], [1])

    def test_the_players_death_is_not_judged(self):
        g = Game()
        g.run()
        g.ev("dying", 9999.0, 0, 1, 7, 1)
        reads = D.steps("A", INPUTS, LOG)[1]
        with tempfile.TemporaryDirectory() as tmp:
            plan = dict(name="cf14", experiment=dict(name="cf14", part="A", design_version=D.VERSION,
                        design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256,
                        inputs=INPUTS, inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG)))
            (Path(tmp)/"plan.json").write_text(json.dumps(plan))
            (Path(tmp)/"probe.log").write_text("\n".join(f"osp {l}" for l in g.lines) + "\n")
            a = A.analyse(tmp)
        self.assertTrue(a["reported"]["player_died"])
        self.assertEqual(set(verdicts(a).values()), {"inconclusive"})

    def test_too_little_is_inconclusive(self):
        a = analyse(Game(actor_hits=2))
        v = a["verdicts"][D.RULES["outside"]]
        self.assertEqual((v["judged"], v["verdict"]), (2, "confirmed"))   # the player's route alone
        self.assertEqual(a["verdicts"][D.RULES["perks"]]["judged"], 7)
        v = verdicts(analyse(Game(events=False)))
        self.assertEqual(v[D.RULES["events"]], "inconclusive")   # the counter's own control fails: not judged
        self.assertEqual(v[D.RULES["outside"]], "inconclusive")   # no hit event, no single-hit drop
        v = verdicts(analyse(Game(actor_events=False)))         # the control on the player holds: judged
        self.assertEqual(v[D.RULES["events"]], "refuted")

    def test_the_public_summary(self):
        import harness_result
        g = Game()
        reads = g.run()
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)/"R-cf14"; run.mkdir()
            plan = dict(name="cf14", plugin_installed_sha256="3" * 64, profile=dict(platform="windows"),
                        experiment=dict(name="cf14", part="A", design_version=D.VERSION,
                                        design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256,
                                        inputs=INPUTS, inputs_sha256="2" * 64, reads=reads,
                                        probe=dict(log=LOG, pex_sha256="4" * 64)))
            (run/"plan.json").write_text(json.dumps(plan))
            (run/"probe.log").write_text("\n".join(f"osp {l}" for l in g.lines) + "\n")
            (run/"result.json").write_text(json.dumps(dict(success=True)))
            (run/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
            A.analyse(run)
            data = harness_result._build(run, "Windows 11", "abc1234", "2026-12-14")
            self.assertEqual(data["experiment"], "CF14")
            self.assertEqual(set(data["verdicts"]), set(D.RULES.values()))
            self.assertEqual(harness_result.check(data), [])
            (run/"result.json").write_text(json.dumps(dict(success=False)))
            with self.assertRaisesRegex(ValueError, "not judged"):
                harness_result._build(run, "Windows 11", "abc1234", "2026-12-14")

    def test_the_command_line(self):
        g = Game()
        reads = g.run()
        with tempfile.TemporaryDirectory() as tmp:
            plan = dict(name="cf14", experiment=dict(name="cf14", part="A", design_version=D.VERSION,
                        design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256,
                        inputs=INPUTS, inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG)))
            (Path(tmp)/"plan.json").write_text(json.dumps(plan))
            (Path(tmp)/"probe.log").write_text("\n".join(f"osp {l}" for l in g.lines) + "\n")
            self.assertEqual(A.main([tmp]), 0)
            self.assertTrue((Path(tmp)/"analysis-cf14.json").is_file())


if __name__ == "__main__":
    unittest.main()


class ReviewTests(unittest.TestCase):
    def test_version_twos_review_names_every_rule_and_judges_one(self):
        import importlib
        b = importlib.import_module("batches.cf14")
        self.assertEqual(set(b.V2_REVIEW), set(D.RULES.values()))
        self.assertEqual([r for r, (v, _) in b.V2_REVIEW.items() if v != "inconclusive"],
                         [D.RULES["left_out"]])
        self.assertEqual(b.V2_REVIEW[D.RULES["left_out"]][0], "refuted")

