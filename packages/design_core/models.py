"""Canonical design model: the single source of truth for every output.

Requirements are validated with Pydantic at the boundary; a Layout holds exact
Shapely polygons plus derived openings (doors / windows).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field, model_validator
from shapely.geometry import Polygon, box

RoomType = Literal["living", "kitchen", "bedroom", "bathroom", "hall"]
HABITABLE = ("living", "kitchen", "bedroom")


class RoomSpec(BaseModel):
    id: str
    type: RoomType
    name: str
    target_area: float = Field(gt=0, description="m^2")


class AdjacencyRule(BaseModel):
    a: str
    b: str
    kind: Literal["required", "preferred", "prohibited"]
    weight: float = Field(1.0, gt=0)


class Requirements(BaseModel):
    """Validated project specification (plot, rooms, budget, preferences)."""

    plot_width: float = Field(gt=0, description="m, along x")
    plot_depth: float = Field(gt=0, description="m, along y (y=0 is the street side)")
    setback_front: float = Field(3.0, ge=0)
    setback_back: float = Field(2.0, ge=0)
    setback_left: float = Field(2.0, ge=0)
    setback_right: float = Field(2.0, ge=0)
    budget: float = Field(gt=0, description="relative cost units (see optimization.scoring)")
    rooms: list[RoomSpec]
    adjacency: list[AdjacencyRule] = []
    preferences: list[str] = []

    @model_validator(mode="after")
    def _check(self) -> "Requirements":
        ids = [r.id for r in self.rooms]
        if len(set(ids)) != len(ids):
            raise ValueError("room ids must be unique")
        for rule in self.adjacency:
            if rule.a not in ids or rule.b not in ids:
                raise ValueError(f"adjacency rule refers to unknown room: {rule.a}, {rule.b}")
        if self.plot_width - self.setback_left - self.setback_right <= 0:
            raise ValueError("setbacks leave no buildable width")
        if self.plot_depth - self.setback_front - self.setback_back <= 0:
            raise ValueError("setbacks leave no buildable depth")
        return self

    @property
    def plot(self) -> Polygon:
        return box(0, 0, self.plot_width, self.plot_depth)

    @property
    def envelope_bounds(self) -> tuple[float, float, float, float]:
        return (self.setback_left, self.setback_front,
                self.plot_width - self.setback_right, self.plot_depth - self.setback_back)

    @property
    def envelope(self) -> Polygon:
        return box(*self.envelope_bounds)

    def room(self, rid: str) -> RoomSpec:
        return next(r for r in self.rooms if r.id == rid)

    def ids_of(self, rtype: str) -> list[str]:
        return [r.id for r in self.rooms if r.type == rtype]


@dataclass
class Door:
    a: str
    b: str  # room id, or "outside" for the entrance
    p0: tuple[float, float]
    p1: tuple[float, float]
    width: float
    kind: str = "interior"  # "interior" | "entrance"


@dataclass
class Window:
    room: str
    p0: tuple[float, float]
    p1: tuple[float, float]


@dataclass
class Layout:
    req: Requirements
    polygons: dict[str, Polygon]
    doors: list[Door] = field(default_factory=list)
    windows: list[Window] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    def area(self, rid: str) -> float:
        return self.polygons[rid].area

    def to_dict(self) -> dict:
        return {
            "plot": {"width": self.req.plot_width, "depth": self.req.plot_depth},
            "envelope": list(self.req.envelope_bounds),
            "rooms": [
                {"id": rid, "type": self.req.room(rid).type, "name": self.req.room(rid).name,
                 "area_m2": round(p.area, 3), "target_area_m2": self.req.room(rid).target_area,
                 "polygon": [[round(x, 4), round(y, 4)] for x, y in p.exterior.coords]}
                for rid, p in self.polygons.items()
            ],
            "doors": [{"a": d.a, "b": d.b, "p0": d.p0, "p1": d.p1, "width": d.width, "kind": d.kind}
                      for d in self.doors],
            "windows": [{"room": w.room, "p0": w.p0, "p1": w.p1} for w in self.windows],
            "meta": self.meta,
        }
