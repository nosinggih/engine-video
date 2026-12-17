"""Sprite alpha-cutout, border flood-fill removal, RGB defringing, and safe padding."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from PIL import Image

from hce.core.errors import AssetImportError


@dataclass(frozen=True, slots=True)
class CutoutOptions:
    """Configuration for deterministic sprite background removal and defringing."""

    bg_color: tuple[int, int, int] | None = None
    threshold: float = 42.0
    feather: float = 14.0
    pad_px: int = 4
    crop_tight: bool = True
    defringe_passes: int = 4
    defringe_color: tuple[int, int, int] | None = None
    flip_horizontal: bool = False


@dataclass(frozen=True, slots=True)
class CutoutResult:
    """Summary of a processed alpha-cutout sprite image."""

    output_path: Path
    width: int
    height: int
    aspect_ratio: float
    opaque_ratio: float
    bg_color_used: tuple[int, int, int]
    defringe_rgb_used: tuple[int, int, int]


def _estimate_corner_bg_color(rgb: NDArray[np.uint8]) -> tuple[int, int, int]:
    """Estimate background RGB color from the median of the four image corner patches."""
    h, w, _ = rgb.shape
    patch = max(1, min(8, h // 16, w // 16))
    corners = np.concatenate(
        [
            rgb[:patch, :patch].reshape(-1, 3),
            rgb[:patch, w - patch :].reshape(-1, 3),
            rgb[h - patch :, :patch].reshape(-1, 3),
            rgb[h - patch :, w - patch :].reshape(-1, 3),
        ],
        axis=0,
    )
    med = np.median(corners, axis=0)
    return (round(float(med[0])), round(float(med[1])), round(float(med[2])))


def _border_flood_fill_mask(candidate: NDArray[np.bool_]) -> NDArray[np.bool_]:
    """Return boolean mask of candidate pixels 4-connected to the image border.

    Uses a fast scanline flood-fill so 1024x1024 images finish in tens of milliseconds
    without needing scipy or recursion limits.
    """
    h, w = candidate.shape
    visited = np.zeros((h, w), dtype=np.bool_)
    stack: list[tuple[int, int]] = []

    # Seed from top/bottom rows and left/right columns
    for x in range(w):
        if candidate[0, x]:
            stack.append((0, x))
        if h > 1 and candidate[h - 1, x]:
            stack.append((h - 1, x))
    for y in range(1, h - 1):
        if candidate[y, 0]:
            stack.append((y, 0))
        if w > 1 and candidate[y, w - 1]:
            stack.append((y, w - 1))

    cand_list = candidate.tolist()
    vis_list = visited.tolist()

    while stack:
        y, x = stack.pop()
        if vis_list[y][x] or not cand_list[y][x]:
            continue
        # Expand scanline left and right
        row_cand = cand_list[y]
        row_vis = vis_list[y]
        x_left = x
        while x_left > 0 and row_cand[x_left - 1] and not row_vis[x_left - 1]:
            x_left -= 1
        x_right = x
        while x_right + 1 < w and row_cand[x_right + 1] and not row_vis[x_right + 1]:
            x_right += 1

        for cx in range(x_left, x_right + 1):
            row_vis[cx] = True

        # Queue contiguous runs on row above and row below
        for ny in (y - 1, y + 1):
            if 0 <= ny < h:
                nrow_cand = cand_list[ny]
                nrow_vis = vis_list[ny]
                in_run = False
                for cx in range(x_left, x_right + 1):
                    if nrow_cand[cx] and not nrow_vis[cx]:
                        if not in_run:
                            stack.append((ny, cx))
                            in_run = True
                    else:
                        in_run = False

    return np.asarray(vis_list, dtype=np.bool_)


def _defringe_rgba(
    rgba: NDArray[np.uint8],
    *,
    passes: int = 4,
    fallback_rgb: tuple[int, int, int] | None = None,
) -> tuple[NDArray[np.uint8], tuple[int, int, int]]:
    """Bleed opaque edge RGB into transparent pixels to prevent bilinear halo artifacts."""
    out = rgba.copy()
    alpha = out[:, :, 3]
    opaque_mask = alpha >= 16

    if fallback_rgb is None:
        if np.any(opaque_mask):
            mean_rgb = np.mean(out[opaque_mask, :3].astype(np.float64), axis=0)
            fallback_rgb = (
                round(float(mean_rgb[0])),
                round(float(mean_rgb[1])),
                round(float(mean_rgb[2])),
            )
        else:
            fallback_rgb = (128, 128, 128)

    # Start with known RGB on opaque pixels, unknown elsewhere
    known = opaque_mask.copy()
    rgb_work = out[:, :, :3].astype(np.float32)

    for _ in range(max(0, passes)):
        if np.all(known):
            break
        # 4-neighbor average of known pixels bled into immediately adjacent unknown pixels
        padded_rgb = np.pad(rgb_work, ((1, 1), (1, 1), (0, 0)), mode="edge")
        padded_known = np.pad(known.astype(np.float32), ((1, 1), (1, 1)), mode="constant")

        acc_rgb = np.zeros_like(rgb_work)
        acc_w = np.zeros(known.shape, dtype=np.float32)
        h_k, w_k = known.shape
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            w_slice = padded_known[1 + dy : 1 + dy + h_k, 1 + dx : 1 + dx + w_k]
            rgb_slice = padded_rgb[1 + dy : 1 + dy + h_k, 1 + dx : 1 + dx + w_k, :]
            acc_rgb += rgb_slice * w_slice[:, :, None]
            acc_w += w_slice

        fill_here = (~known) & (acc_w > 0.0)
        if not np.any(fill_here):
            break
        rgb_work[fill_here] = acc_rgb[fill_here] / acc_w[fill_here, None]
        known[fill_here] = True

    # Remaining far transparent pixels get fallback RGB so zero white pixels remain anywhere
    still_unknown = ~known
    if np.any(still_unknown):
        rgb_work[still_unknown, 0] = float(fallback_rgb[0])
        rgb_work[still_unknown, 1] = float(fallback_rgb[1])
        rgb_work[still_unknown, 2] = float(fallback_rgb[2])

    out[:, :, :3] = np.clip(np.rint(rgb_work), 0, 255).astype(np.uint8)
    return out, fallback_rgb


def process_sprite_cutout(
    input_path: str | Path,
    output_path: str | Path,
    options: CutoutOptions | None = None,
) -> CutoutResult:
    """Convert an image on a clean solid background into a defringed RGBA cutout sprite PNG.

    Steps:
    1. Load RGBA image and auto-detect corner background color (unless provided).
    2. Run border-connected flood-fill so interior bright highlights stay opaque.
    3. Apply smooth boundary alpha feathering.
    4. Optionally crop tightly to opaque bounds and add safe transparent border padding.
    5. Bleed opaque foreground RGB into transparent pixels to eliminate GPU white fringes.
    """
    opts = options if options is not None else CutoutOptions()
    src = Path(input_path)
    dst = Path(output_path)

    if not src.exists():
        raise AssetImportError(f"Sprite cutout input file does not exist: {src}")

    try:
        img = Image.open(src).convert("RGBA")
    except Exception as exc:
        raise AssetImportError(f"Failed to load image '{src}': {exc}") from exc

    if opts.flip_horizontal:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    arr = np.asarray(img, dtype=np.uint8).copy()
    rgb_f = arr[:, :, :3].astype(np.float32)

    bg_rgb = (
        opts.bg_color if opts.bg_color is not None else _estimate_corner_bg_color(arr[:, :, :3])
    )
    bg_vec = np.array(bg_rgb, dtype=np.float32).reshape(1, 1, 3)

    dist = np.linalg.norm(rgb_f - bg_vec, axis=2)
    # Candidate background pixels: within threshold OR already fully transparent
    candidate_bg = (dist <= opts.threshold) | (arr[:, :, 3] == 0)
    bg_mask = _border_flood_fill_mask(candidate_bg)

    new_alpha = arr[:, :, 3].astype(np.float32)
    new_alpha[bg_mask] = 0.0

    # Soft feather on non-background pixels immediately bordering the background mask
    if opts.feather > 0.0:
        padded_bg = np.pad(bg_mask, ((1, 1), (1, 1)), mode="constant", constant_values=True)
        near_bg = (
            padded_bg[:-2, 1:-1]
            | padded_bg[2:, 1:-1]
            | padded_bg[1:-1, :-2]
            | padded_bg[1:-1, 2:]
        )
        feather_band = (~bg_mask) & near_bg & (dist < opts.threshold + opts.feather)
        if np.any(feather_band):
            t = np.clip((dist[feather_band] - opts.threshold) / opts.feather, 0.0, 1.0)
            new_alpha[feather_band] = np.minimum(new_alpha[feather_band], t * 255.0)

    arr[:, :, 3] = np.clip(np.rint(new_alpha), 0, 255).astype(np.uint8)

    # Tight crop to opaque bounds
    if opts.crop_tight:
        ys, xs = np.where(arr[:, :, 3] > 8)
        if len(xs) > 0 and len(ys) > 0:
            y0, y1 = int(ys.min()), int(ys.max()) + 1
            x0, x1 = int(xs.min()), int(xs.max()) + 1
            arr = arr[y0:y1, x0:x1]

    # Safe transparent padding on all 4 sides
    pad = max(0, int(opts.pad_px))
    if pad > 0:
        h, w, _ = arr.shape
        padded = np.zeros((h + 2 * pad, w + 2 * pad, 4), dtype=np.uint8)
        padded[pad : pad + h, pad : pad + w] = arr
        arr = padded

    # Defringe transparent RGB channels
    arr, defringe_used = _defringe_rgba(
        arr,
        passes=opts.defringe_passes,
        fallback_rgb=opts.defringe_color,
    )

    dst.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, mode="RGBA").save(dst)

    out_h, out_w = arr.shape[0], arr.shape[1]
    opaque_ratio = float(np.mean(arr[:, :, 3] > 16))
    return CutoutResult(
        output_path=dst,
        width=out_w,
        height=out_h,
        aspect_ratio=out_w / max(out_h, 1),
        opaque_ratio=opaque_ratio,
        bg_color_used=bg_rgb,
        defringe_rgb_used=defringe_used,
    )
