"""Turn a short project brief (plot, bedrooms, bathrooms, budget) into full Requirements."""
from __future__ import annotations

from .models import AdjacencyRule, Requirements, RoomSpec

BUDGET_PER_M2 = 1.156  # relative cost units per m2 of buildable area (matches the 20 x 15 demo)


def from_brief(plot_width: float, plot_depth: float, bedrooms: int = 2, bathrooms: int = 2,
               budget_factor: float = 1.0, preferences: list[str] | None = None,
               setbacks: tuple[float, float, float, float] = (3.0, 2.0, 2.0, 2.0)) -> Requirements:
    front, back, left, right = setbacks
    area = (plot_width - left - right) * (plot_depth - front - back)
    if area <= 0:
        raise ValueError("setbacks leave no buildable area")
    w = [("living", "living", "Living", 22.0), ("kitchen", "kitchen", "Kitchen", 11.0), ("hall", "hall", "Hall", 9.0)]
    for i in range(1, bedrooms + 1):
        w.append((f"bed{i}", "bedroom", "Master Bed" if i == 1 else f"Bedroom {i}", 17.0 if i == 1 else 13.0))
    for i in range(1, bathrooms + 1):
        w.append((f"bath{i}", "bathroom", f"Bath {i}", 5.0 if i == 1 else 4.0))
    scale = area / sum(x[3] for x in w)
    rooms = [RoomSpec(id=i, type=t, name=n, target_area=round(wt * scale, 2)) for i, t, n, wt in w]
    rules = [AdjacencyRule(a="kitchen", b="living", kind="required"),
             AdjacencyRule(a="hall", b="living", kind="required"),
             AdjacencyRule(a="bed1", b="hall", kind="preferred", weight=0.5)]
    for k in range(1, min(bedrooms, bathrooms) + 1):
        rules.append(AdjacencyRule(a=f"bath{k}", b=f"bed{k}", kind="preferred", weight=1.0 if k == 1 else 0.6))
    for i in range(1, bedrooms + 1):
        rules.append(AdjacencyRule(a="kitchen", b=f"bed{i}", kind="prohibited"))
    return Requirements(
        plot_width=plot_width, plot_depth=plot_depth, setback_front=front, setback_back=back,
        setback_left=left, setback_right=right, budget=round(BUDGET_PER_M2 * area * budget_factor, 2),
        rooms=rooms, adjacency=rules,
        preferences=["ensuite_master", "open_kitchen", "living_front"] if preferences is None else preferences)
