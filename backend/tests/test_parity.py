"""The Python engine must give the same answers as the original browser app.

tools/parity/run_cases.js builds a set of projects with the ORIGINAL JavaScript engine
(legacy/PalletLab.html, run in Node) and records what it computes. Each case is fed to the
Python engine and compared: checks and messages, layouts, picks and drops, stacking,
gravity check, cycle time, simulation timeline and every generated machine file.
"""
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app.engine import Engine
from app.engine.derive import derive

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is needed to run the original engine")


@pytest.fixture(scope="module")
def cases():
    out = subprocess.run(["node", str(ROOT / "tools/parity/run_cases.js")], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def close(a, b, path="", tol=1e-6):
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None or isinstance(a, str) or isinstance(b, str):
        assert a == b, f"{path}: {a!r} != {b!r}"
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        assert math.isclose(a, b, rel_tol=tol, abs_tol=tol), f"{path}: {a} != {b}"
    elif isinstance(a, dict) and isinstance(b, dict):
        ka = {k for k, v in a.items() if v is not None}
        kb = {k for k, v in b.items() if v is not None}
        assert ka == kb, f"{path}: keys {sorted(ka ^ kb)} differ"
        for k in ka:
            close(a[k], b[k], f"{path}.{k}", tol)
    elif isinstance(a, list) and isinstance(b, list):
        assert len(a) == len(b), f"{path}: length {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            close(x, y, f"{path}[{i}]", tol)
    else:
        raise AssertionError(f"{path}: {type(a)} vs {type(b)}")


def norm_code(t):
    t = re.sub(r"generated \d{4}-\d\d-\d\d \d\d:\d\d", "generated X", t)
    return re.sub(r"DATE \d\d-\d\d-\d\d", "DATE X", t)


NAMES = ["seed", "north_pads_all", "tray_eur", "grid4", "robot1", "conv", "conv_csv", "cmp", "cmp_s7", "norot_column",
         "overhang_falls", "clamp_east_far", "manual_cups", "seq_groups", "json_out", "csv_out", "pinwheel", "half_pallet_3zone"]


@pytest.mark.parametrize("name", NAMES)
def test_case(cases, name):
    J = cases[name]
    e = Engine(json.loads(json.dumps(J["project"])))
    D = derive(e)
    A = D["analysis"]
    assert [s["k"] for s in D["steps"]] == J["steps"]
    close([{k: c[k] for k in ("name", "items", "best")} for c in D["cands"]], [{k: c[k] for k in ("name", "items", "best")} for c in J["cands"]], "cands")
    close(A["list"], J["list"], "issues")
    close(A["est"], J["est"], "est")
    close({k: A["sp"][k] for k in ("stackH", "totalH", "kg", "boxes", "pads")}, {k: J["sp"][k] for k in ("stackH", "totalH", "kg", "boxes", "pads")}, "sp")
    close([{k: r[k] for k in ("i", "zb", "zt", "n")} for r in A["sp"]["rows"]], J["sp"]["rows"], "sp.rows")
    close(A["boxIss"], J["boxIss"], "boxIss")
    close([{k: f[k] for k in ("kind", "axis", "dir", "pivot", "ground", "land")} for f in D["physics"]["falls"]],
          [{k: f.get(k) for k in ("kind", "axis", "dir", "pivot", "ground", "land")} for f in J["falls"]], "falls")
    close(D["cupIssues"], J["cupIssues"], "cupIssues")
    for pid, jp in J["patterns"].items():
        pp = D["patterns"][pid]
        close(pp["lab"], jp["lab"], f"{pid}.lab")
        close([{"id": g["id"], "boxIds": g["boxIds"], "flip": g["flip"], "drops": g["plan"]["drops"], "warn": g["plan"]["warn"]} for g in pp["groups"]], jp["groups"], f"{pid}.groups")
        if jp["rows"] is not None:
            close([{k: r[k] for k in ("y0", "y1", "x0", "x1", "al", "c")} for r in pp["rows"]], jp["rows"], f"{pid}.rows")
    if "ms" in J:
        close({"T": D["msSummary"]["T"], "lay": D["msSummary"]["lay"]}, {"T": J["ms"]["T"], "lay": J["ms"]["lay"]}, "ms")
    else:
        S = e.get_sim()
        close(S["T"], J["sim"]["T"], "sim.T")
        assert S["picks"] == J["sim"]["picks"] and S["unreach"] == J["sim"]["unreach"] and len(S["segs"]) == J["sim"]["nsegs"]
        close(S["segs"][:40], J["sim"]["segs"], "sim.segs")
        close([{**c, "b": c["b"]["id"], "release": None if c["release"] == math.inf else c["release"]} for c in S["cases"][:20]], J["sim"]["cases"], "sim.cases")
        close(S["pads"], J["sim"]["pads"], "sim.pads")
        close(S["conv"], J["sim"]["conv"], "sim.conv")
    for t, jc in J["code"].items():
        c = e.cur_code(t)
        assert c["file"] == jc["file"]
        a, b = norm_code(c["text"]).splitlines(), norm_code(jc["text"]).splitlines()
        for i, (x, y) in enumerate(zip(a, b)):
            assert x == y, f"{t} line {i + 1}:\n  py: {x}\n  js: {y}"
        assert len(a) == len(b), f"{t}: {len(a)} lines vs {len(b)}"


def _shape(P):
    """A project with generated ids replaced by positions, so two runs can be compared."""
    pats = P["patterns"]
    pidx = {p["id"]: i for i, p in enumerate(pats)}
    out = {k: v for k, v in P.items() if k not in ("patterns", "layers")}
    # migrate_gripper (run on every load, as the original does after undo/open) adds nx/ny = 0 to zones.
    out["cell"] = {k: v for k, v in P["cell"].items() if not k.startswith("rw")}  # Rockwell settings are new
    out["gripper"] = {**P["gripper"], "zones": [{k: v for k, v in z.items() if not (k in ("nx", "ny") and not v)} for z in P["gripper"]["zones"]]}
    out["layers"] = [{"pat": pidx.get(l["pat"]), "pad": bool(l.get("pad"))} for l in P["layers"]]
    out["patterns"] = []
    for p in pats:
        bm = {b["id"]: (b["x"], b["y"], b["rot"]) for b in p["boxes"]}
        out["patterns"].append({"name": p["name"], "boxes": sorted(bm.values()),
                                "groups": [{"boxes": [bm.get(i) for i in g["boxIds"]], "mode": g.get("mode"), "flip": bool(g.get("flip"))} for g in p["groups"]]})
    return json.loads(json.dumps(out))


@pytest.fixture(scope="module")
def action_cases():
    out = subprocess.run(["node", str(ROOT / "tools/parity/run_actions.js")], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


@pytest.mark.parametrize("idx", range(14))
def test_action(action_cases, idx):
    J = action_cases[idx]
    e = Engine(json.loads(json.dumps(J["before"])))
    if J["name"] == "layer_fill":
        e.P["pad"]["rule"] = "everyN"
    e.act(J["name"], J["args"])
    close(_shape(e.P), _shape(J["after"]), J["name"])
