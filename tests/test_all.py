import ezdxf
import pytest
from pydantic import ValidationError
from shapely.geometry import LineString, box

from constraints.rules import validate
from design_core.examples import demo_20x15
from design_core.models import AdjacencyRule, Layout, Requirements, RoomSpec
from drawing_generator.plan2d import save_dxf, save_json
from geometry.ops import _straight_pieces, aspect_ratio, overlap_area, shared_length
from geometry.openings import place_openings
from optimization.pipeline import run
from optimization.scoring import score


def valid_layout() -> Layout:
    req = demo_20x15()
    P = {
        "living": box(2, 3, 8, 9.5), "kitchen": box(2, 9.5, 8, 13),
        "hall": box(8, 7.9, 12.8, 13), "bed2": box(12.8, 7.9, 18, 13),
        "bed1": box(8, 3, 14.1, 7.9), "bath1": box(14.1, 3, 18, 5.9), "bath2": box(14.1, 5.9, 18, 7.9),
    }
    return place_openings(Layout(req=req, polygons=P))


# ---- geometry
def test_shared_length_and_overlap():
    a, b = box(0, 0, 4, 3), box(4, 1, 8, 5)
    assert shared_length(a, b) == pytest.approx(2.0)
    assert overlap_area(a, box(3, 0, 6, 3)) == pytest.approx(3.0)
    assert aspect_ratio(box(0, 0, 8, 2)) == pytest.approx(4.0)


def test_straight_pieces_split_at_corner():
    """Regression: windows were drawn diagonally across merged corner wall pieces."""
    pieces = _straight_pieces(LineString([(0, 5), (0, 0), (6, 0)]))
    assert sorted(round(p.length, 6) for p in pieces) == [5.0, 6.0]


# ---- requirements
def test_requirements_validation():
    req = demo_20x15()
    with pytest.raises(ValidationError):
        Requirements(**{**req.model_dump(), "plot_width": -1})
    with pytest.raises(ValidationError):
        Requirements(**{**req.model_dump(), "adjacency": [AdjacencyRule(a="x", b="living", kind="required")]})
    with pytest.raises(ValidationError):
        Requirements(**{**req.model_dump(), "setback_left": 12, "setback_right": 12})


# ---- constraints
def test_hand_built_layout_is_valid():
    lay = valid_layout()
    rep = validate(lay)
    assert rep.valid, rep.messages()
    assert any(d.kind == "entrance" for d in lay.doors)


def _violations(mutator) -> dict:
    lay = valid_layout()
    mutator(lay)
    place_openings(lay)
    return validate(lay).by_rule()


def test_overlap_detected():
    assert "H2" in _violations(lambda l: l.polygons.update(kitchen=box(2, 8, 8, 13)))


def test_outside_envelope_detected():
    assert "H1" in _violations(lambda l: l.polygons.update(bed2=box(12.8, 7.9, 19, 13)))


def test_min_area_detected():
    assert "H3" in _violations(lambda l: l.polygons.update(bath2=box(16.5, 6.9, 18, 7.9)))


def test_missing_room_detected():
    assert "H9" in _violations(lambda l: l.polygons.pop("bed2"))


def test_required_adjacency_detected():
    # hall moved away from the living room -> required adjacency broken
    assert "H5" in _violations(lambda l: l.polygons.update(hall=box(9, 8.9, 12.8, 13)))


def test_diagnostics_are_explicit():
    lay = valid_layout()
    lay.polygons["kitchen"] = box(2, 8, 8, 13)
    place_openings(lay)
    msgs = validate(lay).messages()
    assert any("overlap" in m and "m2" in m for m in msgs)


# ---- scoring
def test_scores_in_range():
    lay = valid_layout()
    s = score(lay, validate(lay))
    assert s["V"] == 1.0
    for k in "VACFBP":
        assert 0.0 <= s[k] <= 1.0
    assert 0.0 <= s["S"] <= 1.0


# ---- pipeline
def test_pipeline_produces_multiple_valid_ranked_candidates():
    ranked, cands, st = run(demo_20x15(), n=80, seed=1)
    assert st.valid >= 2 and st.generated == len(cands)
    assert all(validate(c.layout).valid for c in ranked)
    assert [c.S for c in ranked] == sorted((c.S for c in ranked), reverse=True)
    assert ranked[0].layout.meta["rank"] == 1


def test_pipeline_is_reproducible():
    a, _, _ = run(demo_20x15(), n=40, seed=5)
    b, _, _ = run(demo_20x15(), n=40, seed=5)
    assert [round(c.S, 6) for c in a] == [round(c.S, 6) for c in b]


# ---- exports
def test_exports_roundtrip(tmp_path):
    ranked, _, _ = run(demo_20x15(), n=60, seed=1)
    c = ranked[0]
    save_dxf(c.layout, str(tmp_path / "x.dxf"))
    doc = ezdxf.readfile(str(tmp_path / "x.dxf"))
    assert len(doc.audit().errors) == 0
    layers = {e.dxf.layer for e in doc.modelspace()}
    assert {"A-WALL", "A-DOOR", "A-GLAZ"} <= layers
    save_json(c, str(tmp_path / "x.json"))
    assert (tmp_path / "x.json").stat().st_size > 0
