"""Project document defaults, the built-in library and migrations of older project files."""
from __future__ import annotations

import copy
import random
import string

from .jsnum import or_num, to_int32

_ID_CHARS = string.ascii_lowercase + string.digits


def uid() -> str:
    return "".join(random.choice(_ID_CHARS) for _ in range(7))


DEF_LIB = {
    "box": [
        {"id": "c1", "name": "RSC carton 400 × 300 × 250", "L": 400, "W": 300, "H": 250, "kg": 12, "maxLoad": 220, "label": "L", "rot": True},
        {"id": "c2", "name": "Display tray 600 × 400 × 150", "L": 600, "W": 400, "H": 150, "kg": 9, "maxLoad": 140, "label": "none", "rot": True},
        {"id": "c3", "name": "Shipper 300 × 200 × 220", "L": 300, "W": 200, "H": 220, "kg": 6.5, "maxLoad": 150, "label": "W", "rot": True},
        {"id": "c4", "name": "Bag-in-box 380 × 280 × 300", "L": 380, "W": 280, "H": 300, "kg": 15, "maxLoad": 300, "label": "none", "rot": True},
    ],
    "pallet": [
        {"id": "p1", "name": "Australian standard 1165 × 1165", "L": 1165, "W": 1165, "H": 150, "kg": 30, "oh": 0, "maxH": 1800, "maxKg": 1000},
        {"id": "p2", "name": "EUR 1200 × 800", "L": 1200, "W": 800, "H": 144, "kg": 25, "oh": 0, "maxH": 1800, "maxKg": 1000},
        {"id": "p3", "name": "ISO industrial 1200 × 1000", "L": 1200, "W": 1000, "H": 144, "kg": 28, "oh": 0, "maxH": 1800, "maxKg": 1200},
        {"id": "p4", "name": "GMA 48 × 40 in", "L": 1219, "W": 1016, "H": 140, "kg": 23, "oh": 0, "maxH": 1700, "maxKg": 1000},
        {"id": "p5", "name": "Half pallet 800 × 600", "L": 800, "W": 600, "H": 144, "kg": 12, "oh": 0, "maxH": 1400, "maxKg": 500},
    ],
    "pad": [
        {"id": "d1", "name": "Fibreboard slip sheet 3 mm", "t": 3, "kg": 0.9},
        {"id": "d2", "name": "Corrugated layer pad 4 mm", "t": 4, "kg": 1.2},
        {"id": "d3", "name": "Plastic layer pad 6 mm", "t": 6, "kg": 2.8},
    ],
    "gripper": [
        {"id": "g1", "name": "Vacuum, 2 zones side by side", "type": "vacuum", "preset": {"kind": "y", "n": 2, "gap": 0, "rows": 2, "cols": 2}, "margin": 15, "kg": 48, "hgt": 300, "cupD": 60, "cupPitch": 95, "cupMargin": 20, "cupKg": 4.5, "auto": True, "zones": [], "L": 0, "W": 0},
        {"id": "g2", "name": "Vacuum, 3 zones side by side", "type": "vacuum", "preset": {"kind": "y", "n": 3, "gap": 0, "rows": 2, "cols": 2}, "margin": 15, "kg": 62, "hgt": 300, "cupD": 60, "cupPitch": 95, "cupMargin": 20, "cupKg": 4.5, "auto": True, "zones": [], "L": 0, "W": 0},
        {"id": "g3", "name": "Vacuum, 2 zones end to end", "type": "vacuum", "preset": {"kind": "x", "n": 2, "gap": 0, "rows": 2, "cols": 2}, "margin": 15, "kg": 52, "hgt": 300, "cupD": 60, "cupPitch": 95, "cupMargin": 20, "cupKg": 4.5, "auto": True, "zones": [], "L": 0, "W": 0},
        {"id": "g4", "name": "Vacuum, 2 × 2 grid", "type": "vacuum", "preset": {"kind": "grid", "n": 4, "gap": 0, "rows": 2, "cols": 2}, "margin": 15, "kg": 78, "hgt": 320, "cupD": 60, "cupPitch": 95, "cupMargin": 20, "cupKg": 4.5, "auto": True, "zones": [], "L": 0, "W": 0},
        {"id": "g5", "name": "Clamp, single case", "type": "clamp", "preset": {"kind": "y", "n": 1, "gap": 0, "rows": 1, "cols": 1}, "margin": 60, "kg": 38, "hgt": 340, "cupD": 60, "cupPitch": 95, "cupMargin": 20, "cupKg": 4.5, "auto": True, "zones": [], "L": 0, "W": 0},
    ],
}

# Fields copied between a project and a saved library item, per kind.
LIBF = {
    "box": ["name", "L", "W", "H", "kg", "maxLoad", "label", "rot"],
    "pallet": ["name", "L", "W", "H", "kg", "oh", "maxH", "maxKg"],
    "pad": ["name", "t", "kg"],
    "gripper": ["name", "type", "preset", "margin", "kg", "hgt", "cupD", "cupPitch", "cupMargin", "cupKg", "auto", "zones", "L", "W"],
    # A machine config holds the equipment choice and every machine / robot-cell setting.
    "machine": ["name", "equip", "cell", "mech"],
}
LIBN = {"box": "case", "pallet": "pallet", "pad": "pad", "gripper": "gripper", "machine": "machine"}
LIB_KINDS = list(LIBF)

MECH_DEF = {
    "conv": {"vIn": 45, "gap": 50, "turnT": 0.9, "pushT": 1.8, "sqT": 1.5, "layerT": 4, "palletT": 12, "maxL": 1400, "maxW": 1400, "maxH": 2300},
    "cmp": {"vXY": 1200, "vZ": 600, "rotT": 0.6, "tPick": 0.5, "tPlace": 0.5, "appZ": 80, "handling": "dual", "palletT": 12, "maxL": 1300, "maxW": 1300, "maxH": 1900},
}

DEFAULT_CELL = {
    "side": "S", "robot": "Palletising robot 4-axis", "payload": 250, "reach": 3150, "baseAuto": True, "bx": 0, "by": -900,
    "padAuto": True, "padX": 2000, "padY": 580, "inX": -700, "inY": 580, "inZ": 850, "inDir": "x", "appZ": 150, "appXY": 30,
    "vMax": 2500, "vPlace": 400, "tPick": 0.35, "tRel": 0.25, "tPad": 6, "target": 14,
    "prog": "PL_PROG", "frame": 1, "tool": 1, "wobj": "wPallet", "tname": "tGripper",
    # Rockwell PLC recipe (robot fed one drop at a time by the PLC, e.g. NIRAS Wodonga MainModule).
    # Offsets are from the pallet centre at deck height, as drawn; rwRef* shifts that point if needed.
    "rwTag": "", "rwRefX": 0, "rwRefY": 0, "rwRefZ": 0, "rwTurn": 0, "rwStack": True, "rwMax": 200,
}
RW_KEYS = ("rwTag", "rwRefX", "rwRefY", "rwRefZ", "rwTurn", "rwStack", "rwMax")


def pick(o: dict, ks: list[str]) -> dict:
    return {k: copy.deepcopy(o[k]) for k in ks if k in o}


def migrate_gripper(g: dict | None) -> dict | None:
    if not g:
        return g
    if not g.get("preset"):
        g["preset"] = {"kind": g.get("layout") or "y", "n": g.get("n") or 2, "gap": g.get("gap") or 0, "rows": 2, "cols": 2}
    for k, d in zip(["hgt", "cupD", "cupPitch", "cupMargin", "cupKg"], [300, 60, 95, 20, 4.5]):
        if g.get(k) is None:
            g[k] = d
    if g.get("margin") is None:
        g["margin"] = 15
    zs = []
    for z in g.get("zones") or []:
        if z.get("rot") is not None:
            rot = z["rot"]
        else:
            rot = 90 if (z.get("w") is not None and z.get("h") is not None and z["w"] < z["h"]) else 0
        o = {"x": or_num(z.get("x"), 0), "y": or_num(z.get("y"), 0), "rot": rot, "nx": to_int32(z.get("nx")), "ny": to_int32(z.get("ny"))}
        if isinstance(z.get("cups"), list):
            o["cups"] = [{"x": or_num(c.get("x"), 0), "y": or_num(c.get("y"), 0)} for c in z["cups"]]
        zs.append(o)
    g["zones"] = zs
    for k in ("layout", "n", "gap"):
        g.pop(k, None)
    return g


def migrate_equip(p: dict) -> dict:
    if not p.get("equip"):
        p["equip"] = "robotN"
    p["mech"] = p.get("mech") or {}
    for k, d in MECH_DEF.items():
        p["mech"][k] = {**d, **(p["mech"].get(k) or {})}
    p["recipe"] = {"no": 1, "code": "", "customer": "", "line": "", "notes": "", **(p.get("recipe") or {})}
    return p


def default_project() -> dict:
    p = {
        "v": 2, "name": "New pallet program",
        "box": pick(DEF_LIB["box"][0], LIBF["box"]),
        "pallet": pick(DEF_LIB["pallet"][0], LIBF["pallet"]),
        "pad": {**pick(DEF_LIB["pad"][1], LIBF["pad"]), "rule": "first", "n": 2, "top": True},
        "gripper": pick(DEF_LIB["gripper"][0], LIBF["gripper"]),
        "cell": copy.deepcopy(DEFAULT_CELL),
        "target": "abb", "libRef": {"box": "c1", "pallet": "p1", "pad": "d2", "gripper": "g1"},
        "patterns": [], "layers": [],
    }
    migrate_gripper(p["gripper"])
    migrate_equip(p)
    return p


class NotAProject(ValueError):
    pass


def normalise_project(o) -> dict:
    """Merge a loaded or imported project onto the defaults (JS loadText)."""
    if not isinstance(o, dict) or not o.get("pallet") or not o.get("box") or not isinstance(o.get("patterns"), list) or not o["patterns"]:
        raise NotAProject("That is not a PalletLab project file.")
    d = default_project()
    p = {**d, **copy.deepcopy(o)}
    p["cell"] = {**d["cell"], **(o.get("cell") or {})}
    p["pad"] = {**d["pad"], **(o.get("pad") or {})}
    p["libRef"] = {**d["libRef"], **(o.get("libRef") or {})}
    migrate_gripper(p["gripper"])
    migrate_equip(p)
    return p
