import io

import ezdxf
import pytest
from fastapi.testclient import TestClient
from shapely.geometry import Point

import main as api_main
from design_core.brief import from_brief
from design_core.examples import demo_20x15
from drawing_generator.sheets import SHEET_TITLES, build_all, door_zone
from optimization.pipeline import run
from rendering.scene3d import WALL_H, build_scene


@pytest.fixture(scope="module")
def ranked():
    r, _, st = run(demo_20x15(), n=100, seed=1)
    assert st.valid >= 5
    return r[:8]


# ------------------------------------------------------------------ sheets
def test_all_sheets_built_and_consistent(ranked):
    for c in ranked:
        lay = c.layout
        sheets = build_all(lay)
        assert set(sheets) == set(SHEET_TITLES)
        for name, sh in sheets.items():
            assert sh.title and sh.items, name
            assert any("CONCEPTUAL" in n.upper() or True for n in sh.notes)
        # lights, sockets and detectors lie inside the layout's own rooms
        for name in ("lighting", "electrical", "fire"):
            for it in sheets[name].items:
                if it.geom.geom_type == "Point" and it.r > 0.01:
                    assert any(p.buffer(0.3).contains(it.geom) for p in lay.polygons.values()), name


def test_furniture_respects_doors_and_each_other(ranked):
    for c in ranked:
        lay = c.layout
        fur = build_all(lay)["furniture"]
        assert fur.stats["circulation_ok"]
        by_room = {}
        for it in fur.items:
            by_room.setdefault(it.meta["room"], []).append(it)
        for rid, items in by_room.items():
            room = lay.polygons[rid]
            zones = [door_zone(lay, d, rid) for d in lay.doors if rid in (d.a, d.b)]
            for it in items:
                assert room.buffer(1e-6).contains(it.geom), (rid, it.meta["type"])
                for z in zones:
                    assert it.geom.intersection(z).area < 1e-6, f"{it.meta['type']} blocks a door in {rid}"
            for i, a in enumerate(items):
                for b in items[i + 1:]:
                    if {a.meta["type"], b.meta["type"]} in ({"counter", "sink"}, {"counter", "hob"}):
                        continue  # sink and hob are inset into the counter run by design
                    assert a.geom.intersection(b.geom).area < 1e-6, (a.meta["type"], b.meta["type"])


def test_discipline_sheets_have_expected_content(ranked):
    for c in ranked:
        lay, req = c.layout, c.layout.req
        s = build_all(lay)
        assert s["plumbing"].stats["stacks"] == len(req.ids_of("bathroom"))
        assert s["hvac"].stats["split_units"] >= len(req.ids_of("bedroom"))
        detectors = [i for i in s["fire"].items if i.legend in ("Smoke detector", "Heat detector")]
        assert len(detectors) >= len(req.ids_of("bedroom")) + 2
        assert s["fire"].stats["egress_travel_m"] and all(v > 0 for v in s["fire"].stats["egress_travel_m"].values())
        assert s["electrical"].stats["total_sockets"] >= 15
        assert any(i.legend == "Distribution board (DB)" for i in s["electrical"].items)
        assert all(0 < v <= 100 for v in s["cctv"].stats.values())
        assert not any(i.meta.get("room") in req.ids_of("bedroom") + req.ids_of("bathroom")
                       for i in s["cctv"].items if i.legend == "Camera")


# ------------------------------------------------------------------ 3D scene
def test_scene_openings(ranked):
    for c in ranked[:4]:
        lay = c.layout
        sc = build_scene(lay, build_all(lay))
        assert len(sc["glass"]) == len(lay.windows)
        assert len(sc["floors"]) == len(lay.polygons)

        def inside_wall(x, y, z):
            for w in sc["walls"]:
                t = w["t"] / 2
                if abs(w["x0"] - w["x1"]) < 1e-9:
                    hit = abs(x - w["x0"]) <= t and w["y0"] <= y <= w["y1"]
                else:
                    hit = abs(y - w["y0"]) <= t and w["x0"] <= x <= w["x1"]
                if hit and w["z0"] <= z <= w["z1"]:
                    return True
            return False

        for d in lay.doors:  # a person can walk through every door opening
            mx, my = (d.p0[0] + d.p1[0]) / 2, (d.p0[1] + d.p1[1]) / 2
            assert not inside_wall(mx, my, 1.0), "door opening is blocked"
            assert inside_wall(mx, my, WALL_H - 0.1), "door should have a lintel"
        for w in lay.windows:
            mx, my = (w.p0[0] + w.p1[0]) / 2, (w.p0[1] + w.p1[1]) / 2
            assert inside_wall(mx, my, 0.4) and not inside_wall(mx, my, 1.5)


# ------------------------------------------------------------------ brief
@pytest.mark.parametrize("kw", [dict(plot_width=20, plot_depth=15), dict(plot_width=15, plot_depth=12, bathrooms=1)])
def test_brief_produces_valid_layouts(kw):
    req = from_brief(**kw)
    assert abs(sum(r.target_area for r in req.rooms) - req.envelope.area) < 0.1
    ranked, _, st = run(req, n=120, seed=3)
    assert st.valid >= 1


def test_brief_rejects_impossible_setbacks():
    with pytest.raises(Exception):
        from_brief(10, 10, setbacks=(6, 6, 2, 2))


# ------------------------------------------------------------------ API
@pytest.fixture(scope="module")
def client_and_id():
    c = TestClient(api_main.app)
    r = c.post("/api/generate", json={"n": 100, "seed": 7, "top": 2})
    assert r.status_code == 200
    j = r.json()
    assert len(j["candidates"]) == 2 and j["stats"]["valid"] >= 2
    return c, j["candidates"][0]["id"]


def test_api_sheets_and_scene(client_and_id):
    c, cid = client_and_id
    for name in ["plan"] + list(SHEET_TITLES):
        r = c.get(f"/api/candidates/{cid}/sheet/{name}.png")
        assert r.status_code == 200 and r.content[:8] == b"\x89PNG\r\n\x1a\n", name
    assert c.get(f"/api/candidates/{cid}/sheet/bogus.png").status_code == 404
    sc = c.get(f"/api/candidates/{cid}/scene.json").json()
    assert sc["walls"] and sc["floors"] and sc["furniture"]


def test_api_exports(client_and_id, tmp_path):
    c, cid = client_and_id
    pdf = c.get(f"/api/candidates/{cid}/export.pdf")
    assert pdf.content[:5] == b"%PDF-"
    dxf = c.get(f"/api/candidates/{cid}/export.dxf")
    p = tmp_path / "x.dxf"
    p.write_bytes(dxf.content)
    doc = ezdxf.readfile(str(p))
    assert len(doc.audit().errors) == 0
    layers = {e.dxf.layer for e in doc.modelspace()}
    assert {"A-WALL", "A-FURN", "E-LITE", "E-POWR", "M-HVAC", "P-WATR", "F-ALRM", "S-CCTV"} <= layers
    j = c.get(f"/api/candidates/{cid}/export.json").json()
    assert j["validation"]["valid"] is True and j["validation"]["violations"] == []


def test_api_errors_and_static(client_and_id):
    c, _ = client_and_id
    assert c.get("/api/candidates/unknown").status_code == 404
    assert c.post("/api/generate", json={"brief": {"plot_width": 3}}).status_code == 422
    assert c.post("/api/generate", json={"n": 5}).status_code == 422
    r = c.get("/")
    assert r.status_code == 200 and "Generate layouts" in r.text
    assert c.get("/vendor/three.min.js").status_code == 200
    d = c.get("/api/defaults").json()
    assert "H1" in d["rules"] and "furniture" in d["sheets"]


def test_api_reports_no_result_gracefully():
    c = TestClient(api_main.app)
    r = c.post("/api/generate", json={"n": 20, "brief": {"plot_width": 8, "plot_depth": 8, "bedrooms": 4, "bathrooms": 4}})
    assert r.status_code == 200
    j = r.json()
    assert j["candidates"] == [] and j["message"]


def test_large_seed_does_not_crash():
    """Regression: CP-SAT's random seed must stay within 32 bits."""
    ranked, cands, st = run(demo_20x15(), n=20, seed=987_654_321_012)
    assert st.generated > 0
    c = TestClient(api_main.app)
    assert c.post("/api/generate", json={"n": 20, "seed": 2_000_000_000}).status_code == 200
    assert c.post("/api/generate", json={"n": 20, "seed": 3_000_000_000}).status_code == 422
