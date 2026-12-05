# SPDX-License-Identifier: MIT OR Apache-2.0
"""Compare coefficient/reduction-bound hypotheses, without naming engine settings."""
import math
from combat_decomposition import decompose


def compare_candidate_bounds(windows,baselines,contexts,factor,exponent,lower,upper):
    if any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in (factor,exponent)):
        raise ValueError("decoded factor/exponent unavailable or invalid")
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in (lower,upper)) or not 0<=lower<=upper<=1:
        raise ValueError("decoded candidate limits unavailable or invalid")
    candidates=dict(unbounded=None,coefficient_limits=(lower,upper),reduction_limits=(1-upper,1-lower),
                    unity_ceiling=(lower,1),zero_floor=(0,upper),complement_floor=(1-upper,upper))
    reports={};positive=sum(w["health_loss"]>1e-4 for w in windows)
    for name,bounds in candidates.items():
        profiles=[];unexplained=[];explained=0
        for profile in sorted({w["profile"] for w in windows}):
            rows=[w for w in windows if w["profile"]==profile]
            context=contexts.get(str(profile),"default");basis=baselines.get(context,{})
            if not basis.get("types") or len({w["resistance"] for w in rows})!=1:
                unexplained += [w["tag"] for w in rows if w["health_loss"]>1e-4]
                profiles.append(dict(profile=profile,complete=False,reason="missing within-context R=0 basis or varying resistance"));continue
            result=decompose([w["health_loss"] for w in rows if w["health_loss"]>1e-4],basis["types"],rows[0]["resistance"],factor,exponent,bounds=bounds)
            missed=[]
            for row in rows:
                if row["health_loss"]<=1e-4:continue
                one=decompose([row["health_loss"]],basis["types"],row["resistance"],factor,exponent,bounds=bounds)
                if one["groups"][0]["solutions"]:explained+=1
                else:missed.append(row["tag"])
            unexplained+=missed;profiles.append(dict(profile=profile,context=context,**result,unexplained_windows=missed))
        reports[name]=dict(coefficient_bounds=bounds,positive_windows_explained=explained,unexplained_windows=unexplained,
                           all_positive_windows_explained=bool(positive) and not unexplained,profiles=profiles)
    matching=[name for name,report in reports.items() if report["all_positive_windows_explained"]]
    return dict(positive_windows=positive,models=reports,models_explaining_all=matching,
                unique_within_candidate_set=len(matching)==1,hit_count_identified=False,
                limitation="Candidate types and at most three hits are assumptions; numerical agreement does not identify engine implementation or setting causation")
