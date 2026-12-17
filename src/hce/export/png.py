"""PNG frame export utilities."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from PIL import Image

from hce.core.errors import RenderError


def save_png(image: NDArray[np.uint8], path: str | Path) -> Path:
    """Save an (H, W, 4) uint8 RGBA image deterministically to PNG."""
    arr = np.ascontiguousarray(image, dtype=np.uint8)
    if arr.ndim != 3 or arr.shape[2] != 4:
        raise RenderError(f"Expected (H, W, 4) uint8 RGBA array for PNG export, got {arr.shape}")

    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(arr, mode="RGBA").save(target, format="PNG")
    except OSError as exc:
        raise RenderError(
            f"Failed to save PNG image to '{target}': {exc}",
            details={"path": str(target)},
        ) from exc
    return target
