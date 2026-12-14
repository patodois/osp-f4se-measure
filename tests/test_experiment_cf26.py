# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF26 design version 1 (docs/cf26.md): the commands and the safety, the known cases first, the input checks, the
plan's pins, the declaration, and the analysis of synthetic probe logs. Synthetic records only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import analyze_cf26 as A
import batch_registry
import cf26_design as D
import experiment_core as core
import probe_reads
import run_experiment as harness

LOG = "osp_" + "4" * 32
KW, CTL = 0xC100, 0xC200


def _empty(n, sets, ctls, kws, furn):
    base = 0x10000 * (n + 1)
    return dict(cell=0xA000 + n, coc=f"OspEmpty{n}", kind="empty", actors=[],
                activation=[dict(role=f"a{n}{k}", id=base + k, set=True) for k in range(sets)]
                + [dict(role=f"a{n}{5 + k}", id=base + 0x10 + k, set=False) for k in range(ctls)],
                furniture=[dict(role=f"f{n}{k}", id=base + 0x20 + k) for k in range(furn)],
                keywords=[dict(role=f"k{n}{k}", id=base + 0x30 + k, kw=KW + k, control=CTL) for k in range(kws)])


def _inhabited(n, actors, furn):
    base = 0x100000 * (n + 1)
    return dict(cell=0xB000 + n, coc=f"OspTown{n}", kind="inhabited", activation=[], keywords=[],
                actors=[dict(role=f"s{n}{k}", id=base + k) for k in range(actors)],
                furniture=[dict(role=f"f{5 + n}{k}", id=base + 0x20 + k) for k in range(furn)])


CELLS = [_empty(0, 5, 4, 4, 4), _empty(1, 4, 4, 4, 4), _empty(2, 0, 1, 1, 1), _inhabited(0, 4, 4), _inhabited(1, 3, 3)]
INPUTS = dict(plugin="Fallout4.esm", plugins={"Fallout4.esm": 0}, health="Health", missing=0xFFFFF0,
              nonactor=CELLS[0]["furniture"][0]["id"], cells=CELLS)
SITTING = {CELLS[3]["actors"][k]["id"]: CELLS[3]["furniture"][k]["id"] for k in range(3)}   # three sit, one stands
SITTING[CELLS[4]["actors"][0]["id"]] = CELLS[4]["furniture"][0]["id"]


def copy():
    return json.loads(json.dumps(INPUTS))


def answers(reads, inputs=INPUTS, change=None):
    """A log that agrees with every known case and every rule, unless `change(read, words)` returns other words."""
    cells = {c["cell"]: c for c in inputs["cells"]}
    ids = {r["role"]: r["id"] for c in inputs["cells"] for s in ("activation", "furniture", "actors", "keywords") for r in c[s]}
    sitter = {f: a for a, f in SITTING.items()}
    blocked = {}
    out = []
    for r in reads:
        f, q = r["function"], r["question"]
        if q == "k4":
            words = ["none"]
        elif q == "landed":
            words = ["14", str(r["cell"]), "1", "2", "3", "0", "0", "90", "1"]
        elif q == "actorcell":
            words = [str(ids[r["role"]]), str(r["cell"]), "1", "2", "3", "0", "0", "90", "1"]
        elif f == "Values":
            words = ["0", "0", "1"] if q == "rads" else ["100000", "100000", "1"]
        elif f == "Player":
            words = ["1"]
        elif q == "activation":
            i = ids[r["role"]]
            words = [str(i), "1" if blocked.get(i) else "0", "1"]
        elif q == "activationset":
            i = ids[r["role"]]
            b = "1" if blocked.get(i) else "0"
            blocked[i] = r["block"] == 1
            words = [str(i), b, "1", str(i), str(r["block"]), "1"]
        elif q == "furniture":
            i = ids[r["role"]]
            u = "1" if i in sitter else "0"
            words = [str(i), u, u, "1"]
        elif q == "kwremove":
            i = ids[r["role"]]
            target = r["what"] == "target"
            before = "1" if target and r["step"] == 0 else "0"
            words = [str(i), before, "0", "1" if target else "0"]
        elif q == "sit":
            i = 14 if r["role"] == "player" else ids[r["role"]]
            fu = SITTING.get(i, 0)
            words = [str(i), "3" if fu else "0", str(fu)]
        else:
            raise AssertionError(q)
        if change:
            words = change(r, words) or words
        if words is not None:
            out.append(f"{r['tag']} {probe_reads_kind(f)} {' '.join(words)}")
    return out


def probe_reads_kind(function):
    return {v: k for k, v in probe_reads.KINDS.items()}.get(function, function.casefold())


def analyse(lines, part="R", inputs=INPUTS):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        st, reads = D.steps(part, inputs, LOG)
        plan = dict(name="cf26", experiment=dict(name="cf26", part=part, design_version=D.VERSION,
                    design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=inputs,
                    inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
        (tmp/"plan.json").write_text(json.dumps(plan))
        (tmp/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")
        return A.analyse(tmp)


def run(change=None, part="R"):
    _, reads = D.steps(part, INPUTS, LOG)
    return analyse(answers(reads, change=change), part)


class DesignTests(unittest.TestCase):
    def test_commands_pass_the_closed_list_and_the_safety(self):
        for part in D.PARTS:
            st, reads = D.steps(part, INPUTS, LOG)
            for c in (c for s in st for c in s.get("commands", [])):
                core.validate_command(c)
            self.assertEqual(D.safety(st, part, INPUTS), [])
            self.assertEqual(len({r["tag"] for r in reads}), len(reads))
            harness.check_early_steps(st)

    def test_known_cases_first(self):
        st, reads = D.steps("R", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", [])]
        first_change = next(n for n, c in enumerate(cmds) if c.startswith(("player.setav", "coc ")))
        k4 = [n for n, c in enumerate(cmds) if '"k1"' in c or '"k2"' in c or '"k3"' in c or '"k4"' in c]
        self.assertTrue(k4 and max(k4) < first_change)
        self.assertEqual([r["what"] for r in reads if r["question"] == "k4"][:4],
                         ["refuse_activationset", "refuse_kwremove", "missing_activation", "missing_furniture"])
        stops = [s["assert_answered"]["tags"] for s in st if "assert_answered" in s]
        self.assertEqual(stops[0], [next(r["tag"] for r in reads if r["question"] == "k4")])
        self.assertEqual(sum(c.startswith("coc ") for c in cmds), len(CELLS))
        # the player's refusal rows unblock and remove a keyword the player never carries: harmless if not refused
        self.assertIn(f'cgf "osp_probe.ActivationSet" "{LOG}" "k1" "player" 0 0', cmds)

    def test_every_block_is_undone_in_its_cell(self):
        st, reads = D.steps("R", INPUTS, LOG)
        seq = [(r["role"], r["block"]) for r in reads if r["question"] == "activationset"]
        targets = [r["role"] for c in CELLS for r in c["activation"] if r["set"]]
        self.assertEqual(sorted(seq), sorted([(t, 1) for t in targets] + [(t, 0) for t in targets]))
        for t in targets:
            self.assertLess(seq.index((t, 1)), seq.index((t, 0)))
        # each block and its unblock happen in the cell that landed last, before the next load
        here, visit, seen = None, 0, {}
        for r in reads:
            if r["question"] == "landed":
                here, visit = r["cell"], visit + 1
            elif r["question"] == "activationset":
                self.assertEqual(r["cell"], here)
                seen.setdefault(r["role"], set()).add(visit)
        self.assertTrue(all(len(v) == 1 for v in seen.values()))

    def test_rads_read_at_each_cell(self):
        _, reads = D.steps("R", INPUTS, LOG)
        rads = [(r["at"], r["cell"]) for r in reads if r["question"] == "rads"]
        self.assertEqual(rads, [("start", None)] + [(at, c["cell"]) for c in CELLS for at in ("landed", "cell_end")])

    def test_safety_refuses_other_commands(self):
        st, _ = D.steps("R", INPUTS, LOG)
        bad = json.loads(json.dumps(st))
        k = next(n for n, s in enumerate(bad) if s.get("commands"))
        q = '"Fallout4.esm"'
        for c in ("coc OtherCell01", "player.setav health 9999", "save x",
                  f'cgf "osp_probe.ActivationSet" "{LOG}" "x" {q} {CELLS[0]["activation"][6]["id"]} 1',
                  f'cgf "osp_probe.ActivationSet" "{LOG}" "x" "player" 0 1',
                  f'cgf "osp_probe.KeywordRemove" "{LOG}" "x" {q} {CELLS[0]["keywords"][0]["id"]} {q} {KW + 3}',
                  f'cgf "osp_probe.Values" "{LOG}" "x" "player" 0 {q} 704',
                  f'cgf "osp_probe.MoveRef" "{LOG}" "x" {q} 1 {q} 2 0',
                  f'cgf "osp_probe.LockSet" "{LOG}" "x" {q} 1 1'):
            bad[k]["commands"] = [c]
            self.assertTrue(D.safety(bad, "R", INPUTS), c)
        st, _ = D.steps("K4", INPUTS, LOG)
        bad = json.loads(json.dumps(st))
        bad[k]["commands"] = [f"coc {CELLS[0]['coc']}"]
        self.assertTrue(D.safety(bad, "K4", INPUTS))

    def test_input_checks(self):
        for change in (lambda i: i.update(missing=0), lambda i: i.update(nonactor=5),
                       lambda i: i["cells"][0].update(kind="other"), lambda i: i["cells"][1].update(cell=i["cells"][0]["cell"]),
                       lambda i: i["cells"][0]["activation"][0].update(role="a10"),
                       lambda i: i["cells"][0]["activation"][0].update(set=1),
                       lambda i: i["cells"][0]["keywords"][0].update(control=KW),
                       lambda i: i["cells"][0]["actors"].append(dict(role="s99", id=5)),
                       lambda i: i["cells"][3]["keywords"].append(dict(role="k99", id=5, kw=1, control=2)),
                       lambda i: i["cells"][1]["keywords"][0].update(id=i["cells"][0]["keywords"][0]["id"]),
                       lambda i: i["cells"].insert(0, i["cells"].pop(3)), lambda i: i.update(health="a b")):
            bad = copy()
            change(bad)
            with self.assertRaises(ValueError):
                D.steps("R", bad, LOG)

    def test_describe(self):
        d = D.describe(INPUTS)
        self.assertEqual((d["R"]["loads"], d["K4"]["loads"]), (len(CELLS), 0))
        self.assertEqual(d["R"]["budget_minutes"], d["R"]["expected_minutes"] + 4)

    def plan(self, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf26.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf26", prepared=prepared, part="R", probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), mock.patch.object(harness, "LINUX", False), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves), \
                 mock.patch.object(D, "INPUTS_SHA256", inputs_sha or hashlib.sha256(raw).hexdigest()), \
                 mock.patch.object(D, "PREREGISTRATION_SHA256", prereg_sha or hashlib.sha256(prereg).hexdigest()):
                return harness.prepare_plan(args)

    def test_plan_and_pins(self):
        e = self.plan()["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf26", "R", D.design_digest()))
        with self.assertRaises(ValueError):
            self.plan(inputs_sha="1" * 64)
        with self.assertRaises(ValueError):
            self.plan(prereg_sha="1" * 64)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), D.PREREGISTRATION_SHA256)
        text = prereg.decode()
        self.assertIn(D.INPUTS_SHA256, text)
        self.assertIn(D.design_digest(), text)
        self.assertNotIn(chr(0x2014), text)
        self.assertNotIn(chr(0x2013), text)

    def test_declaration(self):
        b = batch_registry.batches()["cf26"]
        self.assertEqual((b.label, b.parts, b.hits_parts, b.design), ("CF26", ("R", "K4"), (), "cf26_design"))


class AnalysisTests(unittest.TestCase):
    def test_every_row_agrees(self):
        a = run()
        self.assertEqual(a["k4"]["verdict"], "agrees")
        self.assertEqual(a["verdicts"], {A.RULE_A: "supports", A.RULE_F: "supports", A.RULE_S: "supports",
                                         A.RULE_K: "supports"})
        self.assertEqual((a["a"]["judged_targets"], a["a"]["judged_controls"], a["a"]["restored"]), (9, 9, 9))
        self.assertEqual((a["k"]["judged_targets"], a["k"]["judged_controls"], a["k"]["base_kept"]), (9, 9, 9))
        self.assertEqual((a["s"]["judged_sitting"], a["s"]["judged_standing"]), (4, 4))
        self.assertEqual((a["f"]["judged_empty"], a["f"]["judged_occupied"]), (9, 4))
        self.assertEqual(a["rads"]["highest"], 0.0)

    def test_a_failed_known_case_leaves_every_rule_open(self):
        a = run(lambda r, w: ["14", "0", "1"] if r.get("what") == "missing_activation" else None)
        self.assertEqual(a["k4"]["verdict"], "disagrees")
        self.assertEqual(set(a["verdicts"].values()), {"open"})
        self.assertEqual(a["verdicts_if_known_cases_held"][A.RULE_A], "supports")
        a = run(lambda r, w: [w[0], "0", "0", "0"] if r["question"] == "kwremove" and r["step"] == 0
                and r["what"] == "target" and r["role"] == "k00" else None)
        self.assertEqual((a["k4"]["verdict"], a["k4"]["disagreeing"]), ("disagrees", ["k00"]))

    def test_a_block_that_does_not_hold_contradicts(self):
        a = run(lambda r, w: [w[0], "0", "1"] if r["question"] == "activation" and r["role"] == "a00" and r["phase"] == 1 else None)
        self.assertEqual((a["verdicts"][A.RULE_A], a["a"]["disagreeing"]), ("contradicts", ["a00"]))

    def test_a_keyword_that_comes_back_contradicts(self):
        a = run(lambda r, w: [w[0], "1", "1", "1"] if r["question"] == "kwremove" and r["step"] == 1 and r["role"] == "k10" else None)
        self.assertEqual((a["verdicts"][A.RULE_K], a["k"]["disagreeing"]), ("contradicts", ["k10"]))

    def test_a_transitional_sit_state(self):
        sitter = CELLS[3]["actors"][0]["role"]
        a = run(lambda r, w: [w[0], "2", w[2]] if r["question"] == "sit" and r["role"] == sitter else None)
        self.assertEqual((a["verdicts"][A.RULE_S], a["s"]["disagreeing"]), ("contradicts", [sitter]))
        # two reads that differ leave the actor unjudged; its furniture is then not judged occupied
        a = run(lambda r, w: [w[0], "0", "0"] if r["question"] == "sit" and r["role"] == sitter and r["sweep"] == 1 else None)
        self.assertEqual(a["verdicts"][A.RULE_S], "supports")
        self.assertEqual(a["f"]["judged_occupied"], 3)

    def test_furniture(self):
        a = run(lambda r, w: [w[0], "1", "0", "1"] if r["question"] == "furniture" and r["role"] == "f00" else None)
        self.assertEqual((a["verdicts"][A.RULE_F], a["f"]["disagreeing"], a["f"]["reserved_differs"]), ("contradicts", ["f00"], 1))
        free = CELLS[3]["furniture"][3]["role"]
        a = run(lambda r, w: [w[0], "1", "1", "1"] if r["question"] == "furniture" and r["role"] == free else None)
        self.assertEqual((a["verdicts"][A.RULE_F], a["f"]["unoccupied_in_use"]), ("supports", 1))

    def test_rows_not_judged_and_the_minimums(self):
        a = run(lambda r, w: ["none"] if r["question"] == "activationset" and r["role"] in ("a00", "a01") else None)
        self.assertEqual((a["verdicts"][A.RULE_A], a["a"]["judged_targets"]), ("open", 7))
        landed = next(c["cell"] for c in CELLS if c["kind"] == "inhabited")
        a = run(lambda r, w: ["14", "1", "1", "2", "3", "0", "0", "90", "1"] if r["question"] == "landed" and r["cell"] == landed else None)
        self.assertEqual(a["verdicts"][A.RULE_S], "open")

    def test_radiation_mark(self):
        a = run()
        self.assertNotIn("radiation", a)
        third = CELLS[2]["cell"]
        a = run(lambda r, w: ["80", "0", "1"] if r["question"] == "rads" and r.get("cell") == third and r["at"] == "landed" else None)
        self.assertEqual((a["radiation"]["mark"], a["radiation"]["from_cell"]), (50, third))
        self.assertTrue(all(r.get("under_radiation") for r in a["s"]["rows"] if r["role"] != "player"))
        self.assertFalse(any(r.get("under_radiation") for r in a["a"]["rows"] if r["role"].startswith(("a0", "a1"))))
        self.assertEqual(a["verdicts"][A.RULE_A], "supports")
        a = run(lambda r, w: ["50", "0", "1"] if r["question"] == "rads" and r["at"] == "landed" else None)
        self.assertNotIn("radiation", a)

    def test_part_k4(self):
        a = run(part="K4")
        self.assertEqual((a["k4"]["verdict"], a["verdicts"]), ("agrees", {}))


if __name__ == "__main__":
    unittest.main()
