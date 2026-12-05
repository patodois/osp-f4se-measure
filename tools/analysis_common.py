# SPDX-License-Identifier: MIT OR Apache-2.0
"""Small, dependency-free numerical helpers for observational experiments."""
import json
import math
from pathlib import Path


def load_run(directory):
    directory = Path(directory)
    result = json.loads((directory/"result.json").read_text())
    provenance = json.loads((directory/"provenance.json").read_text())
    snapshots = {}
    for entry in result["captures"]:
        snapshots[entry["tag"]] = json.loads((directory/entry["path"]).read_text())
    return result, provenance, snapshots


def actor_values(snapshot, roles):
    rows = {row["form_id"]: row for row in snapshot["player"]["actor_values"] if row.get("form_id")}
    return {role: rows.get(record["form_id"]) for role, record in roles.items()}


def solve(matrix, vector):
    n = len(vector)
    work = [list(row)+[value] for row, value in zip(matrix,vector)]
    for column in range(n):
        pivot = max(range(column,n),key=lambda i:abs(work[i][column]))
        if abs(work[pivot][column]) < 1e-9:
            raise ValueError("rank-deficient experiment; formula is not identifiable")
        work[column], work[pivot] = work[pivot], work[column]
        scale = work[column][column]
        work[column] = [x/scale for x in work[column]]
        for row in range(n):
            if row != column:
                scale = work[row][column]
                work[row] = [a-scale*b for a,b in zip(work[row],work[column])]
    return [row[-1] for row in work]


def fit(features, outcomes):
    if not features or len(features) != len(outcomes):
        raise ValueError("no complete observations")
    n = len(features[0])
    if len(features) < n:
        raise ValueError("insufficient observations")
    coefficients = solve([[sum(row[i]*row[j] for row in features) for j in range(n)] for i in range(n)],
                         [sum(row[i]*value for row,value in zip(features,outcomes)) for i in range(n)])
    residuals = [value-sum(c*x for c,x in zip(coefficients,row)) for row,value in zip(features,outcomes)]
    return dict(coefficients=coefficients, max_abs_residual=max(map(abs,residuals)),
                rms_residual=math.sqrt(sum(r*r for r in residuals)/len(residuals)), observations=len(outcomes))


def numeric_settings(snapshot):
    result = {}
    for row in snapshot.get("game_settings",{}).get("items",[]):
        value=row.get("value")
        if row.get("found") is True and type(value) in (int,float) and math.isfinite(value):
            result[row["name"]]=value
    return result


def matches_settings(value, settings, words):
    return [name for name,actual in settings.items() if any(word in name.casefold() for word in words)
            and math.isclose(value,actual,rel_tol=1e-5,abs_tol=1e-5)]
