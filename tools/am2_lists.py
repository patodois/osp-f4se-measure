# SPDX-License-Identifier: MIT OR Apache-2.0
"""AM2's list evaluator (docs/am2.md): IT1's exact evaluator with AM1's LVLM variants, and the variants fixed before
AM2's runs for a use-all list with a maximum count (LVLM) whose entries name nested lists.

- `first_forms` (AM1's model found after its part B, fixed here before AM2's runs): M caps the distinct forms in the
  result, not the entries. Entries are taken in record order, each with its chance of nothing (byte 10), until the
  result holds M forms; later entries are not reached. A nested list's entry of count N is N rounds of that list
  when the nested list has the each-count flag (2), else one round of count N (IT1's count rule). Within the entry
  each form given joins the result when it is already there (its count grows) or when fewer than M forms are there;
  otherwise it is dropped. With entries of one form each it is `first_gave`.
- `forms_all`: the same joining rule, but every entry is reached (no stop once M forms are held), so a later entry
  that gives a form already held adds to it.
- `forms_round_stop`: as `first_forms`, but once M forms are held the remaining rounds of the same entry are not
  given either.

The evaluator works on roles only; the records come from the private input.
"""
from fractions import Fraction

from analyze_am1 import Lists
from analyze_it1 import EMPTY, Evaluator, mix

LVLM_VARIANTS = ("ignored", "first", "pick_first", "cap_after", "first_gave", "first_passed", "first_forms",
                 "forms_all", "forms_round_stop")
FORMS = ("first_forms", "forms_all", "forms_round_stop")


class Lists2(Lists):
    def round(self, role, depth):
        lst = self.inputs["lists"][role]
        m = lst.get("lvlm") or 0
        if self.v["lvlm"] in FORMS:
            if lst["lvlf"] & 4 and m:
                return self.forms(role, depth, lst, m)
            # Not a use-all list with LVLM: IT1's evaluator, where the LVLM variant plays no part.
            return Evaluator.round(self, role, depth)
        return super().round(role, depth)

    def forms(self, role, depth, lst, m):
        mode = self.v["lvlm"]
        key = (role, depth, mode)
        if key in self.memo:
            return self.memo[key]

        def put(o, form, count):
            held = dict(o)
            if form in held:
                held[form] += count
            elif len(held) < m:
                held[form] = count
            return tuple(sorted(held.items()))

        states = {(): Fraction(1)}
        for e in self.eligible(lst):
            q = self.entry_none(e)
            if "item" in e:
                rounds, sub = 1, ({((e["item"], e["count"]),): Fraction(1)} if e["count"] > 0 else EMPTY)
            elif self.inputs["lists"][e["list"]]["lvlf"] & 2:
                rounds, sub = e["count"], self.give(e["list"], 1, depth + 1)
            else:
                rounds, sub = 1, self.give(e["list"], e["count"], depth + 1)
            if mode == "forms_all":
                full, active = {}, dict(states)
            else:
                full = {o: p for o, p in states.items() if len(o) >= m}
                active = {o: p for o, p in states.items() if len(o) < m}
            after = dict(active)
            for _ in range(rounds):
                nxt = {}
                for o, p in after.items():
                    if mode == "forms_round_stop" and len(o) >= m:
                        nxt[o] = nxt.get(o, 0) + p
                        continue
                    for so, sp in sub.items():
                        n = o
                        for form, count in so:
                            n = put(n, form, count)
                        nxt[n] = nxt.get(n, 0) + p * sp
                after = nxt
            new = {o: p * q for o, p in active.items()} if q else {}
            for o, p in after.items():
                new[o] = new.get(o, 0) + p * (1 - q)
            for o, p in full.items():
                new[o] = new.get(o, 0) + p
            states = new
        result = dict(states)
        none = self.chance_none(lst)
        if none:
            result = mix([(1 - none, result), (none, EMPTY)])
        self.memo[key] = result
        return result


def projection(dist):
    """The distribution of (distinct forms, total count) of a distribution of outcomes."""
    out = {}
    for o, p in dist.items():
        k = (len(o), sum(c for _, c in o))
        out[k] = out.get(k, 0) + p
    return out


def distributions(inputs, role, level=1, globals_read=None, lvlg="replaces", variants=LVLM_VARIANTS):
    return {v: Lists2(inputs, dict(b10="chance_none_to_100", lvlg=lvlg, lvlm=v), level, globals_read or {}).give(role, 1)
            for v in variants}


def list_test(observed, dist):
    """(consistent, p, reason) of a list case's draws against one variant's exact distribution (docs/am2.md): an
    observed outcome of probability 0 rejects; otherwise IT1's goodness test on the outcomes (rare outcomes pooled)
    and the ordered test on (distinct forms, total count) (AM1's ammunition test, bins in count order) must both
    keep it at P_MIN. The second test sees what IT1's pooling hides when a list has many rare outcomes."""
    from collections import Counter
    from analyze_am1 import ordered_goodness
    from analyze_it1 import goodness
    ok1, p1, r1 = goodness(observed, dist)
    if not ok1 and p1 == 0.0 and "probability 0" in r1:
        return False, 0.0, r1
    proj_obs = Counter()
    for o, n in observed.items():
        proj_obs[(len(o), sum(c for _, c in o))] += n
    pd = projection(dist)
    # ordered_goodness sorts outcomes by their total count: give each projected key as a one-item outcome whose
    # count orders (distinct forms, total) together.
    enc = lambda k: (("p", k[0] * 100000 + k[1]),)
    ok2, p2, r2 = ordered_goodness(Counter({enc(k): n for k, n in proj_obs.items()}), {enc(k): p for k, p in pd.items()})
    return ok1 and ok2, min(p1, p2), f"outcomes: {r1}, p {p1:.3g}; distinct forms and total: {r2}, p {p2:.3g}"
