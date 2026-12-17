"""Hybrid 2D/3D geometry, vector layers (`pycairo`), and premultiplied composition."""

from hce.hybrid2d.geometry2d import (
    billboard_world_matrix,
    create_image_plane,
    create_stroke_3d_mesh,
)
from hce.hybrid2d.layer2d import composite_hybrid_layers, render_2d_layer

__all__ = [
    "billboard_world_matrix",
    "composite_hybrid_layers",
    "create_image_plane",
    "create_stroke_3d_mesh",
    "render_2d_layer",
]
