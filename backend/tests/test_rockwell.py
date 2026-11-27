"""Rockwell L5X recipe: valid XML, offsets from the pallet centre, Z includes the stack height."""
import xml.etree.ElementTree as ET

from app.engine import Engine
from app.engine.model import default_project


def make(**cell):
    e = Engine(default_project())
    e.act("new_project")
    e.P["cell"].update(cell)
    e.P["recipe"]["no"] = 7
    return e


def drops_of(root):
    tag = root.find(".//Tags/Tag")
    arr = tag.find(".//ArrayMember[@Name='Drops']")
    return tag, [{m.get("Name"): float(m.get("Value")) for m in el.iter("DataValueMember")} for el in arr]


def test_l5x_valid_and_matches_drawing():
    e = make()
    code = e.cur_code("rockwell")
    assert code["file"] == "PL_PROG.L5X" and code["error"] is None
    root = ET.fromstring(code["text"].split("\n", 1)[1])  # skip the XML declaration line for ElementTree
    assert root.get("TargetType") == "Rung"
    assert [d.get("Name") for d in root.find(".//DataTypes")] == ["PL_Drop", "PL_Layer", "PL_Recipe"]
    tag, drops = drops_of(root)
    assert tag.get("Name") == "PL_Recipe_7" and len(drops) == 200
    rows, sp = e.build_drops()
    L, W = e.P["pallet"]["L"], e.P["pallet"]["W"]
    head = {m.get("Name"): float(m.get("Value")) for m in tag.find(".//Structure").findall("DataValueMember")}
    assert head["NumDrops"] == len(rows) and head["RefX"] == L / 2 and head["RefY"] == W / 2 and head["RefZ"] == 0
    for r, d in zip(rows, drops):
        assert abs(d["PlaceX"] - (r["x"] - L / 2)) < 0.06 and abs(d["PlaceY"] - (r["y"] - W / 2)) < 0.06
        assert abs(d["PlaceZ"] - r["z"]) < 0.06  # top of the placed case above the deck: includes the stack
        assert d["PlaceOrient"] in (0, 90, 180, 270) and d["Station"] == 1
        assert abs(d["ApproachZ"] - (d["PlaceZ"] + e.P["cell"]["appZ"])) < 0.11
    assert all(v == 0 for v in drops[len(rows)].values())  # unused slots are zero


def test_settings_and_limits():
    e = make(rwTag="Line 3 recipe!", rwRefX=10, rwStack=False, rwMax=5)
    c = e.cur_code("rockwell")
    assert c["error"] and "Drops the PLC holds" in c["error"]
    e.P["cell"]["rwMax"] = 400
    root = ET.fromstring(e.cur_code("rockwell")["text"].split("\n", 1)[1])
    tag, drops = drops_of(root)
    assert tag.get("Name") == "Line_3_recipe"
    rows, sp = e.build_drops()
    r = rows[-1]
    zb = sp["rows"][r["layer"] - 1]["zb"]
    assert abs(drops[len(rows) - 1]["PlaceZ"] - (r["z"] - zb)) < 0.06  # Z from the bottom of the layer
    assert abs(drops[0]["PlaceX"] - (rows[0]["x"] - e.P["pallet"]["L"] / 2 - 10)) < 0.06
