"""Render conceptual sheets to PNG / multi-page PDF and add them to the layered DXF."""
from __future__ import annotations

import io
import math
import textwrap

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Patch, Polygon as MplPoly

from design_core.models import Layout
from .plan2d import _door_geometry, build_dxf_doc, draw_layout
from .sheets import NOTE, Sheet

LAYER_COLORS = {"A-FURN": 30, "E-LITE": 2, "E-FAN": 3, "A-CLNG": 8, "E-POWR": 1, "E-SWCH": 6, "E-DB": 7,
                "M-HVAC": 5, "M-EXHS": 3, "P-WATR": 5, "P-HOTW": 1, "P-SANR": 32, "P-FIXT": 4, "P-SANR ": 32,
                "F-ALRM": 1, "F-EXT": 1, "F-SIGN": 3, "F-EGRS": 3, "S-CCTV": 6}


def _draw_base(ax, layout: Layout) -> None:
    req = layout.req
    ax.plot(*req.plot.exterior.xy, color="#888", lw=0.8)
    for rid, poly in layout.polygons.items():
        xs, ys = poly.exterior.xy
        ax.fill(xs, ys, color="#F7F7F7", zorder=0)
        ax.plot(xs, ys, color="#555", lw=1.8, zorder=2)
        ax.text(poly.centroid.x, poly.centroid.y + 0.0, req.room(rid).name, ha="center", va="center",
                fontsize=6, color="#AAAAAA", zorder=1)
    for w in layout.windows:
        ax.plot([w.p0[0], w.p1[0]], [w.p0[1], w.p1[1]], color="#9DB7D0", lw=3, zorder=3, solid_capstyle="butt")
    for d in layout.doors:
        ax.plot([d.p0[0], d.p1[0]], [d.p0[1], d.p1[1]], color="white", lw=4, zorder=3, solid_capstyle="butt")
        hinge, along, normal = _door_geometry(layout, d)
        t = np.linspace(0, math.pi / 2, 16)
        pts = np.array([hinge + d.width * (math.cos(a) * along + math.sin(a) * normal) for a in t])
        ax.plot(pts[:, 0], pts[:, 1], color="#BBBBBB", lw=0.6, zorder=3)


def draw_sheet(fig: Figure, layout: Layout, sheet: Sheet) -> None:
    ax = fig.add_axes([0.02, 0.2, 0.74, 0.74])
    _draw_base(ax, layout)
    handles: dict[str, object] = {}
    for it in sheet.items:
        g = it.geom
        ls = "--" if it.dashed else "-"
        if it.kind in ("rect", "wedge") and g.geom_type == "Polygon" and not g.is_empty:
            xs, ys = g.exterior.xy
            if it.meta.get("outline"):
                ax.plot(xs, ys, color=it.color, lw=0.9, ls=ls, zorder=4)
                h = Line2D([0], [0], color=it.color, ls=ls, lw=1.2)
            else:
                ax.add_patch(MplPoly(np.c_[xs, ys], closed=True, fc=it.color, ec=it.color,
                                     alpha=0.45 if it.kind == "wedge" else 0.7, lw=0.8, zorder=4))
                h = Patch(fc=it.color, ec=it.color, alpha=0.6)
            if it.label and it.kind == "rect":
                ax.text(g.centroid.x, g.centroid.y, it.label, fontsize=5.5, ha="center", va="center",
                        color="white", zorder=6, fontweight="bold")
        elif it.kind == "point":
            if it.r > 0.01:
                ax.add_patch(Circle((g.x, g.y), it.r, fc=it.color, ec="black", lw=0.4, alpha=0.85, zorder=5))
            if it.label:
                ax.text(g.x, g.y + (0 if it.r > 0.01 else 0), it.label, fontsize=5.5 if it.r > 0.01 else 6,
                        ha="center", va="center", color="white" if it.r > 0.13 else "black", zorder=6)
            h = Line2D([0], [0], marker="o", color="w", markerfacecolor=it.color, markeredgecolor="k", markersize=7)
        elif it.kind == "line":
            xs, ys = g.xy
            ax.plot(xs, ys, color=it.color, lw=1.3, ls="--" if it.dashed else "-", zorder=4)
            h = Line2D([0], [0], color=it.color, ls="--" if it.dashed else "-", lw=1.3)
        else:
            continue
        if it.legend and it.legend not in handles:
            handles[it.legend] = h
    W, D = layout.req.plot_width, layout.req.plot_depth
    ax.set_xlim(-0.5, W + 0.5)
    ax.set_ylim(-1.2, D + 0.5)
    ax.set_aspect("equal")
    ax.axis("off")
    if handles:
        fig.legend(handles.values(), handles.keys(), loc="upper left", bbox_to_anchor=(0.775, 0.93), fontsize=7,
                   frameon=False, title="Legend", title_fontsize=8)
    fig.text(0.02, 0.965, sheet.title, fontsize=13, fontweight="bold")
    lines = []
    for k, v in sheet.stats.items():
        if k in ("ac_points",):
            continue
        lines.append(f"{k}: {v}")
    side = "\n".join(textwrap.fill(l, 38) for l in lines)
    fig.text(0.775, 0.55 if handles else 0.9, side, fontsize=6.5, va="top", color="#333", family="monospace")
    notes = "\n".join(textwrap.fill("- " + n, 150) for n in sheet.notes)
    fig.text(0.02, 0.17, notes, fontsize=6.5, va="top", color="#333")
    fig.text(0.02, 0.025, NOTE, fontsize=7, color="#B00020", fontweight="bold")


def make_fig(layout: Layout, sheet: Sheet) -> Figure:
    fig = Figure(figsize=(14, 9.2))
    FigureCanvasAgg(fig)
    draw_sheet(fig, layout, sheet)
    return fig


def sheet_png(layout: Layout, sheet: Sheet, dpi: int = 110) -> bytes:
    fig = make_fig(layout, sheet)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi)
    return buf.getvalue()


def plan_png(candidate, dpi: int = 130) -> bytes:
    from .plan2d import draw_layout
    fig = Figure(figsize=(8, 6.4))
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    s = candidate.scores
    draw_layout(ax, candidate.layout, f"Rank {candidate.layout.meta.get('rank')}   S = {s['S']:.3f}")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight")
    return buf.getvalue()


def pdf_bytes(candidate, sheets: dict[str, Sheet]) -> bytes:
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        fig = Figure(figsize=(14, 9.2))
        FigureCanvasAgg(fig)
        ax = fig.add_axes([0.02, 0.2, 0.55, 0.74])
        draw_layout(ax, candidate.layout, None)
        s = candidate.scores
        txt = ["AI-Powered Interior Design - candidate summary", "",
               f"Rank {candidate.layout.meta.get('rank')}   total score S = {s['S']:.3f}", "",
               "Score components (0-1):  V validity {V:.2f}  A adjacency {A:.2f}  C circulation {C:.2f}".format(**s),
               "                         F functional fit {F:.2f}  B budget {B:.2f}  P preferences {P:.2f}".format(**s),
               f"Mean room-area error {s['area_error']:.1%}   cost (relative units) {s['cost']}", "",
               "All hard rules H1-H9 passed (overlap, envelope, min area, aspect, adjacency, access, windows).", "",
               "Sheets that follow: " + ", ".join(sh.title for sh in sheets.values()), "", NOTE]
        fig.text(0.6, 0.9, "\n".join(textwrap.fill(t, 55) if t else "" for t in txt), fontsize=9, va="top")
        pdf.savefig(fig)
        for sh in sheets.values():
            pdf.savefig(make_fig(candidate.layout, sh))
    return buf.getvalue()


def dxf_bytes(layout: Layout, sheets: dict[str, Sheet]) -> bytes:
    import ezdxf
    doc = build_dxf_doc(layout)
    msp = doc.modelspace()
    for sh in sheets.values():
        for it in sh.items:
            lyr = it.layer
            if lyr not in doc.layers:
                doc.layers.add(lyr, color=LAYER_COLORS.get(lyr, 7))
            g = it.geom
            if g.geom_type == "Polygon" and not g.is_empty:
                msp.add_lwpolyline(list(g.exterior.coords)[:-1], close=True, dxfattribs={"layer": lyr})
            elif g.geom_type == "Point":
                if it.r > 0.01:
                    msp.add_circle((g.x, g.y), it.r, dxfattribs={"layer": lyr})
                if it.label:
                    msp.add_text(it.label, height=0.15, dxfattribs={"layer": lyr, "insert": (g.x + it.r, g.y + it.r)})
            elif g.geom_type == "LineString":
                msp.add_lwpolyline(list(g.coords), dxfattribs={"layer": lyr,
                                                               "linetype": "DASHED" if it.dashed else "Continuous"})
    s = io.StringIO()
    doc.write(s)
    return s.getvalue().encode("utf-8")
