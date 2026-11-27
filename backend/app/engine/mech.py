"""Mechanical palletisers: conventional row-forming machine and compact gantry (CMP)."""
from __future__ import annotations

import math

from .core import RTOL
from .jsnum import hypot, jsmod, r1
from .model import uid

CONV_TURN_X, CONV_IN_X = -700, -1500


def _turned(b):
    return bool(jsmod(b["rot"], 180))


class MechMixin:
    def rows_of(self, p):
        if not p:
            return None
        if not p["boxes"]:
            return []
        its = sorted(({"b": b, "r": self.rect_of(b)} for b in p["boxes"]), key=lambda it: (it["r"]["y0"], it["r"]["x0"]))
        bands = []
        for it in its:
            cur = bands[-1] if bands else None
            if cur and it["r"]["y0"] < cur["y1"] - RTOL:
                cur["items"].append(it)
                cur["y1"] = max(cur["y1"], it["r"]["y1"])
            else:
                bands.append({"y0": it["r"]["y0"], "y1": it["r"]["y1"], "items": [it]})
        u, L = self.U(), self.P["pallet"]["L"]
        prev = None
        for bd in bands:
            if prev and bd["y0"] - prev["y1"] > RTOL:
                return None
            if any(abs(it["r"]["y0"] - bd["y0"]) > RTOL for it in bd["items"]):
                return None
            bd["items"].sort(key=lambda it: it["r"]["x0"])
            for i in range(1, len(bd["items"])):
                if abs(bd["items"][i]["r"]["x0"] - bd["items"][i - 1]["r"]["x1"]) > RTOL:
                    return None
            x0, x1 = bd["items"][0]["r"]["x0"], bd["items"][-1]["r"]["x1"]
            bd["x0"], bd["x1"], bd["depth"] = x0, x1, bd["y1"] - bd["y0"]
            if abs(x0 - u["x0"]) < 1:
                bd["al"] = "l"
            elif abs(x1 - u["x1"]) < 1:
                bd["al"] = "r"
            elif abs((x0 + x1) / 2 - L / 2) < 1:
                bd["al"] = "c"
            else:
                bd["al"] = "x"
            bd["c"] = [90 if _turned(it["b"]) else 0 for it in bd["items"]]
            prev = bd
        return bands

    def layout_rows(self, spec):
        u = self.U()
        L, W = self.P["pallet"]["L"], self.P["pallet"]["W"]
        Bx = self.P["box"]

        def dep(r):
            return max(Bx["L"] if a else Bx["W"] for a in r["c"]) if r["c"] else 0

        D = sum(dep(r) for r in spec)
        y = (W - D) / 2
        out = []
        for r in spec:
            ws = [Bx["W"] if a else Bx["L"] for a in r["c"]]
            S = sum(ws)
            al = r.get("al")
            if al == "l":
                x = u["x0"]
            elif al == "r":
                x = u["x1"] - S
            elif al == "x" and r.get("x0") is not None:
                x = r["x0"]
            else:
                x = (L - S) / 2
            for i, a in enumerate(r["c"]):
                dd = Bx["L"] if a else Bx["W"]
                out.append({"id": uid(), "x": r1(x + ws[i] / 2), "y": r1(y + dd / 2), "rot": a})
                x += ws[i]
            y += dep(r)
        return out

    @staticmethod
    def spec_of(rows):
        return [{"c": list(r["c"]), "al": r["al"], "x0": r["x0"]} for r in rows]

    def row_cands(self):
        X, Y = self.usable_wh()
        L, W = self.P["box"]["L"], self.P["box"]["W"]
        rot = self.P["box"].get("rot") is not False
        nA = math.floor(X / L + 1e-6)
        nB = math.floor(X / W + 1e-6) if rot else 0
        mix = None
        if rot and L != W:
            a = 1
            while a * L < X:
                b = math.floor((X - a * L) / W + 1e-6)
                if b > 0 and (not mix or a + b > mix["a"] + mix["b"]):
                    mix = {"a": a, "b": b}
                a += 1
        A = {"c": [0] * nA, "d": W} if nA else None
        B = {"c": [90] * nB, "d": L} if nB else None
        M = {"c": [0] * mix["a"] + [90] * mix["b"], "d": max(L, W)} if mix else None

        def mk(name, desc, rows):
            items = [{"x": b["x"], "y": b["y"], "rot": b["rot"]} for b in self.layout_rows([{"c": t["c"], "al": "c"} for t in rows])] if rows else []
            return {"name": name, "desc": desc, "items": items}

        def mx(t):
            return math.floor(Y / t["d"] + 1e-6) if t else 0

        def fill(t):
            return [t] * mx(t) if t else []

        best = None
        for a in range(mx(A) + 1):
            for b in range(mx(B) + 1):
                for m in range(mx(M) + 1):
                    d = (a * A["d"] if A else 0) + (b * B["d"] if B else 0) + (m * M["d"] if M else 0)
                    if d > Y + 1e-6:
                        continue
                    n = (a * len(A["c"]) if A else 0) + (b * len(B["c"]) if B else 0) + (m * len(M["c"]) if M else 0)
                    if not best or n > best["n"]:
                        best = {"n": n, "rows": [B] * b + [M] * m + [A] * a}
        lst = [mk("Most cases", "Best mix of straight and turned rows", best["rows"] if best else []), mk("Straight rows", "Every case lengthwise along X", fill(A))]
        if B:
            lst.append(mk("Turned rows", "Every case turned 90°", fill(B)))
        if M:
            rest = Y - mx(M) * M["d"]
            lst.append(mk("Mixed rows", "Straight and turned cases in each row", fill(M) + ([A] * math.floor(rest / A["d"] + 1e-6) if A else [])))
        out = []
        for i, c in enumerate(lst):
            first = next(j for j, o in enumerate(lst) if o["items"] == c["items"])
            if c["items"] and first == i:
                out.append(c)
        return out

    def conv_labels(self, p):
        lab = {}
        rows = self.rows_of(p)
        if rows:
            for ri, r in enumerate(rows):
                for ci, it in enumerate(r["items"]):
                    lab[it["b"]["id"]] = {"pick": ri + 1, "drop": ci + 1, "n": 2}
        return {"lab": lab, "gi": {}}

    def ms_data(self):
        if self._ms is None:
            self._ms = self.ms_build()
        return self._ms

    def ms_build(self):
        P = self.P
        sp, Bx = self.stack_plan(), P["box"]
        W = P["pallet"]["W"]
        segs, lay = [], []
        if self.is_conv():
            M = P["mech"]["conv"]
            v = max(1, M["vIn"]) * 1000 / 60
            te = plate_free = prev_end = lane_free = 0
            for r in sp["rows"]:
                o = {"li": r["i"], "t0": te, "rows": []}
                last_push = 0
                rows = (self.rows_of(r["p"]) or []) if r["p"] else []
                for ri, row in enumerate(rows):
                    its = sorted(row["items"], key=lambda it: -it["b"]["x"])
                    cs = []
                    gate = lane_free
                    for it in its:
                        b = it["b"]
                        ln = Bx["W"] if _turned(b) else Bx["L"]
                        tr = M["turnT"] if _turned(b) else 0
                        d1 = CONV_TURN_X - CONV_IN_X
                        d2 = max(0, b["x"] - CONV_TURN_X)
                        ta = te + d1 / v
                        tb = ta + tr
                        t1 = tb + d2 / v
                        dw = max(0, b["x"]) / v
                        if t1 < gate + dw:
                            w = gate + dw - t1
                            tb += w
                            t1 += w
                        cs.append({"b": b, "t0": te, "ta": ta, "tb": tb, "t1": t1})
                        te += (ln + M["gap"]) / v + tr
                    ready = max([c["t1"] for c in cs] + [last_push if ri else plate_free])
                    push = [ready, ready + M["pushT"]]
                    last_push = push[1]
                    lane_free = push[0] + M["pushT"] * 0.5
                    o["rows"].append({"ri": ri, "cs": cs, "depth": row["depth"], "y0": row["y0"], "push": push})
                sq0 = max(last_push, plate_free)
                o["sq"] = [sq0, sq0 + M["sqT"]]
                if r["l"].get("pad"):
                    p0 = max(prev_end, o["sq"][0] - P["cell"]["tPad"])
                    o["pad"] = [p0, p0 + P["cell"]["tPad"]]
                d0 = max(o["sq"][1], o["pad"][1] if o.get("pad") else 0)
                o["down"] = [d0, d0 + M["layerT"]]
                o["t1"] = o["down"][1]
                plate_free = o["t1"]
                lay.append(o["t1"] - prev_end)
                prev_end = o["t1"]
                segs.append(o)
            t = prev_end
            return {"kind": "conv", "segs": segs, "T": t + M["palletT"], "end": [t, t + M["palletT"]], "lay": lay}
        t = 0
        M = P["mech"]["cmp"]
        PP = {"x": -450, "y": W / 2}
        for r in sp["rows"]:
            L0 = t
            o = {"li": r["i"], "t0": t, "cs": []}
            if r["l"].get("pad"):
                o["pad"] = [t, t + P["cell"]["tPad"]]
                t += P["cell"]["tPad"]
            if r["p"]:
                bm = {}
                for b in r["p"]["boxes"]:
                    bm.setdefault(b["id"], b)
                for g in self.effective_groups(r["p"]):
                    for bid in g["boxIds"]:
                        b = bm.get(bid)
                        if not b:
                            continue
                        d = hypot(b["x"] - PP["x"], b["y"] - PP["y"])
                        mv = max(d / M["vXY"], M["rotT"] if _turned(b) else 0)
                        z = M["appZ"] / M["vZ"]
                        c = {"b": b, "zt": r["zt"], "t0": t, "tp": t + M["tPick"], "tm": t + M["tPick"] + mv, "tz": t + M["tPick"] + mv + z,
                             "tl": t + M["tPick"] + mv + z + M["tPlace"], "t1": 0}
                        c["t1"] = c["tl"] + z + d / M["vXY"]
                        o["cs"].append(c)
                        t = c["t1"]
            o["t1"] = t
            lay.append(t - L0)
            segs.append(o)
        end = [t, t + M["palletT"]]
        t += M["palletT"]
        return {"kind": "cmp", "segs": segs, "T": t, "end": end, "lay": lay, "PP": PP}

    def mech_est(self):
        D, sp = self.ms_data(), self.stack_plan()
        cpm = sp["boxes"] / (D["T"] / 60) if D["T"] > 0 else 0
        return {"t": D["T"], "picks": sp["boxes"], "cpm": cpm, "ppm": cpm, "lay": D["lay"]}
