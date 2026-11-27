"""Edits to a project. The browser sends an action name and arguments; the server applies it.

Each handler mirrors the matching click / drag / keyboard handler of the original app.
"""
from __future__ import annotations

import copy
import math

from .core import EQ
from .jsnum import fmt, jsmod, or_num, plus, r1, to_int32
from .model import LIBF, default_project, migrate_gripper, pick, uid

# Project fields the client may set directly with `set_field`.
EDITABLE_ROOTS = {"box", "pallet", "pad", "gripper", "cell", "mech", "recipe", "name"}
TEXT_FIELDS = {"box.name", "box.label", "pallet.name", "pad.name", "pad.rule", "gripper.name", "gripper.type", "gripper.preset.kind",
               "cell.side", "cell.robot", "cell.inDir", "cell.prog", "cell.wobj", "cell.tname", "mech.cmp.handling",
               "recipe.code", "recipe.customer", "recipe.line", "recipe.notes", "name", "cell.rwTag"}
BOOL_FIELDS = {"box.rot", "pad.top", "gripper.auto", "cell.baseAuto", "cell.padAuto", "cell.rwStack"}
MIN_VALUES = {"box.L": 1, "box.W": 1, "box.H": 1, "box.kg": 0, "box.maxLoad": 0, "pallet.L": 1, "pallet.W": 1, "pallet.H": 0, "pallet.maxH": 1,
              "pallet.maxKg": 1, "pallet.kg": 0, "pad.t": 0, "pad.n": 1, "pad.kg": 0, "gripper.kg": 0, "gripper.hgt": 50, "gripper.L": 50,
              "gripper.W": 50, "gripper.margin": 0, "gripper.cupD": 10, "gripper.cupPitch": 10, "gripper.cupMargin": 0, "gripper.cupKg": 0,
              "gripper.preset.n": 1, "gripper.preset.rows": 1, "gripper.preset.cols": 1, "cell.payload": 1, "cell.reach": 1000,
              "cell.vMax": 50, "cell.vPlace": 10, "cell.appZ": 0, "cell.appXY": 0, "cell.tPick": 0, "cell.tRel": 0, "cell.tPad": 0,
              "cell.target": 0, "cell.frame": 0, "cell.tool": 0, "recipe.no": 1, "cell.rwMax": 1}


class ActionError(ValueError):
    pass


def _get_path(o, p):
    for k in p.split("."):
        if not isinstance(o, dict):
            return None
        o = o.get(k)
    return o


def _set_path(o, p, v):
    ks = p.split(".")
    for k in ks[:-1]:
        o = o.setdefault(k, {})
    o[ks[-1]] = v


class ActionsMixin:
    # ------------------------------------------------------------------ dispatch
    def act(self, name: str, args: dict | None = None):
        fn = getattr(self, "a_" + name, None)
        if not fn:
            raise ActionError(f"Unknown action {name}")
        zc_before = len(self.zones())
        changed = fn(**(args or {}))
        if changed is not False:
            self.commit(zc_before, regroup=name not in ("set_equip", "new_project"))
        return changed

    def commit(self, zc_before, regroup=True):
        self.dirty()
        zc = len(self.zones())
        if regroup and zc_before and zc != zc_before:
            for p in self.P["patterns"]:
                self.auto_group(p)
            self.toast(f"Picks regrouped for the {zc}-zone gripper")
        self.build_steps()
        layers = self.P["layers"]
        self.ui["layer"] = min(self.ui["layer"], max(0, len(layers) - 1))
        cp = self.cur_pat()
        ids = {b["id"] for b in cp["boxes"]} if cp else set()
        self.ui["sel"] = [i for i in self.ui["sel"] if i in ids]

    def spec_changed(self):
        if self.P["gripper"].get("auto"):
            self.rebuild_zones()
        self.compute_candidates()
        for p in self.P["patterns"]:
            self.sort_groups(p)

    def _need_pat(self):
        if not self.cur_pat():
            self.toast("Add a layer first")
            return False
        return True

    def _sel(self):
        return set(self.ui["sel"])

    # ------------------------------------------------------------------ project
    def seed_project(self):
        self.P = default_project()
        self.rebuild_zones()
        self.build_steps()
        self.compute_candidates()
        best = [c for c in self.cands if c["best"]]
        ok = False
        for c in best:
            if self.build_stack_from(c["items"]) > 1:
                ok = True
                break
        if not ok:
            self.build_stack_from((best[0] if best else self.cands[0])["items"])
        self.P["name"] = "Carton 400 × 300 on AUS pallet"

    def a_new_project(self):
        self.seed_project()
        self.P["name"] = "New pallet program"
        self.ui.update(layer=0, sel=[], focusGroup=None, gsel=-1, gcup=None)

    def a_set_name(self, value=""):
        self.P["name"] = str(value).strip() or "Untitled pallet"

    def a_set_field(self, path: str, value=None):
        if path.split(".")[0] not in EDITABLE_ROOTS or path in ("gripper.zones", "gripper.preset"):
            raise ActionError(f"{path} can't be set directly")
        if path in BOOL_FIELDS:
            v = bool(value)
        elif path in TEXT_FIELDS:
            v = "" if value is None else str(value)
        else:
            v = plus(value)
            mn = MIN_VALUES.get(path)
            if isinstance(value, bool) or not math.isfinite(v) or (mn is not None and v < mn):
                self.toast("Enter a valid number")
                return False
        _set_path(self.P, path, v)
        if path in ("pad.rule", "pad.n"):
            self.apply_pad_rule()
        if path in ("gripper.L", "gripper.W"):
            self.P["gripper"]["auto"] = False
        if path == "box.rot" and not v:
            for p in self.P["patterns"]:
                for b in p["boxes"]:
                    b["rot"] = 0
        if path == "cell.side":
            for p in self.P["patterns"]:
                self.sort_groups(p)
        if path == "name":
            return
        self.spec_changed()

    def a_lib_apply(self, kind: str, item: dict):
        if kind not in LIBF:
            raise ActionError("Unknown library kind")
        P = self.P
        if kind == "machine":
            P["cell"] = {**P["cell"], **copy.deepcopy(item.get("cell") or {})}
            for k, v in (item.get("mech") or {}).items():
                P["mech"][k] = {**P["mech"].get(k, {}), **copy.deepcopy(v)}
            P["libRef"]["machine"] = item.get("id", "")
            if item.get("equip") in EQ and item["equip"] != P.get("equip"):
                self.a_set_equip(item["equip"])
            self.spec_changed()
            self.toast(f"{item.get('name', 'Machine')} loaded")
            return
        P[kind].update(pick(item, LIBF[kind]))
        P["libRef"][kind] = item.get("id", "")
        if kind == "gripper":
            migrate_gripper(P["gripper"])
            if P["gripper"].get("auto") or not P["gripper"].get("zones"):
                self.rebuild_zones()
        if kind == "pad":
            self.apply_pad_rule()
        self.spec_changed()
        if kind in ("box", "pallet"):
            self.toast(f"{item.get('name')} loaded. Use Whole pallet in step 5 to rebuild the layout.")

    def a_set_libref(self, kind: str, id: str = "", name=None):
        if kind not in LIBF:
            raise ActionError("Unknown library kind")
        self.P.setdefault("libRef", {})[kind] = str(id or "")
        if name and kind != "machine":
            self.P[kind]["name"] = str(name)[:200]

    def a_set_target(self, target: str):
        self.P["target"] = target

    # ------------------------------------------------------------------ cases on a layer
    def a_move_boxes(self, moves: list):
        p = self.cur_pat()
        if not p:
            return False
        mv = {m["id"]: m for m in moves}
        for b in p["boxes"]:
            m = mv.get(b["id"])
            if m:
                b["x"], b["y"] = r1(plus(m["x"])), r1(plus(m["y"]))
        self.sort_groups(p)

    def a_rotate_sel(self):
        p = self.cur_pat()
        sel = self._sel()
        if not p or not sel:
            self.toast("Select a case first")
            return False
        if self.P["box"].get("rot") is False:
            self.toast("This case is set to keep one direction")
            return False
        for b in p["boxes"]:
            if b["id"] in sel:
                b["rot"] = 0 if b["rot"] else 90
        self.sort_groups(p)

    def a_delete_sel(self):
        p = self.cur_pat()
        sel = self._sel()
        if not p or not sel:
            return False
        p["boxes"] = [b for b in p["boxes"] if b["id"] not in sel]
        for g in p["groups"]:
            g["boxIds"] = [i for i in g["boxIds"] if i not in sel]
        self.ui["sel"] = []
        self.sort_groups(p)

    def a_add_box(self):
        if not self._need_pat():
            return False
        p, u = self.cur_pat(), self.U()
        from .core import ovl
        rs = [self.rect_of(b) for b in p["boxes"]]
        for rot in ([0] if self.P["box"].get("rot") is False else [0, 90]):
            w, h = self.dims_rot(rot)
            y = u["y0"] + h / 2
            while y <= u["y1"] - h / 2 + 0.1:
                x = u["x0"] + w / 2
                while x <= u["x1"] - w / 2 + 0.1:
                    r = {"x0": x - w / 2, "x1": x + w / 2, "y0": y - h / 2, "y1": y + h / 2}
                    if not any(ovl(r, q) for q in rs):
                        b = {"id": uid(), "x": r1(x), "y": r1(y), "rot": rot}
                        p["boxes"].append(b)
                        self.ui["sel"] = [b["id"]]
                        self.sort_groups(p)
                        return
                    x += 10
                y += 10
        b = {"id": uid(), "x": self.P["pallet"]["L"] / 2, "y": self.P["pallet"]["W"] / 2, "rot": 0}
        p["boxes"].append(b)
        self.ui["sel"] = [b["id"]]
        self.toast("No free space left. Case placed in the centre.")

    def a_dup_sel(self):
        p = self.cur_pat()
        sel = self._sel()
        if not p or not sel:
            return False
        ns = []
        for b in [b for b in p["boxes"] if b["id"] in sel]:
            n = {"id": uid(), "x": b["x"] + 40, "y": b["y"] - 40, "rot": b["rot"]}
            p["boxes"].append(n)
            ns.append(n["id"])
        self.ui["sel"] = ns

    def a_transform(self, fx=False, fy=False):
        if not self._need_pat():
            return False
        p = self.cur_pat()
        for b in p["boxes"]:
            if fx:
                b["x"] = r1(self.P["pallet"]["L"] - b["x"])
            if fy:
                b["y"] = r1(self.P["pallet"]["W"] - b["y"])
        self.sort_groups(p)

    def a_nudge(self, dx=0, dy=0, free=False):
        p = self.cur_pat()
        sel = self._sel()
        if not p or not sel:
            return False
        orig = {b["id"]: b for b in p["boxes"] if b["id"] in sel}
        u = self.U()
        inside = all(self.rect_of(o)["x0"] >= u["x0"] - 0.5 and self.rect_of(o)["x1"] <= u["x1"] + 0.5 and self.rect_of(o)["y0"] >= u["y0"] - 0.5 and self.rect_of(o)["y1"] <= u["y1"] + 0.5 for o in orig.values())
        if not free and inside:
            cx, cy = self._clamp_move(dx, dy, orig.values())
            if cx == 0 and cy == 0 and (dx or dy):
                self.toast("That case is already at the pallet edge. Hold Alt with the arrow keys to go past it.")
                return False
            dx, dy = cx, cy
        for b in p["boxes"]:
            if b["id"] in sel:
                b["x"] = r1(b["x"] + dx)
                b["y"] = r1(b["y"] + dy)

    def _clamp_move(self, dx, dy, orig):
        bx0 = by0 = 1e9
        bx1 = by1 = -1e9
        for o in orig:
            q = self.rect_of({"x": o["x"] + dx, "y": o["y"] + dy, "rot": o["rot"]})
            bx0, by0, bx1, by1 = min(bx0, q["x0"]), min(by0, q["y0"]), max(bx1, q["x1"]), max(by1, q["y1"])
        u = self.U()
        if bx1 - bx0 <= u["x1"] - u["x0"] + 0.5:
            if bx0 < u["x0"]:
                dx += u["x0"] - bx0
            elif bx1 > u["x1"]:
                dx -= bx1 - u["x1"]
        if by1 - by0 <= u["y1"] - u["y0"] + 0.5:
            if by0 < u["y0"]:
                dy += u["y0"] - by0
            elif by1 > u["y1"]:
                dy -= by1 - u["y1"]
        return r1(dx), r1(dy)

    def a_select_all(self):
        p = self.cur_pat()
        self.ui["sel"] = [b["id"] for b in p["boxes"]] if p else []
        return False

    # ------------------------------------------------------------------ picks
    def a_group_sel(self):
        p = self.cur_pat()
        ids = list(self.ui["sel"])
        if not p or not ids:
            self.toast("Select the cases to pick together")
            return False
        N = len(self.zones())
        if len(ids) > N:
            self.toast(f"The gripper has {N} zones. Select {N} cases or fewer.")
            return False
        sel = set(ids)
        for g in p["groups"]:
            g["boxIds"] = [i for i in g["boxIds"] if i not in sel]
        m = self.box_map(p)
        g = {"id": uid(), "boxIds": ids, "mode": "together", "flip": False}
        p["groups"].append(g)
        self.best_flip(p, g, m)
        pl = self.group_plan(p, g, m)
        if pl["resid"] > 2 or pl["mixed"]:
            g["mode"] = "seq"
            self.best_flip(p, g, m)
        self.sort_groups(p)
        self.ui["focusGroup"] = g["id"]

    def a_ungroup_sel(self):
        p = self.cur_pat()
        sel = self._sel()
        if not p or not sel:
            return False
        for g in p["groups"]:
            g["boxIds"] = [i for i in g["boxIds"] if i not in sel]
        self.sort_groups(p)

    def a_grp_auto(self):
        if not self._need_pat():
            return False
        p = self.cur_pat()
        self.auto_group(p)
        self.ui["focusGroup"] = None
        self.toast(f"Grouped into {len(p['groups'])} picks")

    def a_grp_all(self):
        for p in self.P["patterns"]:
            self.auto_group(p)
        self.ui["focusGroup"] = None

    def a_grp_sort(self):
        p = self.cur_pat()
        if not p:
            return False
        p["lockOrder"] = False
        for g in p["groups"]:
            g["rev"] = False
        self.sort_groups(p)

    def a_grp_clear(self):
        p = self.cur_pat()
        if not p:
            return False
        p["groups"] = []
        self.ui["focusGroup"] = None

    def a_grp_op(self, gid: str, op: str):
        p = self.cur_pat()
        g = next((x for x in p["groups"] if x["id"] == gid), None) if p else None
        if not g:
            return False
        i = p["groups"].index(g)
        if op == "mode":
            g["mode"] = "seq" if g.get("mode") == "together" else "together"
        elif op == "flip":
            g["flip"] = not g.get("flip")
        elif op == "rev":
            g["rev"] = not g.get("rev")
            g["boxIds"].reverse()
        elif op == "up" and i > 0:
            p["groups"].insert(i - 1, p["groups"].pop(i))
            p["lockOrder"] = True
        elif op == "dn" and i < len(p["groups"]) - 1:
            p["groups"].insert(i + 1, p["groups"].pop(i))
            p["lockOrder"] = True
        elif op == "del":
            p["groups"].pop(i)
        self.ui["focusGroup"] = None if op == "del" else g["id"]

    # ------------------------------------------------------------------ patterns and layers
    def a_new_pattern(self, copy_current=False):
        src = self.cur_pat()
        np_ = {"id": uid(), "name": self.next_letter(), "boxes": [], "groups": []}
        if copy_current and src:
            mp = {}
            for b in src["boxes"]:
                n = {**b, "id": uid()}
                mp[b["id"]] = n["id"]
                np_["boxes"].append(n)
            np_["groups"] = [{**g, "id": uid(), "boxIds": [mp.get(i) for i in g["boxIds"]]} for g in src["groups"]]
        self.P["patterns"].append(np_)
        li = self.ui["layer"]
        if 0 <= li < len(self.P["layers"]):
            self.P["layers"][li]["pat"] = np_["id"]
        else:
            self.P["layers"].append({"pat": np_["id"], "pad": False})
        self.ui["sel"] = []
        self.toast(f"Pattern {np_['name']} made and set on layer {li + 1}")

    def a_pattern_rename(self, pid: str, name: str):
        p = self.pat(pid)
        if not p:
            return False
        p["name"] = str(name).strip()[:16] or "P"

    def a_pattern_use(self, pid: str, layer=None):
        li = self.ui["layer"] if layer is None else int(layer)
        if not (0 <= li < len(self.P["layers"])) or not self.pat(pid):
            return False
        self.P["layers"][li]["pat"] = pid
        self.ui["sel"] = []
        self.ui["focusGroup"] = None

    def a_pattern_delete(self, pid: str):
        if any(l["pat"] == pid for l in self.P["layers"]) or len(self.P["patterns"]) < 2:
            return False
        self.P["patterns"] = [p for p in self.P["patterns"] if p["id"] != pid]

    def a_cand_apply(self, index: int):
        if not self._need_pat():
            return False
        self.compute_candidates()
        cd = self.cands[int(index)]
        p = self.cur_pat()
        p["boxes"] = [{"id": uid(), **i} for i in cd["items"]]
        p["groups"] = []
        self.dirty()
        self.auto_group(p)
        self.ui["sel"] = []
        self.toast(f"{cd['name']} used on pattern {p['name']}")

    def a_cand_stack(self, index: int):
        self.compute_candidates()
        n = self.build_stack_from(self.cands[int(index)]["items"])
        L = len(self.P["layers"])
        self.toast(f"Pallet built: {L} layers, A and B interlocked" if n > 1 else f"Pallet built: {L} layers. No turned version supports well, so every layer is the same. Add pads or edit a B layer to interlock.")

    def a_layer_select(self, layer: int):
        self.ui["layer"] = int(layer)
        self.ui["sel"] = []
        self.ui["focusGroup"] = None
        return False

    def a_layer_add(self):
        P = self.P
        last = P["layers"][-1] if P["layers"] else None
        cp = self.cur_pat()
        pid = cp["id"] if cp else P["patterns"][0]["id"]
        if last and len(P["patterns"]) > 1:
            i = next((k for k, p in enumerate(P["patterns"]) if p["id"] == last["pat"]), -1)
            pid = P["patterns"][(i + 1) % min(2, len(P["patterns"]))]["id"]
        P["layers"].append({"pat": pid, "pad": P["pad"].get("rule") == "all"})
        self.ui["layer"] = len(P["layers"]) - 1

    def a_layer_del(self):
        if len(self.P["layers"]) < 2:
            self.toast("A pallet needs at least one layer")
            return False
        self.P["layers"].pop(self.ui["layer"])
        self.ui["layer"] = min(self.ui["layer"], len(self.P["layers"]) - 1)

    def a_layer_move(self, up=True):
        j = self.ui["layer"] + (1 if up else -1)
        L = self.P["layers"]
        if j < 0 or j >= len(L):
            return False
        L[self.ui["layer"]], L[j] = L[j], L[self.ui["layer"]]
        self.ui["layer"] = j

    def a_layer_fill(self):
        seq = []
        for l in self.P["layers"]:
            if l["pat"] not in seq:
                seq.append(l["pat"])
        if self.P["pad"].get("rule") == "custom":
            self.P["pad"]["rule"] = "first"
        self.fill_layers(seq or [self.P["patterns"][0]["id"]])
        self.toast(f"{len(self.P['layers'])} layers fit under {fmt(self.P['pallet']['maxH'])} mm and {fmt(self.P['pallet']['maxKg'])} kg")

    def a_layer_alt(self):
        if len(self.P["patterns"]) < 2:
            self.toast("Make a second pattern first")
            return False
        a, b = self.P["patterns"][0]["id"], self.P["patterns"][1]["id"]
        for i, l in enumerate(self.P["layers"]):
            l["pat"] = b if i % 2 else a

    def a_layer_set_pad(self, layer: int, pad: bool):
        self.P["layers"][int(layer)]["pad"] = bool(pad)
        self.P["pad"]["rule"] = "custom"

    # ------------------------------------------------------------------ equipment
    def a_set_equip(self, equip: str):
        P = self.P
        if equip not in EQ or P.get("equip") == equip:
            return False
        P["equip"] = equip
        g = P["gripper"]
        if equip in ("robot1", "cmp"):
            g["preset"] = {**g.get("preset", {}), "kind": "y", "n": 1}
            g["auto"] = True
            self.rebuild_zones()
        elif equip == "robotN" and len(self.zones()) < 2:
            g["preset"] = {**g.get("preset", {}), "kind": "y", "n": 2}
            g["auto"] = True
            self.rebuild_zones()
        if P.get("target") not in self.targets_for():
            P["target"] = "mechS7" if self.is_mech() else "abb"
        self.compute_candidates()
        fixed = 0
        if equip == "conv":
            bad = [p for p in P["patterns"] if p["boxes"] and not self.rows_of(p)]
            if bad:
                c = next((c for c in self.cands if c["best"]), self.cands[0] if self.cands else None)
                if c and c["items"]:
                    self.build_stack_from(c["items"])
                    fixed = len(bad)
        self.dirty()
        for p in P["patterns"]:
            self.auto_group(p)
        self.build_steps()
        t = EQ[equip]["t"]
        self.toast(f"{t} selected. The old pattern couldn't be formed in rows, so a row pattern was built." if fixed else f"{t} selected")

    # ------------------------------------------------------------------ rows (conventional palletiser)
    def _row_edit(self, fn):
        p = self.cur_pat()
        if not p:
            return False
        rows = self.rows_of(p)
        if not rows:
            self.toast("This pattern is not in rows. Use Rebuild in rows first.")
            return False
        spec = self.spec_of(rows)
        fn(spec)
        p["boxes"] = self.layout_rows([r for r in spec if r["c"]])
        p["groups"] = []
        self.ui["sel"] = []

    def a_row_turn(self, ri: int, ci: int):
        def f(s):
            s[ri]["c"][ci] = 0 if s[ri]["c"][ci] else 90
        return self._row_edit(f)

    def a_conv_click(self, box_id: str):
        p = self.cur_pat()
        rows = self.rows_of(p)
        if not rows:
            return False
        if self.P["box"].get("rot") is False:
            self.toast("This case may not be turned. Change that in step 1, More case settings.")
            return False
        for ri, r in enumerate(rows):
            for ci, it in enumerate(r["items"]):
                if it["b"]["id"] == box_id:
                    def f(s, ri=ri, ci=ci):
                        s[ri]["c"][ci] = 0 if s[ri]["c"][ci] else 90
                        if s[ri]["al"] == "x":
                            s[ri]["al"] = "c"
                    return self._row_edit(f)
        return False

    def a_row_addc(self, ri: int):
        return self._row_edit(lambda s: s[ri]["c"].append(s[ri]["c"][-1] if s[ri]["c"] else 0))

    def a_row_delc(self, ri: int):
        return self._row_edit(lambda s: s[ri]["c"].pop() if s[ri]["c"] else None)

    def a_row_up(self, ri: int):
        def f(s):
            s[ri - 1], s[ri] = s[ri], s[ri - 1]
        return self._row_edit(f) if ri > 0 else False

    def a_row_dn(self, ri: int):
        def f(s):
            s[ri + 1], s[ri] = s[ri], s[ri + 1]
        return self._row_edit(f)

    def a_row_del(self, ri: int):
        return self._row_edit(lambda s: s.pop(ri))

    def a_row_align(self, ri: int, al: str):
        def f(s):
            s[ri]["al"] = al
        return self._row_edit(f)

    def a_row_addrow(self, rot: int = 0):
        a = 90 if rot else 0
        X = self.usable_wh()[0]
        n = max(1, math.floor(X / (self.P["box"]["W"] if a else self.P["box"]["L"]) + 1e-6))
        return self._row_edit(lambda s: s.append({"c": [a] * n, "al": "c"}))

    def a_row_rebuild(self):
        p = self.cur_pat()
        self.compute_candidates()
        c = next((c for c in self.cands if c["best"]), self.cands[0] if self.cands else None)
        if not p or not c:
            return False
        p["boxes"] = [{"id": uid(), **i} for i in c["items"]]
        p["groups"] = []
        self.toast(f"Pattern {p['name']} rebuilt in rows")

    # ------------------------------------------------------------------ gripper
    def _ensure_zones(self):
        if not self.P["gripper"].get("zones"):
            self.P["gripper"]["zones"] = [{"x": 0, "y": 0, "rot": 0}]

    def _sort_all(self):
        for p in self.P["patterns"]:
            self.sort_groups(p)

    def a_preset(self, kind: str):
        pr = self.P["gripper"]["preset"]
        pr["kind"] = kind
        if kind == "grid" and to_int32(pr.get("rows")) * to_int32(pr.get("cols")) < 2:
            pr["rows"], pr["cols"] = 2, 2
        self.rebuild_zones()
        self.ui["gsel"] = -1
        self.ui["gcup"] = None

    def a_preset_apply(self):
        self.rebuild_zones()
        self.ui["gsel"] = -1
        self.ui["gcup"] = None

    def a_zone_add(self):
        from .core import ovl
        g, Z = self.P["gripper"], self.zones()
        if len(Z) >= 8:
            self.toast("A gripper can have up to 8 zones")
            return False
        self._ensure_zones()
        w, h = self.P["box"]["L"], self.P["box"]["W"]
        cands = []
        for z in Z:
            cands += [{"x": z["x"] + z["w"] / 2 + w / 2, "y": z["y"]}, {"x": z["x"], "y": z["y"] - z["h"] / 2 - h / 2},
                      {"x": z["x"] - z["w"] / 2 - w / 2, "y": z["y"]}, {"x": z["x"], "y": z["y"] + z["h"] / 2 + h / 2}]
        free = next((c for c in cands if not any(ovl({"x0": c["x"] - w / 2, "x1": c["x"] + w / 2, "y0": c["y"] - h / 2, "y1": c["y"] + h / 2}, self.zone_rect(z)) for z in Z)), {"x": 0, "y": 0})
        g["zones"].append({"x": r1(free["x"]), "y": r1(free["y"]), "rot": 0})
        g["auto"] = False
        if self.grip_issues()["out"]:
            self.fit_frame()
        self.ui["gsel"] = len(self.zones()) - 1

    def _turn_zone_cups(self, z, new_rot):
        was = 90 if jsmod(jsmod(z.get("rot") or 0, 180) + 180, 180) else 0
        now = 90 if jsmod(jsmod(new_rot or 0, 180) + 180, 180) else 0
        if was == now:
            return
        z["nx"], z["ny"] = to_int32(z.get("ny")), to_int32(z.get("nx"))
        if isinstance(z.get("cups"), list):
            z["cups"] = [{"x": r1(-c["y"]), "y": r1(c["x"])} if now else {"x": r1(c["y"]), "y": r1(-c["x"])} for c in z["cups"]]

    def a_zone_rot(self):
        k = self.ui["gsel"]
        if k < 0:
            self.toast("Select a zone first")
            return False
        self._ensure_zones()
        if k >= len(self.P["gripper"]["zones"]):
            return False
        z = self.P["gripper"]["zones"][k]
        self._turn_zone_cups(z, 0 if z.get("rot") else 90)
        z["rot"] = 0 if z.get("rot") else 90
        self.P["gripper"]["auto"] = False

    def a_zone_del(self, k=None):
        k = self.ui["gsel"] if k is None else int(k)
        self._ensure_zones()
        zs = self.P["gripper"]["zones"]
        if k < 0 or k >= len(zs):
            self.toast("Select a zone first")
            return False
        if len(zs) < 2:
            self.toast("The gripper needs at least one zone")
            return False
        zs.pop(k)
        self.P["gripper"]["auto"] = False
        self.ui["gsel"] = -1
        self.ui["gcup"] = None

    def a_zone_move(self, k: int, x, y):
        self._ensure_zones()
        z = self.P["gripper"]["zones"][int(k)]
        z["x"], z["y"] = r1(plus(x)), r1(plus(y))
        self.P["gripper"]["auto"] = False
        self.ui["gsel"] = int(k)
        self._sort_all()

    def a_zone_nudge(self, dx=0, dy=0):
        k = self.ui["gsel"]
        if k < 0:
            return False
        self._ensure_zones()
        z = self.P["gripper"]["zones"][k]
        z["x"], z["y"] = r1(z["x"] + dx), r1(z["y"] + dy)
        self.P["gripper"]["auto"] = False

    def a_zone_set(self, k: int, f: str, v):
        v = plus(v)
        if not math.isfinite(v) or f not in ("x", "y", "rot"):
            return False
        self._ensure_zones()
        z = self.P["gripper"]["zones"][int(k)]
        if f == "rot":
            self._turn_zone_cups(z, v)
        z[f] = v
        self.P["gripper"]["auto"] = False
        self.ui["gsel"] = int(k)

    def a_frame_set(self, L=None, W=None):
        g = self.P["gripper"]
        if L is not None:
            g["L"] = plus(L)
        if W is not None:
            g["W"] = plus(W)
        g["auto"] = False
        self._sort_all()

    def a_frame_fit(self):
        self.fit_frame()
        self.P["gripper"]["auto"] = False

    def _cup_zone(self):
        gc = self.ui["gcup"]
        return gc["z"] if gc else self.ui["gsel"]

    def _make_manual(self, k):
        self._ensure_zones()
        if k >= len(self.P["gripper"]["zones"]):
            return
        z = self.P["gripper"]["zones"][k]
        if not isinstance(z.get("cups"), list):
            z["cups"] = self.zone_cups_rel(self.zones()[k])

    def a_cup_add(self):
        if self.P["gripper"].get("type") != "vacuum":
            self.toast("Switch the gripper type to Vacuum to use cups")
            return False
        k = self._cup_zone()
        if k is None or k < 0:
            self.toast("Select a zone first, then add a cup")
            return False
        z = self.zones()[k]
        cg = self.cup_geom()
        d, m = cg["d"], cg["m"]
        cs = self.zone_cups_rel(z)
        ex, ey = max(0, z["w"] / 2 - m - d / 2), max(0, z["h"] / 2 - m - d / 2)
        cands = []
        x = -ex
        while x <= ex + 0.1:
            y = -ey
            while y <= ey + 0.1:
                cands.append({"x": r1(x), "y": r1(y)})
                y += 5
            x += 5
        cands.sort(key=lambda c: math.hypot(c["x"], c["y"]))
        free = next((c for c in cands if all(math.hypot(o["x"] - c["x"], o["y"] - c["y"]) >= d + 5 for o in cs)), None)
        if not free:
            self.toast(f"There's no free space for another cup in zone {k + 1}. Move or delete a cup, or use smaller cups.")
            return False
        self._make_manual(k)
        arr = self.P["gripper"]["zones"][k]["cups"]
        arr.append(free)
        self.ui["gcup"] = {"z": k, "i": len(arr) - 1}
        self.ui["gsel"] = k
        self.toast(f"Cup added to zone {k + 1}. Drag it into place.")

    def a_cup_del(self):
        gc = self.ui["gcup"]
        if not gc:
            self.toast("Select a cup first")
            return False
        self._make_manual(gc["z"])
        cups = self.P["gripper"]["zones"][gc["z"]]["cups"]
        if 0 <= gc["i"] < len(cups):
            cups.pop(gc["i"])
        self.ui["gcup"] = None

    def a_cup_reset(self, k=None):
        if k is None:
            k = self._cup_zone()
        if k is None or k < 0:
            self.toast("Select a zone first")
            return False
        self._ensure_zones()
        zs = self.P["gripper"]["zones"]
        z = zs[k] if k < len(zs) else None
        if not z or not isinstance(z.get("cups"), list):
            self.toast(f"Zone {k + 1} already uses an even grid")
            return False
        del z["cups"]
        self.ui["gcup"] = None
        self.toast(f"Zone {k + 1} cups reset to an even grid")

    def a_cup_copy_all(self):
        self._ensure_zones()
        zs, Z = self.P["gripper"]["zones"], self.zones()
        if len(zs) < 2:
            return False
        src = zs[0]
        for k, z in enumerate(zs):
            if not k:
                continue
            same = Z[k]["rot"] == Z[0]["rot"]
            z["nx"] = to_int32(src.get("nx")) if same else to_int32(src.get("ny"))
            z["ny"] = to_int32(src.get("ny")) if same else to_int32(src.get("nx"))
            if isinstance(src.get("cups"), list):
                z["cups"] = [{"x": c["x"], "y": c["y"]} if same else ({"x": r1(-c["y"]), "y": r1(c["x"])} if Z[k]["rot"] else {"x": r1(c["y"]), "y": r1(-c["x"])}) for c in src["cups"]]
            else:
                z.pop("cups", None)
        self.ui["gcup"] = None
        self.toast("Zone 1 cup layout copied to every zone")

    def a_cup_move(self, z: int, i: int, x, y):
        z, i = int(z), int(i)
        self._make_manual(z)
        c = self.P["gripper"]["zones"][z]["cups"][i]
        c["x"], c["y"] = r1(plus(x)), r1(plus(y))
        self.ui["gcup"] = {"z": z, "i": i}
        self.ui["gsel"] = z
        self._sort_all()

    def a_cup_nudge(self, dx=0, dy=0):
        gc = self.ui["gcup"]
        if not gc:
            return False
        self._make_manual(gc["z"])
        cups = self.P["gripper"]["zones"][gc["z"]]["cups"]
        if not (0 <= gc["i"] < len(cups)):
            return False
        c = cups[gc["i"]]
        c["x"], c["y"] = r1(c["x"] + dx), r1(c["y"] + dy)

    def a_cup_count(self, k: int, f: str, v):
        if f not in ("nx", "ny"):
            return False
        raw = "" if v is None else str(v).strip()
        try:
            val = 0 if raw == "" else max(0, min(12, int(round(float(raw)))))
        except ValueError:
            val = 0
        self._ensure_zones()
        zs = self.P["gripper"]["zones"]
        if int(k) >= len(zs):
            return False
        z = zs[int(k)]
        z[f] = val
        z.pop("cups", None)
        self.ui["gcup"] = None
        self.ui["gsel"] = int(k)

    def a_cup_set(self, f: str, v):
        gc = self.ui["gcup"]
        v = plus(v)
        if not gc or not math.isfinite(v) or f not in ("x", "y"):
            return False
        self._make_manual(gc["z"])
        c = self.P["gripper"]["zones"][gc["z"]]["cups"][gc["i"]]
        c[f] = r1(v)

    def a_select_cup(self, gcup=None, gsel=None):
        self.ui["gcup"] = gcup
        if gsel is not None:
            self.ui["gsel"] = int(gsel)
        return False
