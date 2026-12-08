"""2D outputs derived from the canonical layout: annotated PNG/PDF preview, layered DXF, JSON."""
from __future__ import annotations

import json
import math

import ezdxf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from design_core.models import Door, Layout
from geometry.ops import side_lengths

COLORS = {"living": "#F6E7C8", "kitchen": "#FBD9C9", "bedroom": "#D6E6F5",
          "bathroom": "#CFE8E3", "hall": "#E9E9E9"}


def _door_geometry(layout: Layout, d: Door):
    """Hinge point, unit vector along the leaf opening, unit vector into the room."""
    p0, p1 = np.array(d.p0), np.array(d.p1)
    along = (p1 - p0) / max(np.linalg.norm(p1 - p0), 1e-9)
    normal = np.array([-along[1], along[0]])
    room = layout.polygons[d.a]
    mid = (p0 + p1) / 2
    from shapely.geometry import Point
    if not room.contains(Point(*(mid + normal * 0.2))):
        normal = -normal
    return p0, along, normal


def draw_layout(ax, layout: Layout, title: str | None = None) -> None:
    req = layout.req
    ex0, ey0, ex1, ey1 = req.envelope_bounds
    ax.plot(*req.plot.exterior.xy, color="#333", lw=1.2)
    ax.plot([ex0, ex1, ex1, ex0, ex0], [ey0, ey0, ey1, ey1, ey0], ls="--", color="#999", lw=0.8)
    for rid, poly in layout.polygons.items():
        spec = req.room(rid)
        xs, ys = poly.exterior.xy
        ax.fill(xs, ys, color=COLORS[spec.type], zorder=1)
        ax.plot(xs, ys, color="#222", lw=2.4, zorder=3, solid_joinstyle="miter")
        w, h = side_lengths(poly)[1], side_lengths(poly)[0]
        b = poly.bounds
        w, h = b[2] - b[0], b[3] - b[1]
        c = poly.centroid
        ax.text(c.x, c.y, f"{spec.name}\n{poly.area:.1f} m²\n{w:.1f} × {h:.1f} m",
                ha="center", va="center", fontsize=7, zorder=6)
    for win in layout.windows:
        ax.plot([win.p0[0], win.p1[0]], [win.p0[1], win.p1[1]], color="#2B7BBA", lw=4.5, zorder=4,
                solid_capstyle="butt")
    for d in layout.doors:
        ax.plot([d.p0[0], d.p1[0]], [d.p0[1], d.p1[1]], color="white", lw=5, zorder=5, solid_capstyle="butt")
        hinge, along, normal = _door_geometry(layout, d)
        t = np.linspace(0, math.pi / 2, 20)
        pts = np.array([hinge + d.width * (math.cos(a) * along + math.sin(a) * normal) for a in t])
        ax.plot(pts[:, 0], pts[:, 1], color="#555", lw=0.8, zorder=5)
        leaf = hinge + d.width * normal
        ax.plot([hinge[0], leaf[0]], [hinge[1], leaf[1]], color="#555", lw=0.8, zorder=5)
        if d.kind == "entrance":
            mid = (np.array(d.p0) + np.array(d.p1)) / 2
            ax.annotate("ENTRY", xy=(mid[0], mid[1]), xytext=(mid[0], mid[1] - 1.6), ha="center",
                        fontsize=7, color="#B00020", arrowprops=dict(arrowstyle="->", color="#B00020"))
    W, D = req.plot_width, req.plot_depth
    ax.annotate("", xy=(0, -0.9), xytext=(W, -0.9), arrowprops=dict(arrowstyle="<->", lw=0.8))
    ax.text(W / 2, -1.5, f"{W:g} m", ha="center", fontsize=7)
    ax.annotate("", xy=(-0.9, 0), xytext=(-0.9, D), arrowprops=dict(arrowstyle="<->", lw=0.8))
    ax.text(-1.5, D / 2, f"{D:g} m", rotation=90, va="center", fontsize=7)
    ax.set_xlim(-2.5, W + 1)
    ax.set_ylim(-2.5, D + 1.2)
    ax.set_aspect("equal")
    ax.axis("off")
    if title:
        ax.set_title(title, fontsize=9)


def save_png(layout: Layout, path: str, title: str | None = None, dpi: int = 160) -> None:
    fig, ax = plt.subplots(figsize=(8, 6.4))
    draw_layout(ax, layout, title)
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)


def save_sheet(candidates, path: str, dpi: int = 150) -> None:
    n = len(candidates)
    fig, axes = plt.subplots(1, n, figsize=(7.2 * n, 6.2))
    axes = np.atleast_1d(axes)
    for ax, c in zip(axes, candidates):
        s = c.scores
        draw_layout(ax, c.layout, f"Rank {c.layout.meta.get('rank')}   S = {s['S']:.3f}   "
                                  f"area error {s['area_error']:.0%}   cost {s['cost']:.0f}")
    fig.tight_layout()
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)


def save_json(candidate, path: str) -> None:
    data = candidate.layout.to_dict()
    data["scores"] = candidate.scores
    data["validation"] = {"valid": candidate.report.valid, "violations": candidate.report.messages()}
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


LAYERS = {"A-SITE": 8, "A-WALL": 7, "A-DOOR": 3, "A-GLAZ": 5, "A-AREA-IDEN": 2, "A-ANNO-DIMS": 1}


def build_dxf_doc(layout: Layout):
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.M
    for name, color in LAYERS.items():
        doc.layers.add(name, color=color)
    msp = doc.modelspace()
    req = layout.req
    msp.add_lwpolyline(list(req.plot.exterior.coords), close=True, dxfattribs={"layer": "A-SITE"})
    ex0, ey0, ex1, ey1 = req.envelope_bounds
    msp.add_lwpolyline([(ex0, ey0), (ex1, ey0), (ex1, ey1), (ex0, ey1)], close=True,
                       dxfattribs={"layer": "A-SITE", "linetype": "DASHED"})
    for rid, poly in layout.polygons.items():
        msp.add_lwpolyline(list(poly.exterior.coords)[:-1], close=True,
                           dxfattribs={"layer": "A-WALL", "const_width": 0.15})
        spec, c, b = req.room(rid), poly.centroid, poly.bounds
        msp.add_text(f"{spec.name}  {poly.area:.1f} m2", height=0.3,
                     dxfattribs={"layer": "A-AREA-IDEN", "insert": (c.x - 1.5, c.y + 0.2)})
        msp.add_text(f"{b[2]-b[0]:.2f} x {b[3]-b[1]:.2f} m", height=0.25,
                     dxfattribs={"layer": "A-ANNO-DIMS", "insert": (c.x - 1.5, c.y - 0.3)})
    for w in layout.windows:
        msp.add_line(w.p0, w.p1, dxfattribs={"layer": "A-GLAZ", "lineweight": 50})
    for d in layout.doors:
        msp.add_line(d.p0, d.p1, dxfattribs={"layer": "A-DOOR"})
        hinge, along, normal = _door_geometry(layout, d)
        msp.add_line(tuple(hinge), tuple(hinge + d.width * normal), dxfattribs={"layer": "A-DOOR"})
        a0 = math.degrees(math.atan2(along[1], along[0]))
        a1 = math.degrees(math.atan2(normal[1], normal[0]))
        cross = along[0] * normal[1] - along[1] * normal[0]
        start, end = (a0, a1) if cross > 0 else (a1, a0)
        msp.add_arc(tuple(hinge), d.width, start, end, dxfattribs={"layer": "A-DOOR"})
    msp.add_text(f"Plot {req.plot_width:g} x {req.plot_depth:g} m",
                 height=0.4, dxfattribs={"layer": "A-ANNO-DIMS", "insert": (0, -1.5)})
    return doc


def save_dxf(layout: Layout, path: str) -> None:
    build_dxf_doc(layout).saveas(path)
