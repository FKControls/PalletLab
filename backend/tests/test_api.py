"""API: logins and roles, projects with versions, library, machine files, engine endpoints."""
import json

ADMIN = ("admin@example.com", "first-admin-pass")


def login(c, email, pw):
    return c.post("/api/auth/login", json={"email": email, "password": pw})


def test_needs_login_and_header(client):
    client.cookies.clear()
    assert client.get("/api/projects").status_code == 401
    r = client.post("/api/auth/login", json={"email": "x", "password": "y"}, headers={"X-PalletLab": ""})
    assert r.status_code == 403


def test_admin_first_login_must_change_password(client):
    client.cookies.clear()
    assert login(client, "admin@example.com", "wrong").status_code == 401
    r = login(client, *ADMIN)
    assert r.status_code == 200 and r.json()["mustChangePassword"] and r.json()["role"] == "admin"
    assert client.get("/api/projects").status_code == 403
    assert client.post("/api/auth/password", json={"current": ADMIN[1], "new": "short"}).status_code == 400
    r = client.post("/api/auth/password", json={"current": ADMIN[1], "new": "a-much-better-pass"})
    assert r.status_code == 200 and not r.json()["mustChangePassword"]
    assert client.get("/api/projects").status_code == 200


def test_user_admin_and_roles(client):
    client.cookies.clear()
    login(client, "admin@example.com", "a-much-better-pass")
    r = client.post("/api/users", json={"email": "Eng@Example.com", "name": "Eng", "role": "engineer", "password": "temp-pass-123"})
    assert r.status_code == 201, r.text
    assert client.post("/api/users", json={"email": "eng@example.com", "role": "engineer", "password": "temp-pass-123"}).status_code == 409
    v = client.post("/api/users", json={"email": "viewer@example.com", "role": "viewer", "password": "temp-pass-123"}).json()
    me = client.get("/api/auth/me").json()
    assert client.patch(f"/api/users/{me['id']}", json={"role": "engineer"}).status_code == 400  # main admin protected
    # viewer can look but not save
    client.cookies.clear()
    login(client, "viewer@example.com", "temp-pass-123")
    client.post("/api/auth/password", json={"current": "temp-pass-123", "new": "viewer-pass-123"})
    assert client.get("/api/users").status_code == 403
    new = client.post("/api/engine/new", json={}).json()
    assert client.post("/api/projects", json={"project": new["project"]}).status_code == 403
    # disabling logs the user out
    client.cookies.clear()
    login(client, "admin@example.com", "a-much-better-pass")
    assert client.patch(f"/api/users/{v['id']}", json={"active": False}).status_code == 200
    client.cookies.clear()
    assert login(client, "viewer@example.com", "viewer-pass-123").status_code == 401


def _engineer(client):
    client.cookies.clear()
    r = login(client, "eng@example.com", "temp-pass-123")
    if r.status_code == 200 and r.json()["mustChangePassword"]:
        client.post("/api/auth/password", json={"current": "temp-pass-123", "new": "engineer-pass-1"})
    else:
        login(client, "eng@example.com", "engineer-pass-1")


def test_engine_round_trip(client):
    _engineer(client)
    r = client.post("/api/engine/new", json={"include": ["sim", "code"]})
    assert r.status_code == 200
    d = r.json()
    P, D = d["project"], d["derived"]
    assert P["name"] == "New pallet program" and D["analysis"]["sp"]["boxes"] == 54
    assert D["code"]["text"].startswith("MODULE PL_PROG") and D["sim"]["segs"]
    r = client.post("/api/engine/action", json={"project": P, "ui": {"layer": 0}, "action": "set_equip", "args": {"equip": "conv"}, "include": ["msim"]})
    assert r.status_code == 200 and r.json()["derived"]["steps"][3]["k"] == "pattern" and r.json()["derived"]["msim"]["kind"] == "conv"
    r = client.post("/api/engine/action", json={"project": P, "action": "lib_apply", "args": {"kind": "box", "id": "c2"}})
    assert r.status_code == 200 and r.json()["project"]["box"]["L"] == 600
    bad = json.loads(json.dumps(P))
    bad["box"]["L"] = 1
    assert client.post("/api/engine/evaluate", json={"project": bad}).status_code == 400
    assert client.post("/api/engine/action", json={"project": P, "action": "nope"}).status_code == 400


def test_projects_versions_conflict_import_export_files(client):
    _engineer(client)
    P = client.post("/api/engine/new", json={}).json()["project"]
    P["recipe"]["no"] = 7
    r = client.post("/api/projects", json={"project": P, "note": "first"})
    assert r.status_code == 201
    pid, v = r.json()["id"], r.json()["version"]
    assert r.json()["recipeNo"] == 7 and v == 1
    P["name"] = "Changed"
    r = client.put(f"/api/projects/{pid}", json={"project": P, "baseVersion": 1})
    assert r.status_code == 200 and r.json()["version"] == 2
    r = client.put(f"/api/projects/{pid}", json={"project": P, "baseVersion": 1})
    assert r.status_code == 409
    assert [x["version"] for x in client.get(f"/api/projects/{pid}/versions").json()] == [2, 1]
    assert client.get(f"/api/projects/{pid}/versions/1").json()["project"]["name"] == "New pallet program"
    exp = client.get(f"/api/projects/{pid}/export")
    assert exp.status_code == 200 and "attachment" in exp.headers["content-disposition"]
    r = client.post("/api/projects/import", json={"text": exp.text})
    assert r.status_code == 201 and r.json()["name"] == "Changed"
    assert client.post("/api/projects/import", json={"text": "{}"}).status_code == 400
    # machine file comes from the saved version and is stored
    r = client.post(f"/api/projects/{pid}/files", json={"target": "kuka"})
    assert r.status_code == 201, r.text
    f = r.json()
    assert f["filename"] == "PL_PROG.dat" and f["version"] == 2 and len(f["sha256"]) == 64
    assert client.post(f"/api/projects/{pid}/files", json={"target": "mechS7"}).status_code == 400
    dl = client.get(f"/api/files/{f['id']}/download")
    assert dl.status_code == 200 and dl.text.startswith("&ACCESS RVP")
    import hashlib
    assert hashlib.sha256(dl.content).hexdigest() == f["sha256"]
    assert [x["id"] for x in client.get(f"/api/projects/{pid}/files").json()] == [f["id"]]
    assert any(p["id"] == pid for p in client.get("/api/projects?q=chang").json())


def test_library(client):
    _engineer(client)
    lib = client.get("/api/library").json()
    assert {i["id"] for i in lib["box"]} >= {"c1", "c2", "c3", "c4"} and lib["machine"] == []
    r = client.post("/api/library", json={"kind": "machine", "item": {"name": "Line 3 robot", "equip": "robotN", "cell": {"reach": 3200}, "mech": {}}})
    assert r.status_code == 201
    mid = r.json()["id"]
    P = client.post("/api/engine/new", json={}).json()["project"]
    r = client.post("/api/engine/action", json={"project": P, "action": "lib_apply", "args": {"kind": "machine", "id": mid}})
    assert r.json()["project"]["cell"]["reach"] == 3200
    assert client.put(f"/api/library/{mid}", json={"kind": "machine", "item": {"name": "Line 3", "equip": "cmp", "cell": {}, "mech": {}}}).json()["name"] == "Line 3"
    assert client.delete(f"/api/library/{mid}").status_code == 200
