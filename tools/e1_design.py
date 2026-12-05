# SPDX-License-Identifier: MIT OR Apache-2.0
"""Experiment stimuli and command generation, without embedded game records."""
ROLES=("strength","perception","endurance","charisma","intelligence","agility","luck")
MODELS={"health":{"attribute":"endurance","purpose":"health"},
        "action_points":{"attribute":"agility","purpose":"action_points"},
        "carry_weight":{"attribute":"strength","purpose":"carry_weight"}}


def make_design(kind="minimal"):
    points=[]
    def add(level,role=None,value=1,purpose="full",merge=False):
        attributes=dict.fromkeys(ROLES,1)
        if role: attributes[role]=value
        if merge:
            for point in points:
                if point["level"]==level and point["attributes"]==attributes:
                    if purpose not in point["purposes"]:point["purposes"].append(purpose)
                    return
        points.append(dict(level=level,attributes=attributes,purposes=[purpose]))
    if kind=="minimal":
        for level in (1,2,3,5,10,20,35,50):
            for value in (1,2,5,10):add(level,"endurance",value,"health",True)
        for outcome,role in (("action_points","agility"),("carry_weight","strength")):
            for level in (1,50):
                for value in (1,5,10):add(level,role,value,outcome,True)
        for role in ROLES:
            if role not in {model["attribute"] for model in MODELS.values()}:
                add(1,role,10,"negative:"+role,True)
    elif kind=="full":
        for level in range(1,51):
            for role in ROLES:
                for value in range(1,11):add(level,role,value)
    elif kind=="validation":
        for level,role,value in ((1,None,1),(1,"endurance",10),(1,"agility",10),(1,"strength",10),
                                 (2,None,1),(2,"endurance",10),(50,"agility",10),(50,"strength",10)):
            add(level,role,value,"validation")
    else:raise ValueError("unknown E1 design")
    points.sort(key=lambda p:p["level"])
    for index,point in enumerate(points):point["id"]=f"p{index:04d}"
    return dict(kind=kind,points=points,models=MODELS,
                description="one axis at a time, sorted by increasing level")


def point_commands(point,roles):
    return ["player.setlevel "+str(point["level"])]+[
        f"player.setav {roles[role]['editor_id']} {point['attributes'][role]}" for role in ROLES]


def sequence_text(design,roles,step_wait_ms=500):
    lines=["# Private generated sequence; default harness runs one burst bat."]
    for point in design["points"]:
        lines+=point_commands(point,roles)+[f"wait {step_wait_ms}","snapshot "+point["id"]]
    return "\n".join(lines+["qqq",""])


def burst_commands(design,roles):
    return [command for point in design["points"] for command in point_commands(point,roles)+["ospsnap"]]
