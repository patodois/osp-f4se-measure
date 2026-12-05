# SPDX-License-Identifier: MIT OR Apache-2.0
"""Small-combination hypotheses for aggregate losses, without hit events."""
from fractions import Fraction
import itertools
import math


def clusters(values,tolerance=3.1e-5):
    groups=[]
    for value in sorted(v for v in values if type(v) in (int,float) and math.isfinite(v) and v>0):
        if groups and value-groups[-1][0]<=tolerance:groups[-1].append(value)
        else:groups.append([value])
    return [dict(observed=sum(g)/len(g),count=len(g),minimum=min(g),maximum=max(g)) for g in groups]


def combinations(types,maximum=3):
    if maximum not in (1,2,3):raise ValueError("at most three candidate hits per window")
    result=[]
    for size in range(1,maximum+1):
        for indices in itertools.combinations_with_replacement(range(len(types)),size):
            counts=[0]*len(types)
            for index in indices:counts[index]+=1
            result.append(tuple(counts))
    return result


def baseline_types(losses,tolerance=3.1e-5):
    """Reduce additive R=0 clusters; retain the excluded single-hit alternatives.

    Small rational normalization is an explicit model of float32 uncertainty,
    inferred only from R=0, never adjusted against positive-resistance outcomes.
    """
    groups=clusters(losses,tolerance)
    if not groups:return dict(types=[],groups=[],nonprimitive_candidates=[])
    reference=groups[0]["observed"];types=[];composites=[]
    for group in groups:
        raw=group["observed"];ratio=Fraction(raw/reference).limit_denominator(4)
        normalized=reference*float(ratio)
        magnitude=normalized if abs(normalized-raw)<=tolerance else raw
        alternatives=[list(c) for c in combinations(types) if abs(sum(n*t["magnitude"] for n,t in zip(c,types))-raw)<=tolerance] if types else []
        row=dict(**group,magnitude=magnitude,normalization_ratio=str(ratio) if magnitude==normalized else None,
                 normalization_residual=raw-magnitude)
        if alternatives:composites.append(dict(**row,additive_alternatives=alternatives,single_hit_not_excluded_by_zero_resistance_alone=True))
        else:types.append(dict(**row,label="H"+str(len(types)+1)))
    aliases=[]
    for divisor in (2,3):
        magnitudes=[t["magnitude"]/divisor for t in types];explanations=[]
        for group in groups:
            matches=[dict(counts=list(c),candidate_hits=sum(c)) for c in combinations(types)
                if max(abs(group[k]-sum(n*d for n,d in zip(c,magnitudes))) for k in ("minimum","maximum"))<=tolerance]
            explanations.append(dict(observed=group["observed"],solutions=matches))
        if all(row["solutions"] for row in explanations):
            aliases.append(dict(divisor=divisor,candidate_magnitudes=magnitudes,groups=explanations,r0_only=True))
    return dict(types=types,groups=groups,nonprimitive_candidates=composites,r0_subdivision_aliases=aliases,
                hit_types_identified=False,
                basis="Minimal additive basis of observed R=0 aggregate losses; missing singletons remain possible. Rational normalization and subdivision sensitivity are hypotheses, not an exhaustive search of latent types")


def transformed(damage,resistance,factor,exponent,bounds=None):
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in (damage,resistance,factor,exponent)) or damage<=0 or resistance<0 or factor<=0 or exponent<=0:
        raise ValueError("invalid model input")
    if bounds is not None:
        low,high=bounds
        if not 0<=low<=high<=1:raise ValueError("invalid candidate coefficient bounds")
    if resistance==0:return damage
    coefficient=(factor*damage/resistance)**exponent
    if bounds is not None:
        coefficient=max(low,min(high,coefficient))
    return damage*coefficient


def decompose(losses,types,resistance,factor,exponent,tolerance=3.1e-5,bounds=None):
    predictions=[transformed(t["magnitude"],resistance,factor,exponent,bounds) for t in types]
    choices=combinations(types);groups=[];unexplained=[]
    for group in clusters(losses,tolerance):
        solutions=[]
        for counts in choices:
            predicted=sum(n*v for n,v in zip(counts,predictions));residual=group["observed"]-predicted
            if max(abs(group[key]-predicted) for key in ("minimum","maximum"))<=tolerance:
                solutions.append(dict(counts=dict(zip([t["label"] for t in types],counts)),candidate_hits=sum(counts),predicted=predicted,residual=residual))
        solutions.sort(key=lambda x:(x["candidate_hits"],abs(x["residual"]),tuple(x["counts"].values())))
        row=dict(**group,solutions=solutions,simplest=solutions[0] if solutions else None,ambiguous=len(solutions)>1)
        groups.append(row)
        if not solutions:unexplained.append(row)
    return dict(resistance=resistance,groups=groups,unexplained=unexplained,hit_count_identified=False,
                ambiguity_scope="within the selected basis; missing singleton types and alternative R=0 bases are not excluded",
                maximum_candidate_hits=3,tolerance=tolerance,bounds_hypothesis=bounds,
                assumption="minimal candidate types and at most three hits; other attack magnitudes remain possible")
