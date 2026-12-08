"""Exact polygon operations (Shapely) used by validation and drawing."""
from __future__ import annotations

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import linemerge

MIN_SHARED = 1.2  # m: minimum wall length that can host a door / window


def _lines(geom) -> list[LineString]:
    if geom.is_empty:
        return []
    t = geom.geom_type
    if t == "LineString":
        return [geom]
    if t in ("MultiLineString", "GeometryCollection"):
        out: list[LineString] = []
        for g in geom.geoms:
            out.extend(_lines(g))
        return out
    return []


def _straight_pieces(line: LineString) -> list[LineString]:
    """Split a polyline at its corners into maximal straight pieces."""
    pts = list(line.coords)
    pieces, cur = [], [pts[0], pts[1]]
    for a, b in zip(pts[1:], pts[2:]):
        (x0, y0), (x1, y1) = cur[-2], cur[-1]
        cross = (x1 - x0) * (b[1] - a[1]) - (y1 - y0) * (b[0] - a[0])
        dot = (x1 - x0) * (b[0] - a[0]) + (y1 - y0) * (b[1] - a[1])
        if abs(cross) < 1e-9 and dot > 0:
            cur.append(b)
        else:
            pieces.append(LineString([cur[0], cur[-1]]))
            cur = [a, b]
    pieces.append(LineString([cur[0], cur[-1]]))
    return pieces


def common_edges(p: Polygon, q) -> list[LineString]:
    """Straight boundary pieces shared by p and q (q may be a polygon or a line)."""
    other = q.boundary if q.geom_type == "Polygon" else q
    lines = _lines(p.boundary.intersection(other))
    if not lines:
        return []
    out: list[LineString] = []
    for ln in _lines(linemerge(lines)):
        if len(ln.coords) >= 2:
            out.extend(_straight_pieces(ln))
    return sorted(out, key=lambda l: -l.length)


def shared_edge(p: Polygon, q) -> LineString | None:
    e = common_edges(p, q)
    return e[0] if e else None


def shared_length(p: Polygon, q) -> float:
    e = shared_edge(p, q)
    return e.length if e else 0.0


def overlap_area(p: Polygon, q: Polygon) -> float:
    return p.intersection(q).area


def side_lengths(poly: Polygon) -> tuple[float, float]:
    """(short, long) sides of the minimum rotated rectangle."""
    c = list(poly.minimum_rotated_rectangle.exterior.coords)
    a = Point(c[0]).distance(Point(c[1]))
    b = Point(c[1]).distance(Point(c[2]))
    return (min(a, b), max(a, b))


def aspect_ratio(poly: Polygon) -> float:
    s, l = side_lengths(poly)
    return l / s if s > 0 else float("inf")


def segment_on(line: LineString, frac: float, width: float):
    """Segment of given width on a straight line, centred at fraction `frac`."""
    L = line.length
    w = min(width, L)
    centre = min(max(frac * L, w / 2), L - w / 2)
    a = line.interpolate(centre - w / 2)
    b = line.interpolate(centre + w / 2)
    return (round(a.x, 4), round(a.y, 4)), (round(b.x, 4), round(b.y, 4))
