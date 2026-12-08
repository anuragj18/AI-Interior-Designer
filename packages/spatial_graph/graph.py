"""Spatial graphs (NetworkX): wall adjacency and door connectivity."""
from __future__ import annotations

import networkx as nx

from design_core.models import Layout
from geometry.ops import MIN_SHARED, shared_length


def adjacency_graph(layout: Layout) -> nx.Graph:
    """Nodes = rooms; edge when two rooms share any wall length (attr: length)."""
    G = nx.Graph()
    for rid in layout.polygons:
        G.add_node(rid, type=layout.req.room(rid).type)
    ids = list(layout.polygons)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            L = shared_length(layout.polygons[a], layout.polygons[b])
            if L > 1e-6:
                G.add_edge(a, b, length=L, usable=L >= MIN_SHARED)
    return G


def door_graph(layout: Layout) -> nx.Graph:
    """Nodes = rooms plus 'outside'; edges = doors."""
    G = nx.Graph()
    G.add_nodes_from(layout.polygons)
    G.add_node("outside")
    for d in layout.doors:
        G.add_edge(d.a, d.b, width=d.width, kind=d.kind)
    return G


def door_depths(layout: Layout) -> dict[str, int]:
    """Number of doors to pass from the outside to each reachable room."""
    G = door_graph(layout)
    return dict(nx.single_source_shortest_path_length(G, "outside"))
