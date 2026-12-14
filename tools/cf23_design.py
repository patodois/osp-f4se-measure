# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF23 (docs/cf23.md): six pending perk rules read on a consumed item's rads entry, PK1's item cases (tools/pk1_design.py,
ITEM_CASES) on a new route for the rads. The design is fixed here; the records it names come from a private input under
build/ (`cf23.json`, PK1's input shape), never from this file.

Why a new route. PK1's item cases never moved: its rads were forced (`forceav`, pilot 3) or set as the base (`setav`,
part A), and the item lowered neither. EF1 read the item's entry lower rads that another item had raised, which
moves the value and not the base (EF1's modifier layer), and EF1's own case 10 raised rads by the console's `modav`
the same way. CF23 raises them by `modav` before each case, nothing else changes in PK1's cases, and the run reads
whether the route works before it goes on:

- the control (the item alone) first; the run stops unless its rads fell at least CONTROL_MIN_FALL (an early check,
  `assert_value` on the track's rads);
- after each case, with every perk taken, two more doses of the item (the second at CLEAR_SECOND_AT s) clear what is
  left (at most RADS_RAISE); the run stops unless the rads end within CLEAR_END of 0. After the control, the doses
  remove up to 600 from 200: an end below 0 there means the rads do not stop at 0, which the cases' totals assume
  (a candidate's total is cut at RADS_RAISE), so the run stops before any of them.

One part (A), from the level-1 save, never saved: the counter attached (EfTrack reads its actor values), the
player's items removed, health set to HEALTH; then the nine cases in ITEM_CASES' order, each: the read-back before
(health, rads, endurance; `CASE_pre`), the rads raised by `modav`, the perks given by the probe, the item consumed
and tracked, the perks taken, the clearing doses tracked (`CASE_clear`) and checked.

Part R (design version 2): the route pilot, reported and never judged (docs/cf23-route-pilot-preregistration.md). It reads which ways
of raising the rads the item lowers, and by which use, from its own private input (`cf23r.json`: CF23's input plus
the item's magic effect and two rads-raising items, by role). Four raises (RAISES), each before both uses (USES), each
cell from the rads the cell before left; every track reads the rads and health with the item's magic effect as its
extra form (HasMagicEffect on every line):

- R1 the console's `modav` of RADS_RAISE (part A's route); cleared by `modav` of minus RADS_RAISE;
- R2 the console's `damageav` of minus RADS_RAISE; cleared by `damageav` of RADS_RAISE;
- R3 R3_DOSES doses of the small raiser by the probe (EF1's raise); cleared by one dose of the item;
- R4 R4_DOSES doses of the large raiser by the probe (at least R4_MIN); cleared by two doses of the item.
- U1 the probe's use (AddItem then EquipItem, EfAct 1; EF1's), tracked U1_SECONDS;
- U2 the console's `additem` and `equipitem`, in a batch of their own while a track runs (started with the raise;
  the console's batch comes the raise's lead after it, then up to BATCH_GAP_S for the batch, then U2_AFTER_SECONDS).

`steps(part, inputs, log)` returns the harness steps (experiment_core format, with the early checks spliced in) and
the list of reads, one dict per probe call keyed by its tag (`k0`, ...).
"""
import hashlib
import json
import math

from experiment_core import parse_sequence
import pk1_design as P

VERSION = 1                  # part A's design, unchanged
R_VERSION = 2                # version 2 adds part R, the route pilot
PARTS = ("A", "R")
PREREGISTRATION = "docs/cf23-preregistration.md"
PREREGISTRATION_SHA256 = "652f2fea43f85612c97914598e1f3454620ea89878a2c54a9210120b422f35bb"
INPUTS_SHA256 = "dece706d414dc9326ad335a5dc2420fab90f194f3615eafcee703e701e55e2a3"
HEALTH = 10000               # PK1's HEALTH_ITEMS: health set once, restored before each case
RADS_RAISE = 500             # PK1's RADS_START, raised by `modav` from 0; EF1's player lived at 500
CONTROL = "item_control"
CONTROL_MIN_FALL = 250       # the control removes 300 (60 a second for 5 s); at least this, or the run stops
CLEAR_SECONDS = 12           # two doses: 600 removed over 10.5 s
CLEAR_SECOND_AT = 5.5
CLEAR_END = 1.0              # the rads after the clearing doses, within this of 0, or the run stops
EARLY_TIMEOUT_MS = 30000
CASES = P.ITEM_CASES         # PK1's nine item cases, unchanged, the control first
assert CASES[0][0] == CONTROL
LAUNCH_S = 300               # the harness's launch and the save's load
BATCH_OVERHEAD_S = 8
RULES = dict(magnitude="perk_effect_magnitude_consumed_v1", duration="perk_effect_duration_consumed_v1",
             add="perk_fn_2_add_v1", fn14="perk_fn_14_multiply_one_plus_av_mult_v1", tab="perk_tab_run_on_0_owner_v1",
             order="perk_entry_order_descending_outside_pk1_v1")
ROLES = ("mag_1", "mag_2", "mag_4", "mag_mul", "dur_1", "dur_av")
# Part R, the route pilot (reported, never judged).
R_PROTOCOL = "docs/cf23-route-pilot-preregistration.md"
R_PROTOCOL_SHA256 = "e333bde5d28853fa175f9cacccaeae7a497f05ef35468f8c44cb0ec7fcc283c7"
R_INPUTS = "cf23r.json"
R_INPUTS_SHA256 = "b7a00b739531b6c2ace380092102947a904ddfcde0d44c21fe66a2981dc66d5f"
RAISES = ("R4", "R3", "R2", "R1")    # the effect-layer raises first: their clearing is the item EF1 read
USES = ("U1", "U2")
R3_DOSES = 3
R4_DOSES = 21
R4_MIN = 400
U1_SECONDS = 10
U2_AFTER_SECONDS = 12        # U2's track: its lead, one batch's gap (the console's, at most BATCH_GAP_S), then this
BATCH_GAP_S = 8              # measured: 6.3 s a batch on Windows (CF23), 7.6 s under Proton (TP3)
U2_LEAD_MS = 2000            # after a console raise: the use's batch follows the track's start
DOSE_LEAD_MS = 7000          # after the doses (tracks of 1 s each, in one batch)
DOSE_SECONDS = 1
R_READS = ("rads", "health")


def check_inputs_r(inputs):
    """Part R's input: CF23's, the item's magic effect, the two raisers (each raising the rads by `mag` a dose, at
    once); all of the first master (EfTrack's two forms are of one plugin)."""
    check_inputs(inputs)
    e, rs = inputs.get("item_effect") or {}, inputs.get("raisers") or {}
    if not isinstance(e.get("id"), int) or e.get("plugin") != inputs["plugin"]:
        raise ValueError("cf23r.json: item_effect, the item's magic effect, of the input's plugin")
    for role, doses, least in (("small", R3_DOSES, 1), ("large", R4_DOSES, R4_MIN)):
        r = rs.get(role) or {}
        if not isinstance(r.get("id"), int) or r.get("plugin") != inputs["plugin"] or not r.get("mag", 0) > 0:
            raise ValueError(f"cf23r.json: raiser {role}, an item of the input's plugin with a positive magnitude")
        if r.get("dur", 0) != 0 or r["mag"] * doses < least:
            raise ValueError(f"cf23r.json: raiser {role} raises at once, {doses} doses at least {least}")
    return inputs


def check_inputs(inputs):
    """PK1's input shape, the item a rads-lowering entry of whole seconds, and the six perk roles the cases give, of
    the first master; raises ValueError."""
    P.check_inputs(inputs)
    it = inputs["item"]
    if it.get("av") != "rads" or it.get("direction") != "down" or it["mag"] <= 0 or not 0 < it["dur"] <= 10:
        raise ValueError("cf23.json: the item lowers the rads, a positive magnitude for 1 to 10 s")
    if 2 * it["mag"] * it["dur"] < RADS_RAISE + CLEAR_END or it["mag"] * it["dur"] < CONTROL_MIN_FALL + 1:
        raise ValueError("cf23.json: two doses clear what a case leaves, one dose passes the control's check")
    for r in ROLES:
        if inputs["perks"][r]["plugin"] != "Fallout4.esm":
            raise ValueError(f"cf23.json: perk {r} is in the first master")
    return inputs


def design_digest(part="A"):
    """SHA-256 of a part's fixed design (constants only, no records). Part A's is version 1's, unchanged."""
    if part == "R":
        return hashlib.sha256(json.dumps(dict(
            version=R_VERSION, part="R", health=HEALTH, rads=RADS_RAISE, clear=[CLEAR_SECONDS, CLEAR_SECOND_AT],
            raises=RAISES, uses=USES, doses=[R3_DOSES, R4_DOSES, R4_MIN],
            seconds=[U1_SECONDS, U2_AFTER_SECONDS, BATCH_GAP_S, DOSE_SECONDS], leads=[U2_LEAD_MS, DOSE_LEAD_MS],
            reads=R_READS, pk1=dict(waits=[P.WAIT_AFTER_LOAD, P.WAIT_AFTER_OPEN, P.WAIT_AFTER_CHANGE, P.WAIT_AT_END,
                                           P.TRACK_MARGIN_MS], av_index=P.AV_INDEX)), sort_keys=True).encode()).hexdigest()
    text = json.dumps(dict(version=1, parts=("A",), health=HEALTH, rads=RADS_RAISE, control=CONTROL,
                           control_min_fall=CONTROL_MIN_FALL, clear=[CLEAR_SECONDS, CLEAR_SECOND_AT, CLEAR_END],
                           early=EARLY_TIMEOUT_MS, cases=CASES, rules=RULES, roles=ROLES,
                           pk1=dict(waits=[P.WAIT_AFTER_LOAD, P.WAIT_AFTER_OPEN, P.WAIT_AFTER_CHANGE, P.WAIT_AT_END,
                                           P.TRACK_MARGIN_MS], av_index=P.AV_INDEX, fn14_av=P.FN14_AV),
                           route="modav on the rads before each case; the control checked (min_fall), two clearing "
                                 "doses after each case checked (end within CLEAR_END of 0)"), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


class _Builder(P._Builder):
    def check(self, **step):
        """An early check (run_experiment.py), after the batch before it."""
        self.flush()
        self.text.append(step)

    def next_tag(self):
        return f"k{len(self.reads)}"

    def item(self, case, roles, seconds, dur_av):
        """PK1's item case with the rads raised by `modav`; then the clearing doses, checked."""
        h, rads = self.av("health"), self.av("rads")
        self.console(f"player.restoreav {h} 1000000",
                     *([f"player.forceav {self.av('fn14_av')} {dur_av}"] if dur_av is not None else []))
        self.track(f"{case}_pre", P.NONE, 1, ["health", "rads", "endurance"])
        self.console(f"player.modav {rads} {RADS_RAISE}", f"player.restoreav {h} 1000000")
        reads = ["rads", "health", "fn14_av"]
        for r in roles:
            self.give(f"{case}+{r}", r, reads)
        tag = self.next_tag()
        self.track(case, P.CONSUME, seconds, reads, perk=roles[0] if roles else None, item=True, dur_av=dur_av,
                   roles=list(roles))
        if case == CONTROL:
            self.check(assert_value=dict(tag=tag, index=P.AV_INDEX["rads"], min_fall=CONTROL_MIN_FALL,
                                         timeout_ms=EARLY_TIMEOUT_MS))
        for r in reversed(roles):
            self.take(f"{case}-{r}", r, reads)
        tag = self.next_tag()
        self.track(f"{case}_clear", P.CONSUME, CLEAR_SECONDS, ["rads", "health"], item=True, second=P.CONSUME,
                   at=CLEAR_SECOND_AT, phase="clear")
        self.check(assert_value=dict(tag=tag, index=P.AV_INDEX["rads"], max_end=CLEAR_END, min_end=-CLEAR_END,
                                     timeout_ms=EARLY_TIMEOUT_MS))


class _Pilot(_Builder):
    """Part R's cells (the module's doc): a raise, a use, a clearing; every track with the item's magic effect as the
    extra form."""

    def ef(self, case, form_id, action, seconds, extra=True, second=0, at=0.0, **meaning):
        """One EfTrack call in the open batch (no flush): the form, the action, the rads and health read."""
        i = self.inputs
        self.call("EfTrack", [self.plugin, form_id, P.how(action, second, at), seconds,
                              i["item_effect"]["id"] if extra else 0, P.mask(R_READS)],
                  question="track", case=case, action=action, second=second, at=at, perk=None, item=form_id != 0,
                  seconds=seconds, avs=list(R_READS), slot=0, held=[], **meaning)
        self.cases.append(case)

    def use_lines(self):
        f = P.form(self.inputs["item"]["id"])
        return [f"player.additem {f} 1", f"player.equipitem {f}"]

    def raise_line(self, r, back=False):
        rads, sign = self.av("rads"), -1 if back else 1
        return {"R1": f"player.modav {rads} {sign * RADS_RAISE}", "R2": f"player.damageav {rads} {-sign * RADS_RAISE}"}[r]

    def cell(self, r, u):
        i, name = self.inputs, r + u
        item = i["item"]["id"]
        self.flush()
        if r in ("R1", "R2"):
            self.text.append(self.raise_line(r))      # the raise, then the track, in one batch (the console's order)
            lead = U2_LEAD_MS
        else:
            raiser = i["raisers"]["small" if r == "R3" else "large"]["id"]
            for n in range(R3_DOSES if r == "R3" else R4_DOSES):
                self.ef(f"{name}_dose{n}", raiser, P.CONSUME, DOSE_SECONDS, extra=False, phase="raise", way=r)
            lead = DOSE_LEAD_MS
        if u == "U1":
            if r in ("R3", "R4"):
                self.flush(lead)
            self.ef(name, item, P.CONSUME, U1_SECONDS, phase="use", way=r, use=u, route="probe")
            self.flush(U1_SECONDS * 1000 + P.TRACK_MARGIN_MS)
        else:
            seconds = lead // 1000 + BATCH_GAP_S + U2_AFTER_SECONDS
            self.ef(name, item, P.NONE, seconds, phase="use", way=r, use=u, route="console")
            self.flush(lead)
            self.text.extend(self.use_lines())          # the console's use, while the track runs
            self.wait(seconds * 1000 - lead + P.TRACK_MARGIN_MS)
        h = self.av("health")
        self.text.append(f"player.restoreav {h} 1000000")
        if r in ("R1", "R2"):
            self.text.append(self.raise_line(r, back=True))
            self.ef(f"{name}_clear", 0, P.NONE, 1, phase="clear", way=r)
            self.flush(1000 + P.TRACK_MARGIN_MS)
        elif r == "R3":
            self.ef(f"{name}_clear", item, P.CONSUME, 6, phase="clear", way=r)
            self.flush(6000 + P.TRACK_MARGIN_MS)
        else:
            self.ef(f"{name}_clear", item, P.CONSUME, CLEAR_SECONDS, second=P.CONSUME, at=CLEAR_SECOND_AT,
                    phase="clear", way=r)
            self.flush(CLEAR_SECONDS * 1000 + P.TRACK_MARGIN_MS)


def assemble(items):
    """Steps from the builder's lines and early-check steps, in order (CF17's splice)."""
    st, seg = [], []
    for t in items + [None]:
        if isinstance(t, str):
            seg.append(t)
            continue
        if seg:
            st += parse_sequence("\n".join(seg) + "\n")
            seg = []
        if t is not None:
            st.append(t)
    return st


def safety(step_list, inputs, part="A"):
    """Rads only raised by `modav` of RADS_RAISE (never forced or set); health only set to HEALTH and restored; no
    kill; nothing but the set-up's lines, the item cases' lines and the probe's calls. Part R: also `modav` back,
    `damageav` of RADS_RAISE either way, and the item added (one) and equipped by the console. Returns the problems,
    or []."""
    i = inputs
    h, rads = i["avs"]["health"]["edid"].casefold(), i["avs"]["rads"]["edid"].casefold()
    fn14 = i["avs"]["fn14_av"]["edid"].casefold()
    allowed = {f"coc {i['start_cell']}".casefold(), "player.aps osp_hits", "player.removeallitems",
               f"player.setav {h} {HEALTH}", f"player.restoreav {h} 1000000", f"player.modav {rads} {RADS_RAISE}",
               "qqq"} | {f"player.forceav {fn14} {v}" for v in P.FN14_AV}
    if part == "R":
        f = P.form(i["item"]["id"])
        allowed = {a for a in allowed if not a.startswith("player.forceav")} | {
            f"player.modav {rads} {-RADS_RAISE}", f"player.damageav {rads} {-RADS_RAISE}",
            f"player.damageav {rads} {RADS_RAISE}", f"player.additem {f} 1", f"player.equipitem {f}"}
    out = []
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            low = c.casefold()
            if low in allowed or low.startswith('cgf "osp_probe.'):
                continue
            out.append(f"step {n}: a console line that is not allowed: {c.split(' ')[0]}")
    return out


def steps(part, inputs, log):
    if part not in PARTS:
        raise ValueError("CF23's parts are A and R")
    if part == "R":
        check_inputs_r(inputs)
        b = _Pilot(inputs, log)
        b.start(HEALTH)
        for r in RAISES:
            for u in USES:
                b.cell(r, u)
    else:
        check_inputs(inputs)
        b = _Builder(inputs, log)
        b.start(HEALTH)
        for case, roles, seconds, dur_av in CASES:
            b.item(case, roles, seconds, dur_av)
    b.end()
    st = assemble(b.text)
    problems = safety(st, inputs, part)
    if problems:
        raise ValueError("CF23 design: " + "; ".join(problems))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs, parts=("A",), batch_cost=BATCH_OVERHEAD_S, launch=LAUNCH_S):
    """Counts of the design for this input (no names); expected seconds = waits + batches x batch_cost + launch."""
    out = {}
    for part in parts:
        st, reads = steps(part, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "commands" in s)
        w = wait_seconds(st)
        out[part] = dict(reads=len(reads), batches=batches, wait_minutes=math.ceil(w / 60),
                         expected_seconds=int(w + batch_cost * batches + launch))
    return out
