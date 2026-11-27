"""Everything the browser needs to draw a project, worked out on the server.

The client is thin: it draws what is in this payload and sends edits back as actions.
"""
from __future__ import annotations

import math

from .core import EQ
from .codegen import GEN_META


def clean(v):
    """Make a structure JSON-safe: drop object references, turn inf/nan into None."""
    if isinstance(v, float):
        return v if math.isfinite(v) else None
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, set):
        return [clean(x) for x in v]
    return v


def _row_out(r):
    return {"y0": r["y0"], "y1": r["y1"], "x0": r["x0"], "x1": r["x1"], "depth": r["depth"], "al": r["al"], "c": r["c"],
            "ids": [it["b"]["id"] for it in r["items"]]}


def _sp_out(sp):
    return {"rows": [{"i": r["i"], "pat": r["l"]["pat"], "pad": bool(r["l"].get("pad")), "hasPat": r["p"] is not None, "zb": r["zb"], "zt": r["zt"], "n": r["n"]} for r in sp["rows"]],
            "stackH": sp["stackH"], "totalH": sp["totalH"], "kg": sp["kg"], "boxes": sp["boxes"], "pads": sp["pads"]}


def derive(e, include: set[str] | frozenset = frozenset()) -> dict:
    """Compute the full view model. `include` may add 'sim' (robot timeline), 'msim' (machine timeline), 'code'."""
    e.dirty()
    e.build_steps()
    e.compute_candidates()
    A = e.analyse()
    P = e.P
    Z = e.zones()
    zones_out = []
    for z in Z:
        zones_out.append({**{k: z[k] for k in ("x", "y", "rot", "w", "h", "nx", "ny")}, "manual": z["cups"] is not None,
                          "cupsRel": e.zone_cups_rel(z), "autoCount": e.auto_cup_count(z)})
    pats = {}
    conv = e.is_conv()
    for p in P["patterns"]:
        m = e.box_map(p)
        eg = e.effective_groups(p)
        groups = []
        for g in eg:
            pl = e.group_plan(p, g, m)
            groups.append({"id": g["id"], "boxIds": g["boxIds"], "mode": g.get("mode"), "flip": bool(g.get("flip")), "rev": bool(g.get("rev")),
                           "single": bool(g.get("single")), "plan": {"drops": pl["drops"], "zoneOf": pl["zoneOf"], "warn": pl["warn"], "resid": pl["resid"], "mixed": pl["mixed"]}})
        labels = e.conv_labels(p) if conv else e.seq_labels(p)
        rows = e.rows_of(p) if conv else None
        pats[p["id"]] = {"issues": e.pat_issues(p), "lab": labels["lab"], "gi": labels["gi"], "groups": groups,
                         "rows": None if rows is None else [_row_out(r) for r in rows]}
    ph = e.physics()
    falls = [{"key": k, "layer": f["layer"], "id": f["b"]["id"], "b": {"x": f["b"]["x"], "y": f["b"]["y"], "rot": f["b"]["rot"]}, "R": f["R"], "zb": f["zb"], "H": f["H"],
              "kind": f["kind"], "axis": f.get("axis"), "dir": f.get("dir"), "pivot": f.get("pivot"), "land": f["land"], "ground": f["ground"], "delay": f["delay"]}
             for k, f in ph["falls"].items()]
    out = {
        "steps": e.STEPS,
        "targets": [{"key": k, "name": GEN_META[k]["name"], "sub": GEN_META[k]["sub"], "ext": GEN_META[k]["ext"]} for k in e.targets_for()],
        "cands": e.cands,
        "zones": zones_out,
        "cupGeom": e.cup_geom(),
        "cupIssues": e.cup_issues(),
        "gripIssues": e.grip_issues(),
        "patterns": pats,
        "analysis": {"list": A["list"], "boxIss": {str(k): v for k, v in A["boxIss"].items()}, "sp": _sp_out(A["sp"]), "est": A["est"],
                     "off": A["off"], "bestN": A["bestN"], "util": A["util"]},
        "physics": {"falls": falls, "count": ph["count"]},
        "approach": e.approach_vec(),
        "usesPads": e.uses_pads(),
        "isRobot": e.is_robot(),
    }
    if e.is_robot():
        S = e.get_sim()
        out["simSummary"] = {"T": S["T"], "picks": S["picks"], "unreach": list(dict.fromkeys(S["unreach"]))}
    if "sim" in include and e.is_robot():
        S = e.get_sim()
        out["sim"] = {**{k: S[k] for k in ("segs", "pads", "unreach", "T", "G", "home", "pd", "magBase", "np", "picks", "aPick", "conv")},
                      "cases": [{"layer": c["layer"], "b": c["b"], "zi": c["zi"], "zb": c["zb"], "appear": c["appear"], "arrive": c["arrive"], "attach": c["attach"], "release": c["release"]} for c in S["cases"]]}
    if e.is_mech():
        D = e.ms_data()
        out["msSummary"] = {"T": D["T"], "lay": D["lay"]}
        if "msim" in include:
            out["msim"] = D
    if "code" in include:
        out["code"] = e.cur_code()
    return clean(out)


def meta() -> dict:
    """Static reference data the client shows (equipment types and file targets)."""
    return {"EQ": EQ, "GEN": {k: {kk: v[kk] for kk in ("name", "sub", "ext")} for k, v in GEN_META.items()}}
