"""Rockwell (Studio 5000) recipe for a robot that the PLC feeds one drop at a time.

Made for robot programs like the NIRAS Wodonga ABB MainModule, where before each pick and place
the PLC sends the robot: place station, pick / place orientation (0, 90, 180, 270), place X/Y/Z and
approach X/Y/Z as offsets from the station's taught place point, and pick offsets.

The file is an L5X rung import. Importing it into a routine (right-click the routine,
Import Rungs) brings in the data types PL_Drop, PL_Layer and PL_Recipe and one recipe tag
filled with every drop. The rung itself is a NOP that only references the tag.
"""
from __future__ import annotations

import math
import re
from xml.sax.saxutils import escape

from .jsnum import js_round, or_num, plus

DROP_MEMBERS = [
    ("Layer", "DINT", "Layer number, 1 = bottom"),
    ("Pick", "DINT", "Pick number within the layer, 1 = first"),
    ("Drop", "DINT", "Drop number within the pick (multi-drop), 1 = first"),
    ("CasesInPick", "DINT", "Cases held on the gripper for this pick"),
    ("Station", "DINT", "Place station for giPlaceStation: 1 = pallet"),
    ("PickOrient", "DINT", "Tool turn at pick for giPickOrientation: 0, 90, 180, 270"),
    ("PlaceOrient", "DINT", "Tool turn at place for giPlaceOrientation: 0, 90, 180, 270"),
    ("PickX", "REAL", "aiXPickPos, mm"),
    ("PickY", "REAL", "aiYPickPos, mm"),
    ("PickZ", "REAL", "aiZPickPos, mm lift after picking"),
    ("PlaceX", "REAL", "aiXplacePos, mm from the pallet centre"),
    ("PlaceY", "REAL", "aiYplacePos, mm from the pallet centre"),
    ("PlaceZ", "REAL", "aiZplacePos, mm above the pallet deck (top of the placed case)"),
    ("ApproachX", "REAL", "aiApproachX, mm from the pallet centre"),
    ("ApproachY", "REAL", "aiApproachY, mm from the pallet centre"),
    ("ApproachZ", "REAL", "aiApproachZ, mm above the pallet deck"),
    ("PickZones", "DINT", "Gripper zones that pick, bit 0 = zone 1"),
    ("DropZones", "DINT", "Gripper zones that release on this drop, bit 0 = zone 1"),
    ("LastDrop", "DINT", "1 = last drop of this pick"),
    ("PadFirst", "DINT", "1 = place a slip sheet before this drop"),
]
LAYER_MEMBERS = [
    ("PadBelow", "DINT", "1 = slip sheet under this layer"),
    ("PadTopZ", "REAL", "mm above the pallet deck, top of the slip sheet under this layer"),
    ("BaseZ", "REAL", "mm above the pallet deck, bottom of the cases in this layer"),
    ("TopZ", "REAL", "mm above the pallet deck, top of the cases in this layer"),
    ("Cases", "DINT", "Cases in this layer"),
]


def tag_name(s: str, fallback: str) -> str:
    """Rockwell tag rules: letters, digits, single underscores, starts with a letter, 40 characters max."""
    s = re.sub(r"[^A-Za-z0-9_]", "_", s or "")
    s = re.sub(r"_+", "_", s).strip("_")
    if not s or not s[0].isalpha():
        s = (fallback + "_" + s).strip("_")
    return s[:40].rstrip("_") or fallback


def _real(v) -> str:
    v = float(v)
    if not math.isfinite(v):
        v = 0.0
    v = js_round(v * 10) / 10
    return repr(v) if v != 0 else "0.0"


def turn90(a: float) -> int:
    return int(js_round(a / 90) * 90) % 360


class RockwellMixin:
    def rockwell_ref(self):
        """The point the offsets are measured from: pallet centre at deck height, shifted by rwRef*."""
        c, PL = self.P["cell"], self.P["pallet"]
        return PL["L"] / 2 + plus(c.get("rwRefX", 0)), PL["W"] / 2 + plus(c.get("rwRefY", 0)), plus(c.get("rwRefZ", 0))

    def rockwell_table(self):
        """The recipe as plain data (also used by tests)."""
        P = self.P
        c = P["cell"]
        rows, sp = self.build_drops()
        refX, refY, refZ = self.rockwell_ref()
        stack = c.get("rwStack", True) is not False
        off = plus(c.get("rwTurn", 0))
        app_z = plus(c.get("appZ", 150))
        pick_turn = turn90((90 if c.get("inDir") == "y" else 0) + off)
        warn = []
        drops = []
        for r in rows:
            zb = sp["rows"][r["layer"] - 1]["zb"]
            z = r["z"] if stack else r["z"] - zb
            a = r["rz"] + off
            t = turn90(a)
            if abs(((a - t) + 180) % 360 - 180) > 1:
                warn.append(f"Layer {r['layer']} pick {r['pick']} turns {a:.0f}°, rounded to {t}°")
            px, py, pz = r["x"] - refX, r["y"] - refY, z - refZ
            drops.append({"Layer": r["layer"], "Pick": r["pick"], "Drop": r["drop"], "CasesInPick": r["nPick"], "Station": 1,
                          "PickOrient": pick_turn, "PlaceOrient": t, "PickX": 0.0, "PickY": 0.0, "PickZ": max(100.0, app_z),
                          "PlaceX": px, "PlaceY": py, "PlaceZ": pz, "ApproachX": px + r["ax"], "ApproachY": py + r["ay"], "ApproachZ": pz + app_z,
                          "PickZones": r["pickMask"], "DropZones": r["mask"], "LastDrop": int(r["last"]), "PadFirst": int(r["pad"])})
        layers = [{"PadBelow": int(bool(row["l"].get("pad"))), "PadTopZ": row["zb"] if row["l"].get("pad") else 0.0, "BaseZ": row["zb"], "TopZ": row["zt"], "Cases": row["n"]}
                  for row in sp["rows"]]
        return drops, layers, sp, warn

    def gen_rockwell(self):
        P = self.P
        c = P["cell"]
        no = int(or_num(P["recipe"].get("no"), 1))
        tag = tag_name(c.get("rwTag") or f"PL_Recipe_{no}", "PL_Recipe")
        max_d = max(1, int(or_num(c.get("rwMax"), 200)))
        drops, layers, sp, warn = self.rockwell_table()
        if len(drops) > max_d:
            raise ValueError(f"This recipe has {len(drops)} drops, more than the {max_d} the PLC array holds. Raise 'Drops the PLC holds'.")
        max_l = max(1, min(100, max(len(layers), 50)))
        d = self._now_utc()

        def members(ms):
            return "\n".join(f'<Member Name="{n}" DataType="{t}" Dimension="0" Radix="{"Float" if t == "REAL" else "Decimal"}" Hidden="false" ExternalAccess="Read/Write">\n'
                             f'<Description>\n<![CDATA[{dsc}]]>\n</Description>\n</Member>' for n, t, dsc in ms)

        def value(n, t, v):
            return f'<DataValueMember Name="{n}" DataType="{t}" Radix="{"Float" if t == "REAL" else "Decimal"}" Value="{_real(v) if t == "REAL" else int(v)}"/>'

        def struct(dt, ms, vals):
            return f'<Structure DataType="{dt}">\n' + "\n".join(value(n, t, vals.get(n, 0)) for n, t, _ in ms) + "\n</Structure>"

        def array(name, dt, ms, items, size):
            els = [f'<Element Index="[{i}]">\n{struct(dt, ms, items[i] if i < len(items) else {})}\n</Element>' for i in range(size)]
            return f'<ArrayMember Name="{name}" DataType="{dt}" Dimensions="{size}" Radix="NullType">\n' + "\n".join(els) + "\n</ArrayMember>"

        head = [("Valid", "DINT", "1 = recipe loaded"), ("RecipeNo", "DINT", "Recipe number"), ("NumDrops", "DINT", "Drops in use, from Drops[0]"),
                ("NumLayers", "DINT", "Layers in use, from Layers[0]"), ("TopSheet", "DINT", "1 = slip sheet on top of the finished load"),
                ("CaseL", "REAL", "Case length, mm"), ("CaseW", "REAL", "Case width, mm"), ("CaseH", "REAL", "Case height, mm"), ("CaseKg", "REAL", "Case weight, kg"),
                ("PalletL", "REAL", "Pallet length, mm"), ("PalletW", "REAL", "Pallet width, mm"), ("PalletH", "REAL", "Pallet height, mm"),
                ("PadT", "REAL", "Slip sheet thickness, mm"), ("RefX", "REAL", "Offsets are measured from this X in the pallet frame (pallet centre), mm"),
                ("RefY", "REAL", "Offsets are measured from this Y in the pallet frame (pallet centre), mm"), ("RefZ", "REAL", "Offsets are measured from this Z above the pallet deck, mm")]
        B, PL = P["box"], P["pallet"]
        ref = self.rockwell_ref()
        hv = {"Valid": 1, "RecipeNo": no, "NumDrops": len(drops), "NumLayers": len(layers), "TopSheet": int(bool(P["pad"].get("top"))),
              "CaseL": B["L"], "CaseW": B["W"], "CaseH": B["H"], "CaseKg": B["kg"], "PalletL": PL["L"], "PalletW": PL["W"], "PalletH": PL["H"],
              "PadT": P["pad"]["t"], "RefX": ref[0], "RefY": ref[1], "RefZ": ref[2]}
        recipe_members = members(head) + "\n" + \
            f'<Member Name="Layers" DataType="PL_Layer" Dimension="{max_l}" Radix="NullType" Hidden="false" ExternalAccess="Read/Write">\n<Description>\n<![CDATA[Layer data, index 0 = bottom layer]]>\n</Description>\n</Member>\n' + \
            f'<Member Name="Drops" DataType="PL_Drop" Dimension="{max_d}" Radix="NullType" Hidden="false" ExternalAccess="Read/Write">\n<Description>\n<![CDATA[Drop data in robot order, index 0 = first]]>\n</Description>\n</Member>'
        desc = escape(f"PalletLab recipe {no}: {P['name']} - case {B['L']} x {B['W']} x {B['H']} mm - {len(layers)} layers, {len(drops)} drops")
        notes = "; ".join(warn[:5])
        data = (f'<Structure DataType="PL_Recipe">\n' + "\n".join(value(n, t, hv[n]) for n, t, _ in head) + "\n"
                + array("Layers", "PL_Layer", LAYER_MEMBERS, layers, max_l) + "\n" + array("Drops", "PL_Drop", DROP_MEMBERS, drops, max_d) + "\n</Structure>")
        return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<RSLogix5000Content SchemaRevision="1.0" SoftwareRevision="32.00" TargetType="Rung" TargetCount="1" ContainsContext="true" ExportDate="{d.strftime("%a %b %d %H:%M:%S %Y")}" ExportOptions="References NoRawData L5KData DecoratedData Context Dependencies ForceProtectedEncoding AllProjDocTrans">
<Controller Use="Context" Name="PalletLab">
<DataTypes Use="Context">
<DataType Name="PL_Drop" Family="NoFamily" Class="User">
<Description>
<![CDATA[PalletLab: one robot drop, fed to the robot by the PLC]]>
</Description>
<Members>
{members(DROP_MEMBERS)}
</Members>
</DataType>
<DataType Name="PL_Layer" Family="NoFamily" Class="User">
<Description>
<![CDATA[PalletLab: one layer of the pallet]]>
</Description>
<Members>
{members(LAYER_MEMBERS)}
</Members>
</DataType>
<DataType Name="PL_Recipe" Family="NoFamily" Class="User">
<Description>
<![CDATA[PalletLab: a full pallet recipe]]>
</Description>
<Members>
{recipe_members}
</Members>
</DataType>
</DataTypes>
<Tags Use="Context">
<Tag Name="{tag}" TagType="Base" DataType="PL_Recipe" Constant="false" ExternalAccess="Read/Write">
<Description>
<![CDATA[{desc}{(" - check: " + escape(notes)) if notes else ""}]]>
</Description>
<Data Format="Decorated">
{data}
</Data>
</Tag>
</Tags>
<Programs Use="Context">
<Program Use="Context" Name="MainProgram">
<Routines Use="Context">
<Routine Use="Context" Name="PalletLab" Type="RLL">
<RLLContent Use="Context">
<Rung Use="Target" Number="0" Type="N">
<Comment>
<![CDATA[PalletLab by Fibre King, generated {d.strftime("%Y-%m-%d %H:%M")} UTC. Recipe {no} ({desc}). Offsets are measured from the pallet centre (X {_real(hv["RefX"])}, Y {_real(hv["RefY"])} mm in the pallet frame, Z {_real(hv["RefZ"])} mm above the deck); Z {"includes" if c.get("rwStack", True) is not False else "excludes"} the stack height. This rung only brings the recipe tag into the project and can be deleted after import.]]>
</Comment>
<Text>
<![CDATA[XIC({tag}.Valid)NOP();]]>
</Text>
</Rung>
</RLLContent>
</Routine>
</Routines>
</Program>
</Programs>
</Controller>
</RSLogix5000Content>
'''
