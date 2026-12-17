"""Prepare Hybrid AI-painted assets (flood-fill alpha cutout foliage, backdrop, dirt texture)."""

from __future__ import annotations

from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image


def make_foliage_cutout(src: Path, dst: Path, dst_flip: Path) -> None:
    """Remove ONLY exterior pure-white background via border flood-fill (preserving white daisies!)."""
    with Image.open(src) as im:
        rgb = np.asarray(im.convert("RGB"), dtype=np.uint8)

    h, w, _ = rgb.shape
    # Pixels near-white (candidate background)
    is_white = (rgb[:, :, 0] > 236) & (rgb[:, :, 1] > 236) & (rgb[:, :, 2] > 236)

    bg = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()

    # Seed flood-fill from all 4 image edges
    for x in range(w):
        if is_white[0, x] and not bg[0, x]:
            bg[0, x] = True
            q.append((0, x))
        if is_white[h - 1, x] and not bg[h - 1, x]:
            bg[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if is_white[y, 0] and not bg[y, 0]:
            bg[y, 0] = True
            q.append((y, 0))
        if is_white[y, w - 1] and not bg[y, w - 1]:
            bg[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg[ny, nx] and is_white[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))

    # Also treat tiny interior white sky-holes between blades (very bright >= 248 and low saturation)
    # ONLY if above the flower zone or strongly neutral white? Better: check saturation < 6 & brightness > 246
    # Wait: daisy petals are warm off-white (~242-252) with slight shading; pure gaps are >= 250!
    max_c = rgb.max(axis=2)
    min_c = rgb.min(axis=2)
    pure_gap = (min_c >= 249) & ((max_c - min_c) <= 4)
    # Restrict interior pure_gap clearing to upper 65% where sky gaps appear between fern fronds
    gap_mask = bg.copy()
    gap_mask[: int(h * 0.72), :] |= pure_gap[: int(h * 0.72), :]

    # Defringe 2px edge touching transparent background so linear filtering never shows white fringes
    alpha = np.where(gap_mask, 0, 255).astype(np.uint8)
    for _ in range(2):
        zero_mask = alpha == 0
        padded_bg = np.pad(zero_mask, 1, mode="constant", constant_values=True)
        touches_bg = (
            padded_bg[:-2, 1:-1]
            | padded_bg[2:, 1:-1]
            | padded_bg[1:-1, :-2]
            | padded_bg[1:-1, 2:]
        )
        edge_bright = (~zero_mask) & touches_bg & (min_c > 175)
        alpha[edge_bright] = 0

    # Tint transparent pixel RGB to lush leaf green so GPU bilinear filtering never bleeds white!
    clean_rgb = rgb.copy()
    clean_rgb[alpha == 0] = np.array([68, 110, 42], dtype=np.uint8)
    rgba = np.dstack([clean_rgb, alpha])

    # Tight crop to visible foliage bounds, then add transparent top/left/right padding
    # (prevents texture repeat wrap from ever bleeding bottom opaque pixels to top edge!)
    ys, xs = np.where(alpha > 0)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    cropped = Image.fromarray(rgba[y0:y1, x0:x1], mode="RGBA").resize(
        (496, 360), Image.Resampling.LANCZOS
    )
    canvas = Image.new("RGBA", (512, 384), (68, 110, 42, 0))
    canvas.paste(cropped, (8, 16))
    dst.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dst, format="PNG")
    canvas.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(dst_flip, format="PNG")


def main() -> None:
    artifact_dir = Path(
        r"C:\Users\ACER\.gemini\antigravity\brain\2be24491-735f-42e2-9612-7d545e8698c1"
    )
    out_dir = Path(__file__).resolve().parent / "assets" / "hybrid_meadow"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Backdrop
    with Image.open(artifact_dir / "sunny_morning_backdrop_1797494267930.jpg") as im:
        im.convert("RGB").save(out_dir / "morning_backdrop.png", format="PNG")

    # 2. Dirt path texture
    with Image.open(artifact_dir / "rustic_country_dirt_path_texture_1797494270636.jpg") as im:
        im.convert("RGB").resize((512, 512), Image.Resampling.LANCZOS).save(
            out_dir / "dirt_path_tex.png", format="PNG"
        )

    # 3. Foliage cutout sprites (normal + flipped)
    make_foliage_cutout(
        artifact_dir / "meadow_foliage_sprite_1797494268589.jpg",
        out_dir / "foliage_clump.png",
        out_dir / "foliage_clump_flip.png",
    )
    print("Prepared hybrid meadow assets in:", out_dir)


if __name__ == "__main__":
    main()
