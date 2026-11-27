"""PalletLab engine: geometry, layer generators, pick sequencing, stacking and the gravity check.

This is a line-by-line port of the JavaScript engine in the original single-file app
(legacy/PalletLab.html). Function names follow the original so the two can be compared,
and tests/test_parity.py checks the outputs against the original running in Node.
"""
from __future__ import annotations

import math
from functools import cmp_to_key

from .jsnum import (INF, fmt, hypot, js_max, js_min, js_round, jsmod, norm180, or_num, plus, r1,
                    to_int32)
from .model import DEFAULT_CELL, RW_KEYS, migrate_equip, migrate_gripper, uid

D2R = math.pi / 180
OLDK = ["case", "pallet", "pad", "gripper", "pattern", "stack", "cycle", "sim", "transfer"]

EQ = {
    "conv": {"t": "Conventional palletiser", "fam": "Mechanical", "s": "Row and layer forming", "d": "High-level machine. A lift-and-turn station turns cases, row and layer gates build each layer in rows, and the layer is squeezed on all four sides before it goes down onto the pallet. Suits high speeds, over 60 cases per minute."},
    "cmp": {"t": "Compact modular palletiser (CMP)", "fam": "Mechanical", "s": "Servo gantry, one case at a time", "d": "A multi-axis servo gantry places one case at a time with a vacuum pick-and-place head. Small footprint (about 3.0 × 1.9 m), low to mid speed, and it can build any pattern."},
    "robot1": {"t": "Robot, single pick", "fam": "Robotic", "s": "One case per pick", "d": "A palletising robot picks and places one case at a time."},
    "robotN": {"t": "Robot, multiple pick", "fam": "Robotic", "s": "Several cases per pick", "d": "A palletising robot picks several cases at once and drops them together or one by one (multi-drop)."},
}

SDEF = {
    "case": {"k": "case", "t": "Case", "s": "Size and weight", "view": "case", "d": "Pick a saved case or type in its size."},
    "pallet": {"k": "pallet", "t": "Pallet", "s": "Size and limits", "view": "pallet", "d": "Pick a saved pallet or type in its size and limits."},
    "equip": {"k": "equip", "t": "Equipment", "s": "Palletiser type", "view": "equip", "d": "Choose the machine that will build this pallet."},
    "gripper": {"k": "gripper", "t": "Gripper", "s": "Zones and cups", "view": "grip", "d": "How many cases the gripper holds and where its cups sit."},
    "pattern": {"k": "pattern", "t": "Pattern", "s": "Layer layout", "view": "2d", "d": "Pick a layout, then drag cases to adjust."},
    "patternRows": {"k": "pattern", "t": "Pattern", "s": "Rows of cases", "view": "2d", "d": "Each layer is built from rows. Pick a layout, then click a case to turn it."},
    "pad": {"k": "pad", "t": "Layer pad", "s": "Sheets", "view": "3d", "d": "Sheets between layers, and where they go."},
    "stack": {"k": "stack", "t": "Pallet pattern", "s": "Layer order", "view": "3d", "d": "Which pattern goes on each layer."},
    "cycle": {"k": "cycle", "t": "Pick cycle", "s": "Picks and drops", "view": "2d", "d": "Which cases the robot picks together, and in what order."},
    "place": {"k": "cycle", "t": "Place order", "s": "Gantry sequence", "view": "2d", "d": "The order the gantry places each case, and its speeds."},
    "rows": {"k": "rows", "t": "Row forming", "s": "Rows and timing", "view": "2d", "d": "How the machine forms each layer, row by row, and its timing."},
    "sim": {"k": "sim", "t": "Simulate", "s": "Watch the robot", "view": "sim", "d": "Press Play to watch the robot build the pallet."},
    "msim": {"k": "sim", "t": "Simulate", "s": "Watch the machine", "view": "msim", "d": "Press Play to watch the machine build the pallet."},
    "transfer": {"k": "transfer", "t": "Recipe", "s": "Save and send", "view": "code", "d": "Name the recipe, save it, and make the file for the machine."},
}

ROBOT_T = ["abb", "kuka", "fanuc", "ur", "siemens", "rockwell", "csv", "json"]
MECH_T = ["mechS7", "mechCSV", "mechJSON"]
RTOL = 0.8


def rot_v(x, y, a):
    c, s = math.cos(a * D2R), math.sin(a * D2R)
    return {"x": x * c - y * s, "y": x * s + y * c}


def norm_deg(a):
    a = jsmod(jsmod(a, 360) + 360, 360)
    return a - 360 if a > 180 else a


def ovl(a, b, e=0.5):
    return a["x0"] < b["x1"] - e and b["x0"] < a["x1"] - e and a["y0"] < b["y1"] - e and b["y0"] < a["y1"] - e


def inter(a, b):
    return max(0, min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])) * max(0, min(a["y1"], b["y1"]) - max(a["y0"], b["y0"]))


def mod180(v):
    """((v%180)+180)%180"""
    return jsmod(jsmod(v, 180) + 180, 180)


def perms(N, n, lim):
    out, cur, used = [], [], [False] * N

    def rec():
        if len(out) >= lim:
            return
        if len(cur) == n:
            out.append(cur[:])
            return
        for k in range(N):
            if used[k]:
                continue
            used[k] = True
            cur.append(k)
            rec()
            cur.pop()
            used[k] = False

    rec()
    return out


class Engine:
    """Holds one project document and computes everything derived from it.

    `ui` carries the few pieces of client view state some actions depend on
    (current layer, selection, focused group, selected gripper zone / cup).
    """

    def __init__(self, project: dict, ui: dict | None = None):
        self.P = project
        ui = ui or {}
        self.ui = {
            "layer": int(ui.get("layer") or 0),
            "sel": list(ui.get("sel") or []),
            "focusGroup": ui.get("focusGroup"),
            "gsel": -1 if ui.get("gsel") is None else int(ui.get("gsel")),
            "gcup": ui.get("gcup"),
        }
        self.PLAN: dict = {}
        self._phys = None
        self._sim = None
        self._ms = None
        self.cands: list = []
        self.STEPS: list = []
        self.messages: list[str] = []
        migrate_equip(self.P)
        migrate_gripper(self.P["gripper"])
        for k in RW_KEYS:
            self.P["cell"].setdefault(k, DEFAULT_CELL[k])
        self.build_steps()

    # ------------------------------------------------------------------ helpers
    def toast(self, msg: str):
        self.messages.append(msg)

    def dirty(self):
        """Drop cached results after the project changes."""
        self.PLAN.clear()
        self._phys = None
        self._sim = None
        self._ms = None

    def is_robot(self):
        e = self.P.get("equip")
        return not e or e[0] == "r"

    def is_conv(self):
        return self.P.get("equip") == "conv"

    def is_cmp(self):
        return self.P.get("equip") == "cmp"

    def is_mech(self):
        return self.is_conv() or self.is_cmp()

    def targets_for(self):
        return MECH_T if self.is_mech() else ROBOT_T

    def build_steps(self):
        e = self.P.get("equip") or "robotN"
        if e == "conv":
            rest = ["patternRows", "pad", "stack", "rows", "msim", "transfer"]
        elif e == "cmp":
            rest = ["pattern", "pad", "stack", "place", "msim", "transfer"]
        else:
            rest = ["gripper", "pattern", "pad", "stack", "cycle", "sim", "transfer"]
        self.STEPS = [SDEF[k] for k in ["case", "pallet", "equip"] + rest]

    def SI(self, k):
        for i, s in enumerate(self.STEPS):
            if s["k"] == k:
                return i
        return -1

    def pat(self, pid):
        for p in self.P["patterns"]:
            if p["id"] == pid:
                return p
        return None

    def cur_pat(self):
        layers = self.P["layers"]
        li = self.ui["layer"]
        l = layers[li] if 0 <= li < len(layers) else None
        return (l and self.pat(l["pat"])) or (self.P["patterns"][0] if self.P["patterns"] else None)

    @staticmethod
    def box_map(p):
        return {b["id"]: b for b in p["boxes"]}

    def U(self):
        o = self.P["pallet"]["oh"]
        return {"x0": -o, "y0": -o, "x1": self.P["pallet"]["L"] + o, "y1": self.P["pallet"]["W"] + o}

    def dims_rot(self, rot):
        B = self.P["box"]
        return [B["W"], B["L"]] if norm180(rot) != 0 else [B["L"], B["W"]]

    def rect_of(self, b):
        w, h = self.dims_rot(b["rot"])
        return {"x0": b["x"] - w / 2, "x1": b["x"] + w / 2, "y0": b["y"] - h / 2, "y1": b["y"] + h / 2}

    def next_letter(self):
        used = {p["name"] for p in self.P["patterns"]}
        for i in range(26):
            n = chr(65 + i)
            if n not in used:
                return n
        return "P" + str(len(self.P["patterns"]) + 1)

    # ------------------------------------------------------------------ gripper zones and cups
    def zones(self):
        G, B = self.P["gripper"], self.P["box"]
        src = G["zones"] if G.get("zones") else [{"x": 0, "y": 0, "rot": 0}]
        out = []
        for z in src:
            r = 90 if mod180(z.get("rot") or 0) else 0
            out.append({"x": plus(z.get("x")), "y": plus(z.get("y")), "rot": r, "w": B["W"] if r else B["L"], "h": B["L"] if r else B["W"],
                        "nx": to_int32(z.get("nx")), "ny": to_int32(z.get("ny")), "cups": z["cups"] if isinstance(z.get("cups"), list) else None})
        return out

    def rebuild_zones(self):
        g, B = self.P["gripper"], self.P["box"]
        if not g.get("preset"):
            g["preset"] = {"kind": "y", "n": 2, "gap": 0, "rows": 2, "cols": 2}
        pr = g["preset"]
        L, W, gap, old = B["L"], B["W"], or_num(pr.get("gap"), 0), g.get("zones") or []
        g["zones"] = []
        if pr.get("kind") == "grid":
            R = max(1, min(4, to_int32(pr.get("rows"))))
            Cc = max(1, min(4, to_int32(pr.get("cols"))))
            for j in range(R):
                for i in range(Cc):
                    g["zones"].append({"x": r1((i - (Cc - 1) / 2) * (L + gap)), "y": r1(((R - 1) / 2 - j) * (W + gap)), "rot": 0})
        else:
            n = max(1, min(8, to_int32(pr.get("n"))))
            pr["n"] = n
            for k in range(n):
                off = k - (n - 1) / 2
                g["zones"].append({"x": r1(off * (L + gap)), "y": 0, "rot": 0} if pr.get("kind") == "x" else {"x": 0, "y": r1(off * (W + gap)), "rot": 0})
        del g["zones"][8:]
        for k, z in enumerate(g["zones"]):
            o = old[k] if k < len(old) else (old[0] if old else None)
            if o:
                z["nx"] = to_int32(o.get("nx"))
                z["ny"] = to_int32(o.get("ny"))
        self.fit_frame()
        g["auto"] = True
        self.dirty()

    def fit_frame(self):
        g = self.P["gripper"]
        m = or_num(g.get("margin"), 0)
        ex = ey = 0
        for z in self.zones():
            ex = max(ex, abs(z["x"]) + z["w"] / 2)
            ey = max(ey, abs(z["y"]) + z["h"] / 2)
        g["L"] = r1(2 * ex + 2 * m)
        g["W"] = r1(2 * ey + 2 * m)

    def cup_geom(self):
        G = self.P["gripper"]
        return {"d": max(10, or_num(G.get("cupD"), 60)), "pt": max(10, or_num(G.get("cupPitch"), 95)), "m": max(0, or_num(G.get("cupMargin"), 0))}

    def auto_cup_count(self, z):
        cg = self.cup_geom()
        d, pt, m = cg["d"], cg["pt"], cg["m"]
        aX, aY = z["w"] - 2 * m, z["h"] - 2 * m
        return [min(12, math.floor((aX - d) / pt + 1e-6) + 1) if aX >= d else 1,
                min(12, math.floor((aY - d) / pt + 1e-6) + 1) if aY >= d else 1]

    def zone_cups_rel(self, z):
        if z.get("cups") is not None:
            return [{"x": plus(c["x"]), "y": plus(c["y"])} for c in z["cups"]]
        fx, fy = self.auto_cup_count(z)
        nx = min(12, z["nx"]) if z["nx"] > 0 else fx
        ny = min(12, z["ny"]) if z["ny"] > 0 else fy
        pt = self.cup_geom()["pt"]
        return [{"x": r1((i - (nx - 1) / 2) * pt), "y": r1(((ny - 1) / 2 - j) * pt)} for j in range(ny) for i in range(nx)]

    def zone_cups(self, z):
        return [{"x": r1(z["x"] + c["x"]), "y": r1(z["y"] + c["y"])} for c in self.zone_cups_rel(z)]

    def cup_issues(self):
        res = {"cups": {}, "zones": []}
        if self.P["gripper"].get("type") != "vacuum":
            return res
        cg = self.cup_geom()
        d, m = cg["d"], cg["m"]
        for k, z in enumerate(self.zones()):
            cs = self.zone_cups_rel(z)
            zi = {"k": k, "n": len(cs), "over": 0, "off": 0, "edge": 0, "manual": z["cups"] is not None}
            for i, c in enumerate(cs):
                e = min(z["w"] / 2 - abs(c["x"]) - d / 2, z["h"] / 2 - abs(c["y"]) - d / 2)
                sev = None
                if e < -0.5:
                    sev = "bad"
                    zi["off"] += 1
                elif e < m - 0.5:
                    sev = "warn"
                    zi["edge"] += 1
                for j in range(len(cs)):
                    if j != i and hypot(cs[j]["x"] - c["x"], cs[j]["y"] - c["y"]) < d - 0.5:
                        sev = "bad"
                        if j > i:
                            zi["over"] += 1
                if sev:
                    res["cups"][f"{k}:{i}"] = sev
            res["zones"].append(zi)
        return res

    @staticmethod
    def zone_rect(z):
        return {"x0": z["x"] - z["w"] / 2, "x1": z["x"] + z["w"] / 2, "y0": z["y"] - z["h"] / 2, "y1": z["y"] + z["h"] / 2}

    def grip_issues(self):
        Z, G = self.zones(), self.P["gripper"]
        bad, out = [], []
        for i in range(len(Z)):
            a = self.zone_rect(Z[i])
            if a["x0"] < -G["L"] / 2 - 0.5 or a["x1"] > G["L"] / 2 + 0.5 or a["y0"] < -G["W"] / 2 - 0.5 or a["y1"] > G["W"] / 2 + 0.5:
                if i not in out:
                    out.append(i)
            for j in range(i + 1, len(Z)):
                if ovl(a, self.zone_rect(Z[j])):
                    for q in (i, j):
                        if q not in bad:
                            bad.append(q)
        return {"bad": bad, "out": out}

    # ------------------------------------------------------------------ pattern issues
    def pat_issues(self, p):
        over, out, out_mm = [], [], {}
        u = self.U()
        rs = [self.rect_of(b) for b in p["boxes"]]
        for i, r in enumerate(rs):
            mm = max(u["x0"] - r["x0"], r["x1"] - u["x1"], u["y0"] - r["y0"], r["y1"] - u["y1"])
            bid = p["boxes"][i]["id"]
            if mm > 0.5:
                if bid not in out:
                    out.append(bid)
                out_mm[bid] = mm
            for j in range(i + 1, len(rs)):
                if ovl(r, rs[j]):
                    for q in (bid, p["boxes"][j]["id"]):
                        if q not in over:
                            over.append(q)
        return {"over": over, "out": out, "outMM": out_mm}

    # ------------------------------------------------------------------ generators
    @staticmethod
    def grid_items(w, h, bw, bh, rot):
        nx, ny = math.floor((w + 1e-6) / bw), math.floor((h + 1e-6) / bh)
        return [{"x": (i + .5) * bw, "y": (j + .5) * bh, "rot": rot} for i in range(nx) for j in range(ny)]

    def centre_items(self, items):
        if not items:
            return items
        x0 = y0 = 1e9
        x1 = y1 = -1e9
        for i in items:
            r = self.rect_of(i)
            x0, y0, x1, y1 = min(x0, r["x0"]), min(y0, r["y0"]), max(x1, r["x1"]), max(y1, r["y1"])
        dx = self.P["pallet"]["L"] / 2 - (x0 + x1) / 2
        dy = self.P["pallet"]["W"] / 2 - (y0 + y1) / 2
        return [{"x": r1(i["x"] + dx), "y": r1(i["y"] + dy), "rot": i["rot"]} for i in items]

    def usable_wh(self):
        u = self.U()
        return [u["x1"] - u["x0"], u["y1"] - u["y0"]]

    def gen_column(self, rot):
        X, Y = self.usable_wh()
        bw, bh = self.dims_rot(rot)
        return self.centre_items(self.grid_items(X, Y, bw, bh, rot))

    def gen_block(self):
        X, Y = self.usable_wh()
        L, W = self.P["box"]["L"], self.P["box"]["W"]
        memo = {}
        rot = self.P["box"].get("rot") is not False

        def cuts(length):
            s = {}
            a = 0
            while a * L < length:
                b = 0
                while a * L + b * W < length:
                    v = a * L + b * W
                    if v > 0:
                        s[v] = True
                    b += 1
                a += 1
            return list(s)

        def best(w, h, d):
            k = (w, h, d)
            if k in memo:
                return memo[k]
            g0 = self.grid_items(w, h, L, W, 0)
            g1 = self.grid_items(w, h, W, L, 90) if rot else []
            r = {"n": len(g0), "items": g0} if len(g0) >= len(g1) else {"n": len(g1), "items": g1}
            if d > 0:
                for c in cuts(w):
                    A, Bq = best(c, h, d - 1), best(w - c, h, d - 1)
                    if A["n"] + Bq["n"] > r["n"]:
                        r = {"n": A["n"] + Bq["n"], "items": A["items"] + [{"x": i["x"] + c, "y": i["y"], "rot": i["rot"]} for i in Bq["items"]]}
                for c in cuts(h):
                    A, Bq = best(w, c, d - 1), best(w, h - c, d - 1)
                    if A["n"] + Bq["n"] > r["n"]:
                        r = {"n": A["n"] + Bq["n"], "items": A["items"] + [{"x": i["x"], "y": i["y"] + c, "rot": i["rot"]} for i in Bq["items"]]}
            memo[k] = r
            return r

        return self.centre_items(best(X, Y, 3)["items"])

    def gen_pinwheel(self):
        X, Y = self.usable_wh()
        BX = self.P["box"]
        best = {"n": 0, "items": []}

        def hit(a, b):
            return a["x0"] < b["x0"] + b["w"] - 0.1 and b["x0"] < a["x0"] + a["w"] - 0.1 and a["y0"] < b["y0"] + b["h"] - 0.1 and b["y0"] < a["y0"] + a["h"] - 0.1

        empty = {"x0": 0, "y0": 0, "w": 0, "h": 0, "bw": 1, "bh": 1, "rot": 0}
        for L, W, ra, rb in [[BX["L"], BX["W"], 0, 90], [BX["W"], BX["L"], 90, 0]]:
            a1 = 0
            while a1 * L <= X:
                b1 = 0
                while b1 * W <= Y:
                    r2 = 0
                    while r2 * L <= Y:
                        c3 = 0
                        while c3 * L <= X:
                            n2 = math.floor((X - a1 * L) / W)
                            m3 = math.floor((Y - r2 * L) / W)
                            n4 = math.floor((X - c3 * L) / W)
                            m4 = math.floor((Y - b1 * W) / L)
                            B = [{"x0": 0, "y0": 0, "w": a1 * L, "h": b1 * W, "bw": L, "bh": W, "rot": ra},
                                 {"x0": X - n2 * W, "y0": 0, "w": n2 * W, "h": r2 * L, "bw": W, "bh": L, "rot": rb},
                                 {"x0": X - c3 * L, "y0": Y - m3 * W, "w": c3 * L, "h": m3 * W, "bw": L, "bh": W, "rot": ra},
                                 {"x0": 0, "y0": Y - m4 * L, "w": n4 * W, "h": m4 * L, "bw": W, "bh": L, "rot": rb}]
                            B = [b if (b["w"] > 0 and b["h"] > 0) else dict(empty) for b in B]
                            bl = [b for b in B if b["w"] > 0]
                            bad = False
                            for i in range(len(bl)):
                                if bad:
                                    break
                                for j in range(i + 1, len(bl)):
                                    if hit(bl[i], bl[j]):
                                        bad = True
                                        break
                            if not bad:
                                cx0 = max(B[0]["w"], B[3]["w"])
                                cx1 = min(X - B[1]["w"], X - B[2]["w"])
                                cy0 = max(B[0]["h"], B[1]["h"])
                                cy1 = min(Y - B[2]["h"], Y - B[3]["h"])
                                if cx1 - cx0 > 0 and cy1 - cy0 > 0:
                                    g0 = self.grid_items(cx1 - cx0, cy1 - cy0, BX["L"], BX["W"], 0)
                                    g1 = self.grid_items(cx1 - cx0, cy1 - cy0, BX["W"], BX["L"], 90)
                                    g = [g0, BX["L"], BX["W"], 0] if len(g0) >= len(g1) else [g1, BX["W"], BX["L"], 90]
                                    if g[0]:
                                        nx = math.floor((cx1 - cx0) / g[1] + 1e-6)
                                        ny = math.floor((cy1 - cy0) / g[2] + 1e-6)
                                        bl.append({"x0": (cx0 + cx1) / 2 - nx * g[1] / 2, "y0": (cy0 + cy1) / 2 - ny * g[2] / 2, "w": nx * g[1], "h": ny * g[2], "bw": g[1], "bh": g[2], "rot": g[3]})
                                n = sum(js_round(b["w"] / b["bw"]) * js_round(b["h"] / b["bh"]) for b in bl)
                                if n > best["n"]:
                                    items = []
                                    for b in bl:
                                        for i in self.grid_items(b["w"], b["h"], b["bw"], b["bh"], b["rot"]):
                                            items.append({"x": i["x"] + b["x0"], "y": i["y"] + b["y0"], "rot": i["rot"]})
                                    best = {"n": n, "items": items}
                            c3 += 1
                        r2 += 1
                    b1 += 1
                a1 += 1
        return self.centre_items(best["items"])

    def gen_brick(self):
        X, Y = self.usable_wh()
        L, W = self.P["box"]["L"], self.P["box"]["W"]
        items = []
        ny = math.floor(Y / W)
        for j in range(ny):
            off = L / 2 if j % 2 else 0
            nx = math.floor((X - off) / L)
            for i in range(nx):
                items.append({"x": off + (i + .5) * L, "y": (j + .5) * W, "rot": 0})
        return self.centre_items(items)

    def compute_candidates(self):
        if self.is_conv():
            lst = self.row_cands()
        else:
            rot = self.P["box"].get("rot") is not False
            lst = [{"name": "Best block", "desc": "Blocks in two directions", "items": self.gen_block()}]
            if rot:
                lst.append({"name": "Pinwheel", "desc": "Four blocks round the centre", "items": self.gen_pinwheel()})
            lst.append({"name": "Column", "desc": "All lengthwise along X", "items": self.gen_column(0)})
            if rot:
                lst.append({"name": "Column, turned", "desc": "All lengthwise along Y", "items": self.gen_column(90)})
            lst.append({"name": "Brick", "desc": "Rows offset by half a case", "items": self.gen_brick()})
        mx = max([0] + [len(c["items"]) for c in lst])
        for c in lst:
            c["best"] = len(c["items"]) == mx and mx > 0
        self.cands = lst
        return lst

    # ------------------------------------------------------------------ sequencing
    def robot_key(self, x, y):
        L, W = self.P["pallet"]["L"], self.P["pallet"]["W"]
        s = self.P["cell"].get("side")
        if s == "N":
            return [W - y, x]
        if s == "W":
            return [x, y]
        if s == "E":
            return [L - x, y]
        return [y, x]

    def cmp_pos(self, a, b):
        t = min(self.P["box"]["L"], self.P["box"]["W"]) / 2
        ka, kb = self.robot_key(a["x"], a["y"]), self.robot_key(b["x"], b["y"])
        da, db = js_round(ka[0] / t), js_round(kb[0] / t)
        return db - da if da != db else ka[1] - kb[1]

    @staticmethod
    def centroid(bs):
        return {"x": sum(b["x"] for b in bs) / len(bs), "y": sum(b["y"] for b in bs) / len(bs)}

    def sort_groups(self, p):
        m = self.box_map(p)
        for g in p["groups"]:
            g["boxIds"] = [i for i in g["boxIds"] if i in m]
            g["boxIds"].sort(key=cmp_to_key(lambda a, b: self.cmp_pos(m[a], m[b])))
            if g.get("rev"):
                g["boxIds"].reverse()
        p["groups"] = [g for g in p["groups"] if g["boxIds"]]
        if not p.get("lockOrder"):
            p["groups"].sort(key=cmp_to_key(lambda a, b: self.cmp_pos(self.centroid([m[i] for i in a["boxIds"]]), self.centroid([m[i] for i in b["boxIds"]]))))

    def overhang_cost(self, tcp, a):
        u, G = self.U(), self.P["gripper"]
        out = 0
        for cx, cy in [[-1, -1], [1, -1], [1, 1], [-1, 1]]:
            v = rot_v(cx * G["L"] / 2, cy * G["W"] / 2, a)
            x, y = tcp["x"] + v["x"], tcp["y"] + v["y"]
            out += max(0, u["x0"] - x) + max(0, x - u["x1"]) + max(0, u["y0"] - y) + max(0, y - u["y1"])
        return out

    def group_plan(self, p, g, m=None):
        m = m or self.box_map(p)
        bs = [m[i] for i in g["boxIds"] if i in m]
        Z = self.zones()
        warn = []
        if not bs:
            return {"drops": [], "zoneOf": {}, "warn": warn, "resid": 0, "cost": 0, "mixed": False}
        key = (g["id"], bool(g.get("flip")), g.get("mode"), tuple((b["x"], b["y"], b["rot"]) for b in bs))
        if key in self.PLAN:
            return self.PLAN[key]
        flip = 180 if g.get("flip") else 0
        N = len(Z)
        n = min(len(bs), N)
        use = bs[:n]
        best = None
        for pm in perms(N, n, 720):
            a0 = use[0]["rot"] - Z[pm[0]]["rot"] + flip
            mixed = any(mod180(b["rot"] - Z[pm[i]]["rot"] + flip - a0) != 0 for i, b in enumerate(use))
            tx = ty = 0
            for i, b in enumerate(use):
                v = rot_v(Z[pm[i]]["x"], Z[pm[i]]["y"], a0)
                tx += b["x"] - v["x"]
                ty += b["y"] - v["y"]
            tx /= n
            ty /= n
            resid = 0
            for i, b in enumerate(use):
                v = rot_v(Z[pm[i]]["x"], Z[pm[i]]["y"], a0)
                resid = max(resid, hypot(tx + v["x"] - b["x"], ty + v["y"] - b["y"]))
            if g.get("mode") == "together":
                cost = (1e7 if mixed else 0) + resid * 1000 + self.overhang_cost({"x": tx, "y": ty}, a0)
            else:
                oh = 0
                for i, b in enumerate(use):
                    z = Z[pm[i]]
                    ad = b["rot"] - z["rot"] + flip
                    v = rot_v(z["x"], z["y"], ad)
                    oh += self.overhang_cost({"x": b["x"] - v["x"], "y": b["y"] - v["y"]}, ad)
                cost = (1000 if mixed else 0) + resid * 10 + oh
            if best is None or cost < best["cost"] - 1e-6:
                best = {"pm": pm, "a0": a0, "tx": tx, "ty": ty, "resid": resid, "mixed": mixed, "cost": cost}
        zone_of = {}
        for i, b in enumerate(use):
            zone_of[b["id"]] = best["pm"][i]
        for b in bs[n:]:
            zone_of[b["id"]] = best["pm"][0]
        if len(bs) > N:
            warn.append(f"{len(bs)} cases but the gripper has {N} zones")
        if g.get("mode") == "together":
            if best["mixed"]:
                warn.append("Case directions do not match the zones, set to multi-drop")
            elif best["resid"] > 2:
                warn.append(f"Spacing differs from the gripper by {fmt(best['resid'])} mm, set to multi-drop")
            drops = [{"tcp": {"x": best["tx"], "y": best["ty"]}, "a": norm_deg(best["a0"]), "zones": [zone_of[b["id"]] for b in use], "boxIds": [b["id"] for b in bs]}]
        else:
            drops = []
            for b in bs:
                z = Z[zone_of[b["id"]]]
                ad = b["rot"] - z["rot"] + flip
                v = rot_v(z["x"], z["y"], ad)
                drops.append({"tcp": {"x": b["x"] - v["x"], "y": b["y"] - v["y"]}, "a": norm_deg(ad), "zones": [zone_of[b["id"]]], "boxIds": [b["id"]]})
        res = {"drops": drops, "zoneOf": zone_of, "warn": warn, "resid": best["resid"], "cost": best["cost"], "mixed": best["mixed"]}
        self.PLAN[key] = res
        return res

    def best_flip(self, p, g, m=None):
        g["flip"] = False
        a = self.group_plan(p, g, m)["cost"]
        g["flip"] = True
        b = self.group_plan(p, g, m)["cost"]
        g["flip"] = b < a - 1e-6

    def effective_groups(self, p):
        used = set()
        for g in p["groups"]:
            used.update(g["boxIds"])
        m = self.box_map(p)
        free = sorted([b for b in p["boxes"] if b["id"] not in used], key=cmp_to_key(self.cmp_pos))
        singles = [{"id": "s_" + b["id"], "boxIds": [b["id"]], "mode": "together", "flip": False, "single": True} for b in free]
        for g in singles:
            self.best_flip(p, g, m)
        return p["groups"] + singles

    def seq_labels(self, p):
        lab, gi = {}, {}
        for i, g in enumerate(self.effective_groups(p)):
            for j, bid in enumerate(g["boxIds"]):
                lab[bid] = {"pick": i + 1, "drop": j + 1, "n": len(g["boxIds"])}
                if not g.get("single"):
                    gi[bid] = i
        return {"lab": lab, "gi": gi}

    def auto_group(self, p):
        p["lockOrder"] = False
        Z = self.zones()
        N = len(Z)
        tol = min(self.P["box"]["L"], self.P["box"]["W"]) * 0.2
        srt = sorted(p["boxes"], key=cmp_to_key(self.cmp_pos))
        taken = set()
        p["groups"] = []
        for b in srt:
            if b["id"] in taken:
                continue
            best, best_exact = [b], True
            for flip in (0, 180):
                for k0 in range(N):
                    a = b["rot"] - Z[k0]["rot"] + flip
                    v0 = rot_v(Z[k0]["x"], Z[k0]["y"], a)
                    tcp = {"x": b["x"] - v0["x"], "y": b["y"] - v0["y"]}
                    mem = [b]
                    mem_ids = {b["id"]}
                    exact = True
                    for k in range(N):
                        if k == k0:
                            continue
                        v = rot_v(Z[k]["x"], Z[k]["y"], a)
                        px, py = tcp["x"] + v["x"], tcp["y"] + v["y"]
                        hit, hd = None, 1e9
                        for o in p["boxes"]:
                            if o["id"] in taken or o["id"] in mem_ids or mod180(o["rot"] - a - Z[k]["rot"]) != 0:
                                continue
                            d = hypot(o["x"] - px, o["y"] - py)
                            if d < tol and d < hd:
                                hd, hit = d, o
                        if hit:
                            mem.append(hit)
                            mem_ids.add(hit["id"])
                            if hd > 2:
                                exact = False
                    if len(mem) > len(best) or (len(mem) == len(best) and exact and not best_exact):
                        best, best_exact = mem, exact
            for o in best:
                taken.add(o["id"])
            ng = {"id": uid(), "boxIds": [o["id"] for o in best], "mode": "seq" if len(best) > 1 and not best_exact else "together", "flip": False}
            self.best_flip(p, ng)
            p["groups"].append(ng)
        self.sort_groups(p)

    # ------------------------------------------------------------------ stack
    def apply_pad_rule(self):
        r = self.P["pad"].get("rule")
        n = max(1, to_int32(self.P["pad"].get("n")))
        for i, l in enumerate(self.P["layers"]):
            if r == "all":
                l["pad"] = True
            elif r == "first":
                l["pad"] = i == 0
            elif r == "everyN":
                l["pad"] = i % n == 0
            elif r == "custom":
                l["pad"] = l.get("pad")
            else:
                l["pad"] = False

    def stack_plan(self):
        P = self.P
        z = kg = 0
        pads = 0
        rows = []
        for i, l in enumerate(P["layers"]):
            p = self.pat(l["pat"])
            pt = P["pad"]["t"] if l.get("pad") else 0
            if l.get("pad"):
                pads += 1
            zb = z + pt
            z = zb + P["box"]["H"]
            n = len(p["boxes"]) if p else 0
            kg += n * P["box"]["kg"]
            rows.append({"i": i, "l": l, "p": p, "zb": zb, "zt": z, "n": n})
        if P["pad"].get("top") and rows:
            z += P["pad"]["t"]
            pads += 1
        kg += pads * P["pad"]["kg"] + or_num(P["pallet"].get("kg"), 0)
        return {"rows": rows, "stackH": z, "totalH": z + P["pallet"]["H"], "kg": kg, "boxes": sum(r["n"] for r in rows), "pads": pads}

    def fill_layers(self, seq):
        P = self.P
        out = []
        z = P["pallet"]["H"] + (P["pad"]["t"] if P["pad"].get("top") else 0)
        kg = or_num(P["pallet"].get("kg"), 0)
        i = 0
        r = P["pad"].get("rule")
        n = max(1, to_int32(P["pad"].get("n")))
        while i < 200:
            pid = seq[i % len(seq)]
            p = self.pat(pid)
            pad = r == "all" or (r == "first" and i == 0) or (r == "everyN" and i % n == 0)
            add = (P["pad"]["t"] if pad else 0) + P["box"]["H"]
            k = (len(p["boxes"]) if p else 0) * P["box"]["kg"] + (P["pad"]["kg"] if pad else 0)
            if z + add > P["pallet"]["maxH"] + 0.01 or kg + k > P["pallet"]["maxKg"] + 0.01:
                break
            out.append({"pat": pid, "pad": pad})
            z += add
            kg += k
            i += 1
        if not out:
            out.append({"pat": seq[0], "pad": r != "none"})
        P["layers"] = out
        self.ui["layer"] = min(self.ui["layer"], len(out) - 1)

    def min_support(self, upper, lower):
        lr = [self.rect_of(b) for b in lower]
        mn = 1
        for b in upper:
            r = self.rect_of(b)
            a = (r["x1"] - r["x0"]) * (r["y1"] - r["y0"])
            s = sum(inter(r, q) for q in lr)
            mn = min(mn, s / a)
        return mn

    def build_stack_from(self, items):
        L, W = self.P["pallet"]["L"], self.P["pallet"]["W"]

        def mk(fn):
            return [{"id": uid(), **fn(i), "rot": i["rot"]} for i in items]

        A = {"id": uid(), "name": "A", "boxes": mk(lambda i: {"x": i["x"], "y": i["y"]}), "groups": []}

        def same(bs):
            return all(any(abs(b["x"] - a["x"]) < 1 and abs(b["y"] - a["y"]) < 1 and b["rot"] == a["rot"] for b in bs) for a in A["boxes"])

        cand = [mk(lambda i: {"x": r1(L - i["x"]), "y": r1(W - i["y"])}), mk(lambda i: {"x": r1(L - i["x"]), "y": i["y"]}), mk(lambda i: {"x": i["x"], "y": r1(W - i["y"])})]
        opts = [{"bs": bs, "s": min(self.min_support(bs, A["boxes"]), self.min_support(A["boxes"], bs))} for bs in cand if not same(bs)]
        opts.sort(key=lambda o: -o["s"])
        pats = [A]
        if opts and opts[0]["s"] >= 0.7:
            pats.append({"id": uid(), "name": "B", "boxes": opts[0]["bs"], "groups": []})
        self.P["patterns"] = pats
        self.dirty()
        for p in pats:
            self.auto_group(p)
        self.fill_layers([p["id"] for p in pats])
        self.ui["layer"] = 0
        self.ui["sel"] = []
        self.ui["focusGroup"] = None
        return len(pats)

    # ------------------------------------------------------------------ gravity check
    def physics(self):
        """A case is stable when its centre of gravity sits over the area it rests on (the pallet
        deck for layer 1, otherwise the stable cases of the layer below). Unstable cases tip over
        the supporting edge, cases with nothing under them drop, and anything resting on a fallen
        case is re-checked without it."""
        if self._phys is not None:
            return self._phys
        sp = self.stack_plan()
        PL = self.P["pallet"]
        deck = {"x0": 0, "y0": 0, "x1": PL["L"], "y1": PL["W"]}
        falls, stable = {}, []
        prev = []
        H = self.P["box"]["H"]
        for r in sp["rows"]:
            cur = []
            if not r["p"]:
                prev = cur
                continue
            for b in r["p"]["boxes"]:
                R = self.rect_of(b)
                sup = [deck] if r["i"] == 0 else [q["R"] for q in prev]
                bx0 = by0 = 1e9
                bx1 = by1 = -1e9
                area = 0
                for q in sup:
                    x0, x1 = max(R["x0"], q["x0"]), min(R["x1"], q["x1"])
                    y0, y1 = max(R["y0"], q["y0"]), min(R["y1"], q["y1"])
                    if x1 - x0 > 1 and y1 - y0 > 1:
                        area += (x1 - x0) * (y1 - y0)
                        bx0, bx1, by0, by1 = min(bx0, x0), max(bx1, x1), min(by0, y0), max(by1, y1)
                key = f"{r['i']}:{b['id']}"
                base = {"layer": r["i"], "b": b, "R": R, "zb": r["zb"], "H": H}
                if not area:
                    falls[key] = {**base, "kind": "drop"}
                    continue
                ex = -1 if b["x"] < bx0 - 0.5 else (1 if b["x"] > bx1 + 0.5 else 0)
                ey = -1 if b["y"] < by0 - 0.5 else (1 if b["y"] > by1 + 0.5 else 0)
                if not ex and not ey:
                    q = {"R": R, "top": r["zt"]}
                    cur.append(q)
                    stable.append(q)
                    continue
                dX = abs(b["x"] - (bx1 if ex > 0 else bx0)) if ex else 0
                dY = abs(b["y"] - (by1 if ey > 0 else by0)) if ey else 0
                ax = "x" if dX >= dY else "y"
                falls[key] = {**base, "kind": "tip", "axis": ax, "dir": ex if ax == "x" else ey,
                              "pivot": (bx1 if ex > 0 else bx0) if ax == "x" else (by1 if ey > 0 else by0)}
            prev = cur
        fz = -PL["H"]

        def ground(R, below):
            g = fz
            if R["x0"] < PL["L"] and R["x1"] > 0 and R["y0"] < PL["W"] and R["y1"] > 0:
                g = max(g, 0)
            for q in stable:
                if q["top"] <= below + 0.5 and R["x0"] < q["R"]["x1"] - 1 and q["R"]["x0"] < R["x1"] - 1 and R["y0"] < q["R"]["y1"] - 1 and q["R"]["y0"] < R["y1"] - 1:
                    g = max(g, q["top"])
            return g

        landed = []
        for f in falls.values():
            Lr = f["R"]
            if f["kind"] == "tip":
                Hh = f["H"]
                R = f["R"]
                if f["axis"] == "x":
                    Lr = {"x0": f["pivot"], "x1": f["pivot"] + Hh, "y0": R["y0"], "y1": R["y1"]} if f["dir"] > 0 else {"x0": f["pivot"] - Hh, "x1": f["pivot"], "y0": R["y0"], "y1": R["y1"]}
                else:
                    Lr = {"x0": R["x0"], "x1": R["x1"], "y0": f["pivot"], "y1": f["pivot"] + Hh} if f["dir"] > 0 else {"x0": R["x0"], "x1": R["x1"], "y0": f["pivot"] - Hh, "y1": f["pivot"]}
            g = min(f["zb"], ground(Lr, f["zb"]))
            for q in landed:
                if q["top"] <= f["zb"] + 0.5 and Lr["x0"] < q["R"]["x1"] - 1 and q["R"]["x0"] < Lr["x1"] - 1 and Lr["y0"] < q["R"]["y1"] - 1 and q["R"]["y0"] < Lr["y1"] - 1:
                    g = max(g, q["top"])
            g = min(f["zb"], g)
            f["land"] = Lr
            f["ground"] = g
            f["delay"] = f["layer"] * 0.12
            if f["kind"] == "tip":
                tall = (f["R"]["x1"] - f["R"]["x0"]) if f["axis"] == "x" else (f["R"]["y1"] - f["R"]["y0"])
            else:
                tall = f["H"]
            landed.append({"R": Lr, "top": g + tall})
        self._phys = {"falls": falls, "count": len(falls)}
        return self._phys

    # ------------------------------------------------------------------ robot cell
    def approach_vec(self):
        s = self.P["cell"].get("side")
        v = {"S": [0.6, -0.8], "N": [0.6, 0.8], "W": [-0.8, 0.6], "E": [0.8, 0.6]}.get(s, [0, -1])
        a = self.P["cell"]["appXY"]
        return {"x": v[0] * a, "y": v[1] * a}

    def pad_pos(self):
        c, L, W = self.P["cell"], self.P["pallet"]["L"], self.P["pallet"]["W"]
        if not c.get("padAuto"):
            return {"x": plus(c["padX"]), "y": plus(c["padY"])}
        if c.get("side") in ("S", "N"):
            right = c["inX"] < L / 2
            return {"x": L + 350 + L / 2 if right else -350 - L / 2, "y": W / 2}
        up = c["inY"] < W / 2
        return {"x": L / 2, "y": W + 350 + W / 2 if up else -350 - W / 2}

    def uses_pads(self):
        return any(l.get("pad") for l in self.P["layers"]) or bool(self.P["pad"].get("top"))

    def base_pos(self):
        c, L, W = self.P["cell"], self.P["pallet"]["L"], self.P["pallet"]["W"]
        oh = max(0, self.P["pallet"]["oh"])
        if not c.get("baseAuto"):
            return {"x": plus(c["bx"]), "y": plus(c["by"])}
        pd = self.pad_pos()
        gap = 900 + oh
        up = self.uses_pads()
        xs = [plus(c["inX"]), L / 2] + ([pd["x"]] if up else [])
        ys = [plus(c["inY"]), W / 2] + ([pd["y"]] if up else [])
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        s = c.get("side")
        if s == "N":
            return {"x": r1(mx), "y": r1(W + gap)}
        if s == "W":
            return {"x": -gap, "y": r1(my)}
        if s == "E":
            return {"x": L + gap, "y": r1(my)}
        return {"x": r1(mx), "y": -gap}

    def robot_geom(self):
        R = max(1400, or_num(self.P["cell"].get("reach"), 3150))
        a1, a4 = 0.08 * R, 0.07 * R
        b = self.base_pos()
        return {"R": R, "a1": a1, "a4": a4, "L2": (R - a1 - a4) / 2, "L3": (R - a1 - a4) / 2, "h1": 0.36 * R, "dW": 0.085 * R,
                "toolH": max(120, or_num(self.P["gripper"].get("hgt"), 300)), "bx": b["x"], "by": b["y"]}

    def ik_ok(self, T, G):
        """Reach check from the planning kinematics (the browser does the full pose for drawing)."""
        PH = self.P["pallet"]["H"]
        dx, dy = T["x"] - G["bx"], T["y"] - G["by"]
        rh = hypot(dx, dy)
        S = {"r": G["a1"], "z": G["h1"]}
        Wt = {"r": rh - G["a4"], "z": T["z"] + PH + G["toolH"] + G["dW"]}
        vx, vz = Wt["r"] - S["r"], Wt["z"] - S["z"]
        d = hypot(vx, vz)
        mx = G["L2"] + G["L3"] - 0.5
        mn = abs(G["L2"] - G["L3"]) + 200
        return d <= mx and d >= mn and Wt["r"] > G["a1"]

    def get_sim(self):
        if self._sim is None:
            self._sim = self.build_sim()
        return self._sim

    def build_sim(self):
        P = self.P
        c, PL, B = P["cell"], P["pallet"], P["box"]
        G, sp, Z = self.robot_geom(), self.stack_plan(), self.zones()
        a_pick = 90 if c.get("inDir") == "y" else 0
        segs, cases, pads, unreach = [], [], [], []
        st = {"t": 0.0, "picks": 0, "top": 0, "carry": 0, "pk": 0, "lastAt": 0}
        home = {"x": plus(c["inX"]), "y": plus(c["inY"]), "z": plus(c["inZ"]) + B["H"] + c["appZ"] + 350, "a": a_pick}
        pos = dict(home)
        st["pos"] = pos
        vT = max(200, or_num(c.get("vMax"), 2000))
        vS = max(30, or_num(c.get("vPlace"), 300))

        def chk(p, label):
            if not self.ik_ok(p, G):
                unreach.append(label)

        def seg(to, v, text):
            pos = st["pos"]
            d = hypot(to["x"] - pos["x"], to["y"] - pos["y"], to["z"] - pos["z"])
            da = abs(norm_deg(to["a"] - pos["a"]))
            dt = max(d / v * 1.2 + (0.08 if d > 5 else 0), da / 220, 0.04)
            segs.append({"t0": st["t"], "t1": st["t"] + dt, "from": dict(pos), "to": dict(to), "text": text})
            st["t"] += dt
            st["pos"] = dict(to)

        def wait(dt, text):
            if not (dt > 0):
                return
            segs.append({"t0": st["t"], "t1": st["t"] + dt, "from": dict(st["pos"]), "to": dict(st["pos"]), "text": text})
            st["t"] += dt

        def travel(to, text):
            pos = st["pos"]
            zs = max(st["top"] + st["carry"] + c["appZ"] + 120, plus(c["inZ"]) + B["H"] + c["appZ"], pos["z"], to["z"])
            if pos["z"] < zs - 1:
                seg({**pos, "z": zs}, vT, text)
            seg({"x": to["x"], "y": to["y"], "z": zs, "a": to["a"]}, vT, text)
            if to["z"] < zs - 1:
                seg(to, vT, text)

        np_ = sp["pads"]
        pd = self.pad_pos()
        mag_base = -PL["H"] + 420

        def pad_cycle(z_place, label):
            k = st["pk"]
            st["pk"] += 1
            top_z = mag_base + (np_ - k) * P["pad"]["t"]
            pp = {"x": pd["x"], "y": pd["y"], "z": top_z, "a": 0}
            chk(pp, "the pad magazine")
            st["carry"] = 0
            travel({**pp, "z": top_z + c["appZ"]}, "To pad magazine")
            seg(pp, vS, "Picking " + label)
            wait(0.5, "Picking " + label)
            pt = st["t"]
            st["carry"] = P["pad"]["t"] + 30
            tg = {"x": PL["L"] / 2, "y": PL["W"] / 2, "z": z_place, "a": 0}
            travel({**tg, "z": z_place + c["appZ"]}, "Carrying " + label)
            seg(tg, vS, "Placing " + label)
            wait(0.35, "Placing " + label)
            pads.append({"k": k, "z": z_place, "pick": pt, "rel": st["t"], "magTop": top_z})
            st["top"] = max(st["top"], z_place)
            st["carry"] = 0
            seg({**tg, "z": z_place + c["appZ"]}, vS, "Lifting off")

        av = self.approach_vec()
        for r in sp["rows"]:
            if not r["p"]:
                continue
            if r["l"].get("pad"):
                pad_cycle(r["zb"], "layer pad")
            m = self.box_map(r["p"])
            for gi, g in enumerate(self.effective_groups(r["p"])):
                pl = self.group_plan(r["p"], g, m)
                if not pl["drops"]:
                    continue
                st["picks"] += 1
                n = len(g["boxIds"])
                pick = {"x": plus(c["inX"]), "y": plus(c["inY"]), "z": plus(c["inZ"]) + B["H"], "a": a_pick}
                pl2 = "s" if n > 1 else ""
                chk({**pick, "z": pick["z"] + c["appZ"]}, "the infeed")
                st["carry"] = 0
                travel({**pick, "z": pick["z"] + c["appZ"]}, f"Layer {r['i'] + 1} · to infeed")
                arr = st["t"]
                seg(pick, vS, f"Picking {n} case{pl2}")
                wait(or_num(c.get("tPick"), 0), f"Picking {n} case{pl2}")
                at = st["t"]
                st["carry"] = B["H"]
                mine = []
                for bid in g["boxIds"]:
                    cs = {"layer": r["i"], "b": m.get(bid), "zi": pl["zoneOf"].get(bid), "zb": r["zb"], "appear": st["lastAt"],
                          "arrive": max(st["lastAt"] + 0.6, arr - 0.15), "attach": at, "release": INF}
                    cases.append(cs)
                    mine.append(cs)
                st["lastAt"] = at
                seg({**pick, "z": pick["z"] + c["appZ"]}, vS, "Lifting")
                nd = len(pl["drops"])
                for di, d in enumerate(pl["drops"]):
                    tg = {"x": d["tcp"]["x"], "y": d["tcp"]["y"], "z": r["zt"], "a": d["a"]}
                    lbl = f"Multi-drop {di + 1} of {nd}" if nd > 1 else (f"Placing {n} cases together" if n > 1 else "Placing case")
                    chk({**tg, "z": tg["z"] + c["appZ"]}, f"layer {r['i'] + 1}")
                    chk(tg, f"layer {r['i'] + 1}")
                    travel({"x": tg["x"] + av["x"], "y": tg["y"] + av["y"], "z": tg["z"] + c["appZ"], "a": tg["a"]}, f"Layer {r['i'] + 1} · pick {gi + 1} · {lbl}")
                    seg(tg, vS, lbl)
                    wait(or_num(c.get("tRel"), 0), lbl)
                    for bid in d["boxIds"]:
                        for cs in mine:
                            if cs["b"] and cs["b"]["id"] == bid:
                                cs["release"] = st["t"]
                                break
                    st["top"] = max(st["top"], r["zt"])
                    if di == nd - 1:
                        st["carry"] = 0
                    seg({**tg, "z": tg["z"] + c["appZ"]}, vS, "Retracting")
        if P["pad"].get("top") and sp["rows"]:
            pad_cycle(sp["stackH"], "top sheet")
        travel(home, "Pallet complete")
        if c.get("inDir") == "y":
            u = {"x": 0, "y": 1 if plus(c["inY"]) < PL["W"] / 2 else -1}
        else:
            u = {"x": 1 if plus(c["inX"]) < PL["L"] / 2 else -1, "y": 0}
        perp = along = 0
        for z in Z:
            v = rot_v(z["x"], z["y"], a_pick)
            fw = [z["h"], z["w"]] if jsmod(z["rot"] + a_pick, 180) else [z["w"], z["h"]]
            ax = fw[0] if u["x"] else fw[1]
            px = fw[1] if u["x"] else fw[0]
            along = max(along, (v["x"] * u["x"] if u["x"] else v["y"] * u["y"]) + ax / 2)
            perp = max(perp, abs(v["y"] if u["x"] else v["x"]) + px / 2)
        end_x = plus(c["inX"]) + u["x"] * (along + 40)
        end_y = plus(c["inY"]) + u["y"] * (along + 40)
        ln = 3400
        return {"segs": segs, "cases": cases, "pads": pads, "unreach": unreach, "T": st["t"], "G": G, "home": home, "pd": pd, "magBase": mag_base,
                "np": np_, "picks": st["picks"], "aPick": a_pick,
                "conv": {"u": u, "len": ln, "width": 2 * perp + 140, "x1": end_x, "y1": end_y, "x0": end_x - u["x"] * ln, "y0": end_y - u["y"] * ln, "z": plus(c["inZ"])}}

    def cycle_est(self):
        if self.is_mech():
            return self.mech_est()
        S, sp = self.get_sim(), self.stack_plan()
        t = S["T"]
        return {"t": t, "picks": S["picks"], "cpm": sp["boxes"] / (t / 60) if t > 0 else 0, "ppm": S["picks"] / (t / 60) if t > 0 else 0}

    # ------------------------------------------------------------------ analysis
    def analyse(self):
        self.PLAN.clear()
        P = self.P
        L = []
        box_iss: dict[int, dict] = {}

        def add(sev, step, msg, **x):
            si = self.SI(OLDK[step])
            if si >= 0:
                L.append({"sev": sev, "step": si, "msg": msg, **x})

        def add_k(sev, k, msg, **x):
            si = self.SI(k)
            if si >= 0:
                L.append({"sev": sev, "step": si, "msg": msg, **x})

        def mark(li, bid, sev):
            m = box_iss.setdefault(li, {})
            o = m.get(bid)
            if not o or sev == "bad":
                m[bid] = sev

        B, PL = P["box"], P["pallet"]
        X, Y = self.usable_wh()
        if not (B["L"] <= X and B["W"] <= Y) and not (B["W"] <= X and B["L"] <= Y):
            add("bad", 0, "Case is larger than the pallet in both directions")
        if B["H"] > PL["maxH"] - PL["H"]:
            add("bad", 0, "One case is taller than the allowed load height")
        best_n = max([0] + [len(c["items"]) for c in self.cands])
        util = best_n * B["L"] * B["W"] / (PL["L"] * PL["W"])
        if best_n and util < 0.8:
            add("warn", 1, f"Pallet and case are a poor match: the best layout covers {fmt(util * 100)}% of the pallet")
        if PL["oh"] > 0:
            add("info", 1, f"Cases may overhang by {fmt(PL['oh'])} mm. Check your customer's overhang rule.")
        Z, gis = self.zones(), self.grip_issues()
        if gis["bad"]:
            add("bad", 3, f"Zones {', '.join(str(i + 1) for i in gis['bad'])} overlap, so two cases would need the same space")
        if gis["out"]:
            add("warn", 3, f"Zone {', '.join(str(i + 1) for i in gis['out'])} sticks out past the gripper frame")
        if P["gripper"].get("type") == "vacuum":
            ci = self.cup_issues()
            ck = or_num(P["gripper"].get("cupKg"), 0)
            cm = self.cup_geom()["m"]
            for z in ci["zones"]:
                n = z["k"] + 1
                if not z["n"]:
                    add("bad", 3, f"Zone {n} has no vacuum cups")
                if z["over"]:
                    add("bad", 3, f"Zone {n}: {z['over']} pair{'s' if z['over'] > 1 else ''} of cups overlap")
                if z["off"]:
                    add("bad", 3, f"Zone {n}: {z['off']} cup{'s hang' if z['off'] > 1 else ' hangs'} over the case edge and will lose vacuum")
                if z["edge"]:
                    add("warn", 3, f"Zone {n}: {z['edge']} cup{'s are' if z['edge'] > 1 else ' is'} closer to the case edge than the {fmt(cm)} mm edge margin")
                if z["n"] and ck > 0:
                    hold = z["n"] * ck
                    if hold < B["kg"]:
                        add("bad", 3, f"Zone {n}: {z['n']} cups hold {fmt(hold, 1)} kg, less than the {fmt(B['kg'], 1)} kg case")
                    elif hold < B["kg"] * 1.25:
                        add("warn", 3, f"Zone {n}: {z['n']} cups hold {fmt(hold, 1)} kg, only just above the {fmt(B['kg'], 1)} kg case")
        payload = (or_num(P["gripper"].get("kg"), 0) + len(Z) * B["kg"]) if self.is_robot() else 0
        if payload > P["cell"]["payload"]:
            add("bad", 6, f"Full gripper weighs {fmt(payload, 1)} kg, over the robot payload of {fmt(P['cell']['payload'])} kg")
        elif payload > P["cell"]["payload"] * 0.85:
            add("warn", 6, f"Full gripper uses {fmt(100 * payload / P['cell']['payload'])}% of the robot payload")
        if self.is_robot():
            S = self.get_sim()
            if S["unreach"]:
                u = list(dict.fromkeys(S["unreach"]))
                add("bad", 6, f"Robot can't reach {', '.join(u[:3])}{' and more' if len(u) > 3 else ''}. Move the robot base or use a longer reach.")
        used = {l["pat"] for l in P["layers"]}
        for p in P["patterns"]:
            pi = self.pat_issues(p)
            over, out = pi["over"], pi["out"]
            lis = [i for i, l in enumerate(P["layers"]) if l["pat"] == p["id"]]
            for li in lis:
                for bid in over:
                    mark(li, bid, "bad")
                for bid in out:
                    mark(li, bid, "bad")
            if p["id"] not in used:
                continue
            if not p["boxes"]:
                add("bad", 4, f"Pattern {p['name']} has no cases", pat=p["id"])
            if over:
                add("bad", 4, f"Pattern {p['name']}: {len(over)} cases overlap", pat=p["id"], ids=list(over))
            if out:
                mx = js_max(*[pi["outMM"].get(b["id"]) or 0 for b in p["boxes"] if b["id"] in out])
                add("bad", 4, f"Pattern {p['name']}: {len(out)} case{'s stick' if len(out) > 1 else ' sticks'} out past the pallet edge by up to {fmt(mx)} mm. The allowed overhang is {fmt(PL['oh'])} mm.", pat=p["id"], ids=list(out))
            pu = len(p["boxes"]) * B["L"] * B["W"] / (PL["L"] * PL["W"])
            if p["boxes"] and pu < 0.75:
                add("warn", 4, f"Pattern {p['name']} covers only {fmt(pu * 100)}% of the pallet", pat=p["id"])
            if p["boxes"] and len(p["boxes"]) < best_n:
                add("info", 4, f"Pattern {p['name']} has {len(p['boxes'])} cases. {best_n} fit with the best layout.", pat=p["id"])
            gw = [g for g in p["groups"] if self.group_plan(p, g)["warn"]]
            if gw:
                add("warn", 6, f"Pattern {p['name']}: {len(gw)} pick {'groups need' if len(gw) > 1 else 'group needs'} attention", pat=p["id"], ids=[i for g in gw for i in g["boxIds"]])
            if B.get("label") and B["label"] != "none" and p["boxes"]:
                x0 = y0 = 1e9
                x1 = y1 = -1e9
                rs = [self.rect_of(b) for b in p["boxes"]]
                for r in rs:
                    x0, y0, x1, y1 = min(x0, r["x0"]), min(y0, r["y0"]), max(x1, r["x1"]), max(y1, r["y1"])
                peri = 0
                hid = []
                for i, b in enumerate(p["boxes"]):
                    r = rs[i]
                    fx = [r["x0"] <= x0 + 2, r["x1"] >= x1 - 2]
                    fy = [r["y0"] <= y0 + 2, r["y1"] >= y1 - 2]
                    if not (fx[0] or fx[1] or fy[0] or fy[1]):
                        continue
                    peri += 1
                    long_faces_y = self.dims_rot(b["rot"])[0] == B["L"] and B["L"] != B["W"]
                    if B["label"] == "L":
                        lab = (fy[0] or fy[1]) if long_faces_y else (fx[0] or fx[1])
                    else:
                        lab = (fx[0] or fx[1]) if long_faces_y else (fy[0] or fy[1])
                    if not lab:
                        hid.append(b["id"])
                if hid:
                    add("info", 4, f"Pattern {p['name']}: {len(hid)} of {peri} outside cases hide their {'long' if B['label'] == 'L' else 'short'}-side label", pat=p["id"], ids=hid)
        sp = self.stack_plan()
        if not sp["rows"]:
            add("bad", 5, "The stack has no layers")
        if sp["totalH"] > PL["maxH"] + 0.01:
            add("bad", 5, f"Load is {fmt(sp['totalH'])} mm high, over the {fmt(PL['maxH'])} mm limit")
        if sp["kg"] > PL["maxKg"] + 0.01:
            add("bad", 5, f"Gross weight {fmt(sp['kg'])} kg is over the {fmt(PL['maxKg'])} kg limit")
        room = PL["maxH"] - sp["totalH"]
        if sp["rows"] and room >= B["H"] + (P["pad"]["t"] if P["pad"].get("rule") == "all" else 0) and sp["kg"] + best_n * B["kg"] <= PL["maxKg"]:
            add("info", 5, f"Room for another layer: {fmt(room)} mm left under the height limit")
        ph = self.physics()
        by = {}
        for f in ph["falls"].values():
            mark(f["layer"], f["b"]["id"], "bad")
            by.setdefault(f["layer"], []).append(f["b"]["id"])
        for li, ids in by.items():
            add("bad", 5, f"Layer {li + 1}: {len(ids)} case{'s' if len(ids) > 1 else ''} will fall off. {'Their' if len(ids) > 1 else 'Its'} centre of gravity is past the support below.", layer=li, ids=ids)
        col_run = 0
        for i, r in enumerate(sp["rows"]):
            if not r["p"] or i == 0:
                continue
            below = sp["rows"][i - 1]
            if not below["p"]:
                continue
            lower = [self.rect_of(b) for b in below["p"]["boxes"]]
            weak, min_s = [], 1
            for b in r["p"]["boxes"]:
                rr = self.rect_of(b)
                a = (rr["x1"] - rr["x0"]) * (rr["y1"] - rr["y0"])
                s = sum(inter(rr, q) for q in lower)
                s = min(1, s / a)
                thr = 0.5 if r["l"].get("pad") else 0.7
                if s < thr:
                    mark(i, b["id"], "warn")
                    weak.append(b["id"])
                    min_s = min(min_s, s)
            if weak:
                add("warn", 5, f"Layer {i + 1}: {len(weak)} case{'s are' if len(weak) > 1 else ' is'} poorly supported (lowest {fmt(min_s * 100)}%)", layer=i, ids=weak)
            if r["l"]["pat"] == below["l"]["pat"] and not r["l"].get("pad"):
                col_run += 1
        if col_run and len(sp["rows"]) > 2:
            add("warn", 5, f"{col_run} layer{'s repeat' if col_run > 1 else ' repeats'} the pattern below with no pad, so those layers are column stacked and less stable")
        cx = cy = 0
        n = 0
        for r in sp["rows"]:
            if r["p"]:
                for b in r["p"]["boxes"]:
                    cx += b["x"]
                    cy += b["y"]
                    n += 1
        off = hypot(cx / n - PL["L"] / 2, cy / n - PL["W"] / 2) if n else 0
        if off > 0.05 * min(PL["L"], PL["W"]):
            add("warn", 5, f"Load centre is {fmt(off)} mm off the pallet centre")
        if len(sp["rows"]) > 1 and sp["rows"][0]["n"]:
            above = sum(r["n"] for r in sp["rows"][1:]) * B["kg"] / sp["rows"][0]["n"]
            if above > B["maxLoad"]:
                add("warn", 0, f"Bottom cases carry about {fmt(above)} kg each, over the case limit of {fmt(B['maxLoad'])} kg")
        est = self.cycle_est()
        if est["cpm"] and est["cpm"] < P["cell"]["target"]:
            add("warn", 6, f"Estimated {fmt(est['cpm'], 1)} cases/min, under the {fmt(P['cell']['target'])} cases/min target")
        if self.is_mech():
            M = P["mech"][P["equip"]]
            if PL["L"] > M["maxL"] or PL["W"] > M["maxW"]:
                add_k("bad", "equip", f"Pallet {fmt(PL['L'])} × {fmt(PL['W'])} mm is bigger than this machine takes ({fmt(M['maxL'])} × {fmt(M['maxW'])} mm)")
            if sp["totalH"] > M["maxH"]:
                add_k("bad", "stack", f"Load is {fmt(sp['totalH'])} mm high, over the machine's {fmt(M['maxH'])} mm stacking height")
            if self.is_conv():
                for p in P["patterns"]:
                    if p["id"] in used and p["boxes"] and not self.rows_of(p):
                        add_k("bad", "pattern", f"Pattern {p['name']} can't be formed in rows. A conventional palletiser needs straight rows with no gaps.", pat=p["id"])
                if est["cpm"] and est["cpm"] < P["cell"]["target"]:
                    add_k("warn", "rows", f"About {fmt(est['cpm'], 1)} cases/min, under the {fmt(P['cell']['target'])} cases/min target")
        bad = sum(1 for i in L if i["sev"] == "bad")
        if bad:
            add("bad", 8, f"{bad} blocking issue{'s' if bad > 1 else ''} to fix before running the {'robot' if self.is_robot() else 'machine'}")
        rank = {"bad": 0, "warn": 1, "info": 2}
        L.sort(key=lambda i: (rank[i["sev"]], i["step"]))
        return {"list": L, "boxIss": box_iss, "sp": sp, "est": est, "off": off, "bestN": best_n, "util": util}

    # rows_of, mech_est and the other mechanical-palletiser parts live in mech.py
