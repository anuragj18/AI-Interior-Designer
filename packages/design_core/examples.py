"""Ready-made requirement sets, including the first-demonstration target."""
from .models import AdjacencyRule, Requirements, RoomSpec


def demo_20x15() -> Requirements:
    """20 m x 15 m plot; living, kitchen, two bedrooms, two bathrooms (+ hall).

    Target areas sum to the buildable envelope (16 m x 10 m = 160 m^2).
    """
    rooms = [
        RoomSpec(id="living", type="living", name="Living", target_area=44),
        RoomSpec(id="kitchen", type="kitchen", name="Kitchen", target_area=22),
        RoomSpec(id="bed1", type="bedroom", name="Master Bed", target_area=30),
        RoomSpec(id="bed2", type="bedroom", name="Bedroom 2", target_area=24),
        RoomSpec(id="bath1", type="bathroom", name="Bath 1", target_area=10),
        RoomSpec(id="bath2", type="bathroom", name="Bath 2", target_area=8),
        RoomSpec(id="hall", type="hall", name="Hall", target_area=22),
    ]
    adjacency = [
        AdjacencyRule(a="kitchen", b="living", kind="required"),
        AdjacencyRule(a="hall", b="living", kind="required"),
        AdjacencyRule(a="bath1", b="bed1", kind="preferred", weight=1.0),
        AdjacencyRule(a="bath2", b="bed2", kind="preferred", weight=0.6),
        AdjacencyRule(a="bed1", b="hall", kind="preferred", weight=0.5),
        AdjacencyRule(a="kitchen", b="bed1", kind="prohibited"),
        AdjacencyRule(a="kitchen", b="bed2", kind="prohibited"),
    ]
    return Requirements(
        plot_width=20, plot_depth=15, budget=185, rooms=rooms, adjacency=adjacency,
        preferences=["ensuite_master", "open_kitchen", "living_front"],
    )
