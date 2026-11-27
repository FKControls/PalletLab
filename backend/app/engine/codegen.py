"""Robot programs and PLC recipe files (ABB, KUKA, FANUC, UR, Siemens, CSV, JSON and mechanical machines).

Output text matches the original browser app exactly; tests/test_parity.py checks this.
"""
from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone

from .core import EQ
from .jsnum import f1, f3, js_str, jsmod, or_num, to_int32

UNDEF = object()  # a value JSON.stringify leaves out


def TB(b) -> str:
    return "TRUE" if b else "FALSE"


def safe_name(n, mx=24) -> str:
    n = re.sub(r"[^A-Za-z0-9_]", "_", js_str(n))
    n = re.sub(r"_+", "_", n)
    n = re.sub(r"^_|_$", "", n)
    if not re.match(r"[A-Za-z]", n):
        n = "P" + n
    return n[:mx] or "PL"


def js_json(v, indent: int = 1) -> str:
    """JSON.stringify(v, null, indent) with JavaScript number formatting."""

    def enc(x, level):
        if x is UNDEF:
            return None
        if x is None:
            return "null"
        if isinstance(x, bool):
            return "true" if x else "false"
        if isinstance(x, (int, float)):
            if isinstance(x, float) and not math.isfinite(x):
                return "null"
            return js_str(x)
        if isinstance(x, str):
            return json.dumps(x, ensure_ascii=False)
        pad_in = "\n" + " " * (indent * (level + 1))
        pad_out = "\n" + " " * (indent * level)
        if isinstance(x, (list, tuple)):
            if not x:
                return "[]"
            parts = [enc(i, level + 1) or "null" for i in x]
            return "[" + pad_in + ("," + pad_in).join(parts) + pad_out + "]"
        if isinstance(x, dict):
            parts = []
            for k, val in x.items():
                e = enc(val, level + 1)
                if e is None:
                    continue
                parts.append(json.dumps(str(k), ensure_ascii=False) + ": " + e)
            if not parts:
                return "{}"
            return "{" + pad_in + ("," + pad_in).join(parts) + pad_out + "}"
        return json.dumps(x)

    return enc(v, 0)


def ascii_only(text: str) -> str:
    """The JS replace(/×/g,'x').replace(/·/g,'-').replace(/[^\\x00-\\x7F]/g,'?'), per UTF-16 unit."""
    text = text.replace("×", "x").replace("·", "-")
    out = []
    for ch in text:
        o = ord(ch)
        if o < 0x80:
            out.append(ch)
        else:
            out.append("??" if o > 0xFFFF else "?")
    return "".join(out)


def _shl(k) -> int:
    """JS `1<<k` as an int32."""
    v = (1 << (to_int32(k) & 31)) & 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


def _hex(v: int, width: int) -> str:
    s = format(abs(v), "X").rjust(width, "0")
    return ("-" + s) if v < 0 else s


def _turned(b) -> bool:
    return bool(jsmod(b["rot"], 180))


GEN_META = {
    "abb": {"name": "ABB", "sub": "IRC5 / OmniCore · RAPID module", "ext": "mod",
            "how": ["Copy the .mod file to the controller over FTP, USB or the RobotStudio file transfer, into HOME:.", "Load it into the motion task (T_ROB1) next to your palletising motion module, or load it at run time with Load \\Dynamic.", "Set up the workobject on the pallet corner so X and Y match the pallet frame shown in PalletLab.", "Run in reduced speed first and check every approach direction."]},
    "kuka": {"name": "KUKA", "sub": "KR C4 / KR C5 · KRL .dat", "ext": "dat",
             "how": ["Copy the .dat into KRC:\\R1\\Program with WorkVisual or a USB stick (expert user level).", "Create a matching .src with your palletising loop that reads PL_DROPS[i].", "Teach BASE on the pallet corner so X and Y match the PalletLab pallet frame.", "Check A (turn about Z): KUKA A is the first Euler angle, so the tool stays pointing down with C 180."]},
    "fanuc": {"name": "FANUC", "sub": "R-30iB · TP .LS positions", "ext": "ls",
              "how": ["Loading a .LS file needs the ASCII Upload option. Without it, use the CSV export with a KAREL loader.", "Copy the file to MD: or UD1: and load it from the file menu.", "Set the user frame on the pallet corner (UF in the file) and the gripper tool frame (UT).", "Zone masks are in R[101] onward, one per drop. Layer, pick and approach data are in the CSV export."]},
    "ur": {"name": "Universal Robots", "sub": "e-Series · URScript", "ext": "script",
           "how": ["Copy the .script to the teach pendant over USB or SFTP into /programs.", "Add it to your program with a Script node (File), before the palletising loop.", "Teach a pallet feature or pose on the pallet corner and pass it as pallet.", "Use pl_pose(i, pallet, pl_app_z) for the approach and pl_pose(i, pallet, 0) to place."]},
    "siemens": {"name": "Siemens", "sub": "S7-1500 · SCL data block for TIA Portal", "ext": "scl",
                "how": ["In TIA Portal open External source files, add the .scl file, then right-click and choose Generate blocks from source.", "This makes the PLC data type and a data block holding every drop.", "Pass the drop data to the robot through the SIMATIC Robot Library or your PROFINET handshake.", "Positions are in mm in the pallet frame. Convert to the robot base frame in the PLC or the robot."]},
    "rockwell": {"name": "Rockwell", "sub": "Studio 5000 · PLC recipe, robot fed per drop", "ext": "L5X",
                 "how": ["In Studio 5000, right-click a ladder routine, choose Import Rungs, and pick this file.", "It adds the data types PL_Recipe, PL_Layer and PL_Drop and one recipe tag holding every drop, in robot order.", "Offsets are measured from the pallet centre as drawn in PalletLab, X and Y along the pallet edges, Z up from the deck.", "For each drop, copy PlaceOrient, PlaceX/Y/Z and ApproachX/Y/Z to the robot (giPlaceOrientation, aiXplacePos and so on). The rung only brings the tag in and can be deleted."]},
    "csv": {"name": "CSV", "sub": "Any controller · one row per drop", "ext": "csv",
            "how": ["Use with any robot or PLC that can read a table, for example Yaskawa, Stäubli, Kawasaki or a FANUC KAREL loader.", "Coordinates are in the pallet frame with the TCP at the top of the placed case."]},
    "json": {"name": "JSON", "sub": "Full project for MES or custom software", "ext": "json",
             "how": ["Readable by MES, WMS or your own software. Includes the full layer stack and every drop."]},
    "mechS7": {"name": "Siemens S7", "sub": "S7-1500 / 1200 · recipe data block (SCL)", "ext": "scl",
               "how": ["In TIA Portal, add the .scl file under External source files and choose Generate blocks from source.", "Your palletiser program reads this recipe data block. Map the field names to your own blocks if they differ.", "Download to the PLC, select the recipe on the HMI and run the first pallet slowly."]},
    "mechCSV": {"name": "CSV", "sub": "Any PLC or HMI · one row per case", "ext": "csv",
                "how": ["Import into the HMI or PLC recipe table. Coordinates are in mm from the pallet corner."]},
    "mechJSON": {"name": "JSON", "sub": "Full recipe for MES or custom software", "ext": "json",
                 "how": ["Readable by MES, WMS or your own software. Includes the recipe, machine settings and every layer."]},
}


class CodegenMixin:
    now_utc: datetime | None = None   # set in tests to fix the timestamp
    now_local: datetime | None = None

    def _now_utc(self):
        return self.now_utc or datetime.now(timezone.utc)

    def _now_local(self):
        return self.now_local or datetime.now()

    def header(self, cm):
        P = self.P
        d = self._now_utc().strftime("%Y-%m-%d %H:%M")
        B, PL = P["box"], P["pallet"]
        name = re.sub(r"[\r\n]", " ", js_str(P["name"]))
        return [f"{cm} PalletLab by Fibre King · generated {d}", f"{cm} Project: {name}",
                f"{cm} Case {js_str(B['L'])} x {js_str(B['W'])} x {js_str(B['H'])} mm, {js_str(B['kg'])} kg · Pallet {js_str(PL['L'])} x {js_str(PL['W'])} mm",
                f"{cm} Pallet frame: origin at pallet corner, X along {js_str(PL['L'])} mm side, Y along {js_str(PL['W'])} mm side, Z up from the deck.",
                f"{cm} TCP target = gripper centre at the TOP face of the placed case(s). rz = tool turn about Z in degrees.",
                f"{cm} Zone masks: bit 0 = zone 1. Approach offset (ax, ay) is where to come in from, in mm, before the final straight move."]

    def build_drops(self):
        sp = self.stack_plan()
        rows = []
        av = self.approach_vec()
        for r in sp["rows"]:
            if not r["p"]:
                continue
            m = self.box_map(r["p"])
            for gi, g in enumerate(self.effective_groups(r["p"])):
                pl = self.group_plan(r["p"], g, m)
                pick_mask = 0
                for k in pl["zoneOf"].values():
                    pick_mask |= _shl(k)
                nd = len(pl["drops"])
                for di, d in enumerate(pl["drops"]):
                    mask = 0
                    for k in d["zones"]:
                        mask |= _shl(k)
                    rows.append({"layer": r["i"] + 1, "pick": gi + 1, "drop": di + 1, "nPick": len(g["boxIds"]), "pickMask": pick_mask,
                                 "x": d["tcp"]["x"], "y": d["tcp"]["y"], "z": r["zt"], "rz": d["a"], "mask": mask, "ax": av["x"], "ay": av["y"],
                                 "last": di == nd - 1, "pad": bool(r["l"].get("pad") and gi == 0 and di == 0)})
        return rows, sp

    # ----------------------------------------------------------------- robots
    def gen_abb(self):
        P = self.P
        rows, sp = self.build_drops()
        c = P["cell"]
        n = safe_name(c["prog"], 28)
        N, NL = max(1, len(rows)), max(1, len(sp["rows"]))
        vac = P["gripper"].get("type") == "vacuum"
        zl = [f"  !   Zone {k + 1}: x {f1(z['x'])} y {f1(z['y'])} size {f1(z['w'])} x {f1(z['h'])}" + (f" · {len(self.zone_cups_rel(z))} cups" if vac else "") for k, z in enumerate(self.zones())]
        t = f"MODULE {n}\n" + "\n".join(self.header("  !")) + "\n" + "\n".join(zl) + "\n\n"
        t += "  RECORD palDrop\n    num layer;\n    num pick;\n    num drop;\n    num nPick;\n    num pickZones;\n    pos tcp;\n    num rz;\n    num dropZones;\n    num ax;\n    num ay;\n    bool lastDrop;\n    bool padFirst;\n  ENDRECORD\n\n"
        t += f"  CONST num caseL:={f1(P['box']['L'])};\n  CONST num caseW:={f1(P['box']['W'])};\n  CONST num caseH:={f1(P['box']['H'])};\n  CONST num caseKg:={f1(P['box']['kg'])};\n  CONST num padT:={f1(P['pad']['t'])};\n  CONST bool topPad:={TB(P['pad'].get('top'))};\n  CONST num approachZ:={f1(c['appZ'])};\n"
        ltz = ",".join(f1(r["zt"]) for r in sp["rows"]) if sp["rows"] else "0"
        pbl = ",".join(TB(r["l"].get("pad")) for r in sp["rows"]) if sp["rows"] else "FALSE"
        t += f"  CONST num nLayers:={len(sp['rows'])};\n  CONST num nDrops:={len(rows)};\n  CONST num layerTopZ{{{NL}}}:=[{ltz}];\n  CONST bool padBelow{{{NL}}}:=[{pbl}];\n\n"
        body = ",\n".join(f"    [{r['layer']},{r['pick']},{r['drop']},{r['nPick']},{r['pickMask']},[{f1(r['x'])},{f1(r['y'])},{f1(r['z'])}],{f1(r['rz'])},{r['mask']},{f1(r['ax'])},{f1(r['ay'])},{TB(r['last'])},{TB(r['pad'])}]" for r in rows) if rows else "    [0,0,0,0,0,[0,0,0],0,0,0,0,FALSE,FALSE]"
        t += f"  CONST palDrop drops{{{N}}}:=[\n" + body + "];\n\n"
        tn, wo = js_str(c["tname"]), js_str(c["wobj"])
        t += (f"  ! Example use in the motion task ({tn}, {wo} are your own tool and workobject):\n  ! FOR i FROM 1 TO nDrops DO\n  !   IF drops{{i}}.padFirst PlacePad drops{{i}}.layer;\n  !   IF drops{{i}}.drop = 1 PickFromInfeed drops{{i}}.nPick, drops{{i}}.pickZones;\n  !   pPlace.trans := drops{{i}}.tcp;\n  !   pPlace.rot := OrientZYX(drops{{i}}.rz, 0, 180);\n"
              f"  !   MoveL Offs(pPlace, drops{{i}}.ax, drops{{i}}.ay, approachZ), vFast, z20, {tn}\\WObj:={wo};\n  !   MoveL Offs(pPlace, 0, 0, 10), vPlace, z5, {tn}\\WObj:={wo};\n  !   MoveL pPlace, v100, fine, {tn}\\WObj:={wo};\n  !   ReleaseZones drops{{i}}.dropZones;\n  !   MoveL Offs(pPlace, 0, 0, approachZ), vFast, z20, {tn}\\WObj:={wo};\n  ! ENDFOR\nENDMODULE\n")
        return t

    def gen_kuka(self):
        P = self.P
        rows, sp = self.build_drops()
        c = P["cell"]
        n = safe_name(c["prog"], 24)
        N = max(1, len(rows))
        t = f"&ACCESS RVP\nDEFDAT {n} PUBLIC\n" + "\n".join(self.header(";")) + "\n\n"
        t += "GLOBAL STRUC PL_DROP_T INT LAYER,PICK,DROP,NPICK,PICKZONES,DROPZONES,FRAME TCP,REAL AX,AY,BOOL LASTDROP,PADFIRST\n\n"
        t += f"DECL GLOBAL INT PL_NDROPS={len(rows)}\nDECL GLOBAL INT PL_NLAYERS={len(sp['rows'])}\nDECL GLOBAL REAL PL_APPZ={f1(c['appZ'])}\nDECL GLOBAL REAL PL_CASEH={f1(P['box']['H'])}\nDECL GLOBAL PL_DROP_T PL_DROPS[{N}]\n"
        for i, r in enumerate(rows):
            t += f"PL_DROPS[{i + 1}]={{LAYER {r['layer']},PICK {r['pick']},DROP {r['drop']},NPICK {r['nPick']},PICKZONES {r['pickMask']},DROPZONES {r['mask']},TCP {{X {f1(r['x'])},Y {f1(r['y'])},Z {f1(r['z'])},A {f1(r['rz'])},B 0.0,C 180.0}},AX {f1(r['ax'])},AY {f1(r['ay'])},LASTDROP {TB(r['last'])},PADFIRST {TB(r['pad'])}}}\n"
        t += f"\n; Use with BASE[{js_str(c['frame'])}] on the pallet corner and TOOL[{js_str(c['tool'])}] at the gripper centre.\nENDDAT\n"
        return t

    def gen_fanuc(self):
        P = self.P
        rows, _ = self.build_drops()
        c = P["cell"]
        n = safe_name(c["prog"], 8).upper()
        d = self._now_local()
        ds = f"{str(d.year)[2:]}-{d.month:02d}-{d.day:02d}"
        t = (f"/PROG  {n}\n/ATTR\nOWNER\t\t= MNEDITOR;\nCOMMENT\t\t= \"PalletLab\";\nPROG_SIZE\t= 0;\nCREATE\t\t= DATE {ds}  TIME 00:00:00;\nMODIFIED\t= DATE {ds}  TIME 00:00:00;\nFILE_NAME\t= ;\nVERSION\t\t= 0;\nLINE_COUNT\t= 0;\nMEMORY_SIZE\t= 0;\nPROTECT\t\t= READ_WRITE;\n"
             "TCD:  STACK_SIZE\t= 0,\n      TASK_PRIORITY\t= 50,\n      TIME_SLICE\t= 0,\n      BUSY_LAMP_OFF\t= 0,\n      ABORT_REQUEST\t= 0,\n      PAUSE_REQUEST\t= 0;\nDEFAULT_GROUP\t= 1,*,*,*,*;\nCONTROL_CODE\t= 00000000 00000000;\n/MN\n")
        mn = [f"!PalletLab data {len(rows)} drops ;", "!P[i] = drop i place pose ;", "!R[100+i] = drop zone mask ;"]
        for i, r in enumerate(rows):
            mn.append(f"R[{100 + i + 1}:D{i + 1} zones]={r['mask']} ;")
        for i, l in enumerate(mn):
            t += f"{str(i + 1).rjust(4)}:  {l}\n"
        t += "/POS\n"
        for i, r in enumerate(rows):
            t += (f"P[{i + 1}]{{\n   GP1:\n\tUF : {js_str(c['frame'])}, UT : {js_str(c['tool'])},\t\tCONFIG : 'N U T, 0, 0, 0',\n"
                  f"\tX = {f3(r['x']).rjust(10)}  mm,\tY = {f3(r['y']).rjust(10)}  mm,\tZ = {f3(r['z']).rjust(10)}  mm,\n"
                  f"\tW = {f3(180).rjust(10)} deg,\tP = {f3(0).rjust(10)} deg,\tR = {f3(r['rz']).rjust(10)} deg\n}};\n")
        t += "/END\n"
        return t

    def gen_ur(self):
        P = self.P
        rows, sp = self.build_drops()

        def A(fn):
            return "[" + ", ".join(js_str(fn(r)) for r in rows) + "]"

        t = "\n".join(self.header("#")) + "\n# Units in the lists are mm and degrees. pl_pose() converts to metres and a rotation vector.\n\n"
        t += f"global pl_n = {len(rows)}\nglobal pl_layers = {len(sp['rows'])}\nglobal pl_app_z = {f1(P['cell']['appZ'])}\n"
        cols = [["layer", lambda r: r["layer"]], ["pick", lambda r: r["pick"]], ["drop", lambda r: r["drop"]], ["n_pick", lambda r: r["nPick"]],
                ["pick_zones", lambda r: r["pickMask"]], ["x", lambda r: f1(r["x"])], ["y", lambda r: f1(r["y"])], ["z", lambda r: f1(r["z"])],
                ["rz", lambda r: f1(r["rz"])], ["drop_zones", lambda r: r["mask"]], ["ax", lambda r: f1(r["ax"])], ["ay", lambda r: f1(r["ay"])],
                ["last", lambda r: "True" if r["last"] else "False"], ["pad", lambda r: "True" if r["pad"] else "False"]]
        for k, fn in cols:
            t += f"global pl_{k} = {A(fn) if rows else '[0]'}\n"
        t += "\n# i counts from 0. pallet is a pose taught on the pallet corner.\ndef pl_pose(i, pallet, up_mm):\n  local rv = rpy2rotvec([d2r(180), 0, d2r(pl_rz[i])])\n  local local_pose = p[pl_x[i]/1000, pl_y[i]/1000, (pl_z[i] + up_mm)/1000, rv[0], rv[1], rv[2]]\n  return pose_trans(pallet, local_pose)\nend\n"
        return t

    def gen_siemens(self):
        P = self.P
        rows, sp = self.build_drops()
        n = safe_name(P["cell"]["prog"], 24)
        N = max(1, len(rows))
        t = "\n".join(self.header("//")) + "\n// For SIMATIC Robot Library or your own PLC-driven palletising logic.\n\n"
        t += f"TYPE \"{n}_Drop\"\nVERSION : 0.1\n   STRUCT\n      layer : Int;\n      pick : Int;\n      drop : Int;\n      nPick : Int;\n      pickZones : Word;\n      x : Real;\n      y : Real;\n      z : Real;\n      rz : Real;\n      dropZones : Word;\n      ax : Real;\n      ay : Real;\n      lastDrop : Bool;\n      padFirst : Bool;\n   END_STRUCT;\nEND_TYPE\n\n"
        t += f"DATA_BLOCK \"{n}_Data\"\n{{ S7_Optimized_Access := 'TRUE' }}\nVERSION : 0.1\nNON_RETAIN\n   VAR \n      nDrops : Int;\n      nLayers : Int;\n      approachZ : Real;\n      drops : Array[1..{N}] of \"{n}_Drop\";\n   END_VAR\n\nBEGIN\n   nDrops := {len(rows)};\n   nLayers := {len(sp['rows'])};\n   approachZ := {f1(P['cell']['appZ'])};\n"
        for i, r in enumerate(rows):
            k = f"   drops[{i + 1}]."
            kt = k.strip()
            t += (f"{k}layer := {r['layer']}; {kt}pick := {r['pick']}; {kt}drop := {r['drop']}; {kt}nPick := {r['nPick']}; {kt}pickZones := W#16#{_hex(r['pickMask'], 4)};\n"
                  f"{k}x := {f1(r['x'])}; {kt}y := {f1(r['y'])}; {kt}z := {f1(r['z'])}; {kt}rz := {f1(r['rz'])}; {kt}dropZones := W#16#{_hex(r['mask'], 4)};\n"
                  f"{k}ax := {f1(r['ax'])}; {kt}ay := {f1(r['ay'])}; {kt}lastDrop := {TB(r['last'])}; {kt}padFirst := {TB(r['pad'])};\n")
        t += "END_DATA_BLOCK\n"
        return t

    def gen_csv(self):
        rows, _ = self.build_drops()
        lines = [",".join([js_str(r["layer"]), js_str(r["pick"]), js_str(r["drop"]), js_str(r["nPick"]), js_str(r["pickMask"]), f1(r["x"]), f1(r["y"]), f1(r["z"]), f1(r["rz"]), js_str(r["mask"]), f1(r["ax"]), f1(r["ay"]), "1" if r["last"] else "0", "1" if r["pad"] else "0"]) for r in rows]
        return "layer,pick,drop,cases_in_pick,pick_zone_mask,x_mm,y_mm,z_mm,rz_deg,drop_zone_mask,approach_x_mm,approach_y_mm,last_drop,pad_first\n" + "\n".join(lines) + "\n"

    def _layers_json(self, sp):
        return [{"layer": r["i"] + 1, "pattern": r["p"]["name"] if r["p"] else UNDEF, "pad": r["l"].get("pad", UNDEF), "topZ": r["zt"], "cases": r["n"]} for r in sp["rows"]]

    def gen_json(self):
        P = self.P
        rows, sp = self.build_drops()
        vac = P["gripper"].get("type") == "vacuum"
        doc = {"generator": "PalletLab by Fibre King", "project": P["name"], "case": P["box"], "pallet": P["pallet"], "pad": P["pad"],
               "gripper": {"name": P["gripper"].get("name", UNDEF), "type": P["gripper"].get("type", UNDEF), "cupD": P["gripper"].get("cupD", UNDEF) if vac else UNDEF,
                           "zones": [{"x": z["x"], "y": z["y"], "rot": z["rot"], "w": z["w"], "h": z["h"], "cups": self.zone_cups(z) if vac else UNDEF} for z in self.zones()]},
               "layers": self._layers_json(sp), "drops": rows}
        return js_json(doc, 1)

    # ----------------------------------------------------------------- mechanical machines
    def mech_data(self):
        sp = self.stack_plan()
        used = {l["pat"] for l in self.P["layers"]}
        pats = [p for p in self.P["patterns"] if p["id"] in used]
        return sp, pats

    def _places(self, r):
        out = []
        if r["p"]:
            bm = {}
            for b in r["p"]["boxes"]:
                bm.setdefault(b["id"], b)
            for g in self.effective_groups(r["p"]):
                for bid in g["boxIds"]:
                    b = bm.get(bid)
                    if b:
                        out.append(b)
        return out

    def gen_mechS7(self):
        P = self.P
        sp, pats = self.mech_data()
        no = or_num(P["recipe"].get("no"), 1)
        n = safe_name(P["cell"]["prog"], 24)
        H = "\n".join(self.header("//")) + f"\n// Recipe {js_str(no)}: {js_str(P['name'])}\n// Machine: {EQ[P['equip']]['t']}\n"
        NL = max(1, len(sp["rows"]))
        if self.is_conv():
            R = [self.rows_of(p) or [] for p in pats]
            MR = max([1] + [len(r) for r in R])
            t = H + "\nTYPE \"PL_Row\"\nVERSION : 0.1\n   STRUCT\n      nCases : Int;     // cases in the row\n      turnMask : DWord; // bit n = case n+1 turned 90 deg at the lift-and-turn station\n      align : Int;      // 0 left, 1 centre, 2 right, 3 set by xStart\n      xStart : Real;    // mm, left end of the row in the pallet frame\n      yFront : Real;    // mm, front edge of the row\n      depth : Real;     // mm\n   END_STRUCT;\nEND_TYPE\n\n"
            t += f"DATA_BLOCK \"{n}_R{js_str(no)}\"\n{{ S7_Optimized_Access := 'TRUE' }}\nVERSION : 0.1\nNON_RETAIN\n   STRUCT\n      recipeNo : Int;\n      caseL : Real;\n      caseW : Real;\n      caseH : Real;\n      caseKg : Real;\n      palletL : Real;\n      palletW : Real;\n      nLayers : Int;\n      layerPattern : Array[1..{NL}] of Int;\n      padBelow : Array[1..{NL}] of Bool;\n      topPad : Bool;\n      nPatterns : Int;\n      nRows : Array[1..{max(1, len(pats))}] of Int;\n      rows : Array[1..{max(1, len(pats))}, 1..{MR}] of \"PL_Row\";\n   END_STRUCT;\n\nBEGIN\n"
            t += f"   recipeNo := {js_str(no)};\n   caseL := {f1(P['box']['L'])};\n   caseW := {f1(P['box']['W'])};\n   caseH := {f1(P['box']['H'])};\n   caseKg := {f1(P['box']['kg'])};\n   palletL := {f1(P['pallet']['L'])};\n   palletW := {f1(P['pallet']['W'])};\n   nLayers := {len(sp['rows'])};\n"
            for r in sp["rows"]:
                idx = next((i for i, p in enumerate(pats) if p is r["p"]), -1)
                t += f"   layerPattern[{r['i'] + 1}] := {max(1, idx + 1)};\n   padBelow[{r['i'] + 1}] := {TB(r['l'].get('pad'))};\n"
            t += f"   topPad := {TB(P['pad'].get('top'))};\n   nPatterns := {len(pats)};\n"
            al = {"l": 0, "c": 1, "r": 2, "x": 3}
            for pi, p in enumerate(pats):
                rows = R[pi]
                t += f"   // pattern {js_str(p['name'])}\n   nRows[{pi + 1}] := {len(rows)};\n"
                for ri, r in enumerate(rows):
                    m = 0
                    for i, v in enumerate(r["c"]):
                        m |= _shl(i) if v else 0
                    m &= 0xFFFFFFFF
                    k = f"rows[{pi + 1},{ri + 1}]"
                    t += (f"   {k}.nCases := {len(r['items'])};\n   {k}.turnMask := 16#{format(m, 'X').rjust(8, '0')};\n   {k}.align := {al.get(r['al'])};\n"
                          f"   {k}.xStart := {f1(r['x0'])};\n   {k}.yFront := {f1(r['y0'])};\n   {k}.depth := {f1(r['depth'])};\n")
            return t + "END_DATA_BLOCK\n"
        places = []
        for r in sp["rows"]:
            for b in self._places(r):
                places.append({"l": r["i"] + 1, "x": b["x"], "y": b["y"], "z": r["zt"], "rz": 90 if _turned(b) else 0})
        N = max(1, len(places))
        t = H + "\nTYPE \"PL_Place\"\nVERSION : 0.1\n   STRUCT\n      layer : Int;\n      x : Real;   // mm, case centre, pallet frame\n      y : Real;\n      z : Real;   // mm, top of the placed case above the pallet deck\n      rz : Real;  // deg, head turn\n   END_STRUCT;\nEND_TYPE\n\n"
        t += f"DATA_BLOCK \"{n}_R{js_str(no)}\"\n{{ S7_Optimized_Access := 'TRUE' }}\nVERSION : 0.1\nNON_RETAIN\n   STRUCT\n      recipeNo : Int;\n      caseL : Real;\n      caseW : Real;\n      caseH : Real;\n      nLayers : Int;\n      padBelow : Array[1..{NL}] of Bool;\n      topPad : Bool;\n      nPlaces : Int;\n      approachZ : Real;\n      place : Array[1..{N}] of \"PL_Place\";\n   END_STRUCT;\n\nBEGIN\n   recipeNo := {js_str(no)};\n   caseL := {f1(P['box']['L'])};\n   caseW := {f1(P['box']['W'])};\n   caseH := {f1(P['box']['H'])};\n   nLayers := {len(sp['rows'])};\n"
        for r in sp["rows"]:
            t += f"   padBelow[{r['i'] + 1}] := {TB(r['l'].get('pad'))};\n"
        t += f"   topPad := {TB(P['pad'].get('top'))};\n   nPlaces := {len(places)};\n   approachZ := {f1(P['mech']['cmp']['appZ'])};\n"
        for i, q in enumerate(places):
            t += f"   place[{i + 1}].layer := {q['l']};\n   place[{i + 1}].x := {f1(q['x'])};\n   place[{i + 1}].y := {f1(q['y'])};\n   place[{i + 1}].z := {f1(q['z'])};\n   place[{i + 1}].rz := {f1(q['rz'])};\n"
        return t + "END_DATA_BLOCK\n"

    def gen_mechCSV(self):
        P = self.P
        sp, _ = self.mech_data()
        name = re.sub(r"[\r\n,]", " ", js_str(P["name"]))
        t = f"# PalletLab by Fibre King · recipe {js_str(or_num(P['recipe'].get('no'), 1))} · {name} · {EQ[P['equip']]['t']}\n"
        if self.is_conv():
            t += "layer,pattern,pad_below,row,case,turned,x_mm,y_mm,top_z_mm\n"
            for r in sp["rows"]:
                rows = (self.rows_of(r["p"]) or []) if r["p"] else []
                for ri, rw in enumerate(rows):
                    for ci, it in enumerate(rw["items"]):
                        b = it["b"]
                        t += f"{r['i'] + 1},{js_str(r['p']['name'])},{1 if r['l'].get('pad') else 0},{ri + 1},{ci + 1},{1 if _turned(b) else 0},{f1(b['x'])},{f1(b['y'])},{f1(r['zt'])}\n"
            return t
        t += "layer,place,pad_below,x_mm,y_mm,z_mm,rz_deg\n"
        for r in sp["rows"]:
            for i, b in enumerate(self._places(r)):
                t += f"{r['i'] + 1},{i + 1},{1 if r['l'].get('pad') else 0},{f1(b['x'])},{f1(b['y'])},{f1(r['zt'])},{90 if _turned(b) else 0}\n"
        return t

    def gen_mechJSON(self):
        P = self.P
        sp = self.stack_plan()
        pats = []
        for p in P["patterns"]:
            if self.is_conv():
                pats.append({"name": p["name"], "rows": [{"cases": len(r["items"]), "turned": r["c"], "align": r["al"], "xStart": r["x0"], "yFront": r["y0"], "depth": r["depth"]} for r in (self.rows_of(p) or [])]})
            else:
                bm = {}
                for b in p["boxes"]:
                    bm.setdefault(b["id"], b)
                places = []
                for g in self.effective_groups(p):
                    for bid in g["boxIds"]:
                        b = bm.get(bid)
                        if b:
                            places.append({"x": b["x"], "y": b["y"], "rz": 90 if _turned(b) else 0})
                pats.append({"name": p["name"], "places": places})
        doc = {"generator": "PalletLab by Fibre King", "recipe": {"name": P["name"], **P["recipe"]},
               "equipment": {"type": P["equip"], "name": EQ[P["equip"]]["t"], "settings": P["mech"].get(P["equip"], UNDEF)},
               "case": P["box"], "pallet": P["pallet"], "pad": P["pad"], "layers": self._layers_json(sp), "patterns": pats}
        return js_json(doc, 1)

    # ----------------------------------------------------------------- entry point
    def cur_code(self, target: str | None = None):
        tgt = target or self.P.get("target")
        if tgt not in GEN_META:
            tgt = "abb"
        meta = GEN_META[tgt]
        error = None
        try:
            text = getattr(self, "gen_" + tgt)()
        except ValueError as ex:
            error, text = str(ex), f"File not made: {ex}\n"
        if meta["ext"] != "json":
            text = ascii_only(text)
        return {"target": tgt, "error": error, "name": meta["name"], "sub": meta["sub"], "ext": meta["ext"], "how": meta["how"],
                "text": text, "file": safe_name(self.P["cell"]["prog"], 28) + "." + meta["ext"]}
