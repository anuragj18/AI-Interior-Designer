"""Rasterise a layout to a semantic label map (the input format a GAN / diffusion model would use)."""
from __future__ import annotations

import numpy as np
import shapely

TYPE_CODE = {"living": 1, "kitchen": 2, "bedroom": 3, "bathroom": 4, "hall": 5}
CODE_TYPE = {v: k for k, v in TYPE_CODE.items()}


def rasterize(layout, res: int = 64) -> np.ndarray:
    """res x res uint8 map over the plot; 0 = outside rooms, 1..5 = room-type code. Row 0 is y=0."""
    req = layout.req
    xs = (np.arange(res) + 0.5) * req.plot_width / res
    ys = (np.arange(res) + 0.5) * req.plot_depth / res
    X, Y = np.meshgrid(xs, ys)
    out = np.zeros((res, res), dtype=np.uint8)
    for rid, poly in layout.polygons.items():
        out[shapely.contains_xy(poly, X, Y)] = TYPE_CODE[req.room(rid).type]
    return out


def to_rectangles(label_map: np.ndarray, plot_w: float, plot_d: float):
    """Bounding boxes of each label region: a crude vectorisation of a model's raster output."""
    res_y, res_x = label_map.shape
    boxes = {}
    for code, name in CODE_TYPE.items():
        ys, xs = np.nonzero(label_map == code)
        if len(xs):
            boxes[name] = (xs.min() * plot_w / res_x, ys.min() * plot_d / res_y,
                           (xs.max() + 1) * plot_w / res_x, (ys.max() + 1) * plot_d / res_y)
    return boxes
