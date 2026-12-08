"""FastAPI service: generate ranked layouts, then serve sheets, 3D scene and exports.

Run:  python scripts/serve.py    (serves the web UI at http://127.0.0.1:8000/)
"""
from __future__ import annotations

import os
import sys
import threading
import uuid
from collections import OrderedDict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
for p in (os.path.join(ROOT, "packages"), ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from constraints.rules import RULES
from design_core.brief import from_brief
from design_core.models import Requirements
from drawing_generator.sheet_render import dxf_bytes, pdf_bytes, plan_png, sheet_png
from drawing_generator.sheets import SHEET_TITLES, build_all
from drawing_generator.plan2d import save_json
from optimization.pipeline import run
from rendering.scene3d import build_scene

app = FastAPI(title="AI-Powered Interior Design Automation System", version="0.2")
_lock = threading.Lock()          # matplotlib / ezdxf rendering is not thread-safe
_store: "OrderedDict[str, dict]" = OrderedDict()
MAX_STORED = 60


class Brief(BaseModel):
    plot_width: float = Field(20, ge=6, le=60)
    plot_depth: float = Field(15, ge=6, le=60)
    bedrooms: int = Field(2, ge=1, le=4)
    bathrooms: int = Field(2, ge=1, le=4)
    budget_factor: float = Field(1.0, ge=0.5, le=2.0)
    preferences: list[str] = ["ensuite_master", "open_kitchen", "living_front"]
    setback_front: float = Field(3.0, ge=0, le=15)
    setback_back: float = Field(2.0, ge=0, le=15)
    setback_left: float = Field(2.0, ge=0, le=15)
    setback_right: float = Field(2.0, ge=0, le=15)


class GenerateRequest(BaseModel):
    brief: Brief = Brief()
    requirements: Requirements | None = None  # full override of the brief
    n: int = Field(200, ge=20, le=600, description="candidates to generate")
    seed: int = Field(7, ge=0, le=2_147_483_647)
    top: int = Field(5, ge=1, le=10)


def _summary(cid: str, cand) -> dict:
    lay = cand.layout
    return {
        "id": cid, "rank": lay.meta["rank"], "scores": cand.scores,
        "rooms": [{"id": r, "name": lay.req.room(r).name, "type": lay.req.room(r).type,
                   "area": round(p.area, 1), "target": lay.req.room(r).target_area} for r, p in lay.polygons.items()],
    }


def _get(cid: str) -> dict:
    if cid not in _store:
        raise HTTPException(404, "Unknown candidate id (the server keeps only recent runs; generate again).")
    return _store[cid]


def _sheets(entry: dict) -> dict:
    with _lock:
        if "sheets" not in entry:
            entry["sheets"] = build_all(entry["cand"].layout)
        return entry["sheets"]


@app.get("/api/health")
def health():
    return {"status": "ok", "stored_candidates": len(_store)}


@app.get("/api/defaults")
def defaults():
    return {"brief": Brief().model_dump(), "rules": RULES, "sheets": SHEET_TITLES,
            "notice": "Conceptual design assistance only; not a substitute for licensed professionals."}


@app.post("/api/generate")
def generate(req: GenerateRequest):
    try:
        r = req.requirements or from_brief(
            req.brief.plot_width, req.brief.plot_depth, req.brief.bedrooms, req.brief.bathrooms,
            req.brief.budget_factor, req.brief.preferences,
            (req.brief.setback_front, req.brief.setback_back, req.brief.setback_left, req.brief.setback_right))
    except (ValueError, ValidationError) as e:
        raise HTTPException(422, f"Invalid brief: {e}")
    ranked, cands, stats = run(r, n=req.n, seed=req.seed)
    out = []
    for cand in ranked[: req.top]:
        cid = uuid.uuid4().hex[:12]
        _store[cid] = {"cand": cand}
        while len(_store) > MAX_STORED:
            _store.popitem(last=False)
        out.append(_summary(cid, cand))
    return {
        "stats": {"generated": stats.generated, "valid": stats.valid, "validity_rate": round(stats.validity_rate, 4),
                  "seconds": round(stats.seconds, 2), "rejections_by_rule": stats.rejections},
        "rules": RULES, "candidates": out,
        "message": None if out else "No valid layout found. Try a larger plot, fewer rooms, smaller setbacks or more candidates.",
    }


@app.get("/api/candidates/{cid}")
def candidate(cid: str):
    e = _get(cid)
    d = e["cand"].layout.to_dict()
    d["scores"] = e["cand"].scores
    d["validation"] = {"valid": e["cand"].report.valid, "violations": e["cand"].report.messages()}
    return d


@app.get("/api/candidates/{cid}/sheet/{name}.png")
def sheet(cid: str, name: str):
    e = _get(cid)
    with _lock:
        if name == "plan":
            key = "png_plan"
            if key not in e:
                e[key] = plan_png(e["cand"])
            return Response(e[key], media_type="image/png")
    if name not in SHEET_TITLES:
        raise HTTPException(404, f"Unknown sheet '{name}'. Choose plan or one of: {', '.join(SHEET_TITLES)}")
    sheets = _sheets(e)
    with _lock:
        key = f"png_{name}"
        if key not in e:
            e[key] = sheet_png(e["cand"].layout, sheets[name])
        return Response(e[key], media_type="image/png")


@app.get("/api/candidates/{cid}/sheet/{name}/info")
def sheet_info(cid: str, name: str):
    sheets = _sheets(_get(cid))
    if name not in sheets:
        raise HTTPException(404, "Unknown sheet")
    sh = sheets[name]
    return {"title": sh.title, "stats": sh.stats, "notes": sh.notes}


@app.get("/api/candidates/{cid}/scene.json")
def scene(cid: str):
    e = _get(cid)
    sheets = _sheets(e)
    with _lock:
        if "scene" not in e:
            e["scene"] = build_scene(e["cand"].layout, sheets)
    return JSONResponse(e["scene"])


@app.get("/api/candidates/{cid}/export.dxf")
def export_dxf(cid: str):
    e = _get(cid)
    sheets = _sheets(e)
    with _lock:
        data = dxf_bytes(e["cand"].layout, sheets)
    return Response(data, media_type="application/dxf",
                    headers={"Content-Disposition": f'attachment; filename="layout_{cid}.dxf"'})


@app.get("/api/candidates/{cid}/export.pdf")
def export_pdf(cid: str):
    e = _get(cid)
    sheets = _sheets(e)
    with _lock:
        data = pdf_bytes(e["cand"], sheets)
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="layout_{cid}.pdf"'})


@app.get("/api/candidates/{cid}/export.json")
def export_json(cid: str):
    return candidate(cid)


WEB = os.path.join(ROOT, "apps", "web")
if os.path.isdir(WEB):
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
