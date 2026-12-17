# ADR-0004: Hybrid 2D/3D Composition and Stylized Line-Art Strategy

- **Status:** Accepted
- **Date:** 2026-12-17
- **Decision Makers:** Lead Architect & Project Owner

## Context

Hybrid 2D/3D composition and Grease Pencil-inspired stylized line art are core pillars of HCE (`PROJECT_SPEC.md` Sections 2 and 4.8). The engine must seamlessly combine 3D stylized geometry, 3D-space 2D sprites/image planes, crisp 3D ink contours, and 2D vector overlays without building a full 2D illustration application in the MVP.

## Decision

Implement a **two-zone Hybrid 2D/3D Architecture** with a unified linear premultiplied-alpha compositor:
1. **World-Space 2D (GPU Depth-Tested in Pass 2):**
   - Sprites/billboards and image planes render as textured quads in 3D space.
   - Grease Pencil-inspired 3D strokes render as camera-facing variable-width triangle ribbons directly in the 3D depth buffer so strokes naturally wrap around and occlude behind 3D geometry.
2. **Stylized 3D Line-Art (GPU Pass 3):**
   - Primary technique: fullscreen WGSL Roberts/Sobel edge detection over resolved `depth`, `normal`, and `object_id` buffers from Pass 2.
   - Optional secondary technique: per-object inverted-hull extrusion for hero comic/cartoon outlines.
3. **Screen-Space 2D Vector & Overlay Layers (`pycairo` + GPU Pass 4):**
   - Use **`pycairo`** (official statically linked Windows wheels for Python 3.13) to rasterize crisp 2D vector paths, strokes, shapes, framing bars, and typography into premultiplied RGBA layers (`background_2d`, `foreground_2d`).
   - Upload changed 2D layers to `wgpu` textures and composite in Pass 4 using premultiplied alpha blending (`ONE`, `ONE_MINUS_SRC_ALPHA`).

## Alternatives Considered

1. **Pillow (`ImageDraw`) Only for 2D Overlays:**
   - *Pros:* Already a dependency for PNG writing.
   - *Cons:* Raster-only drawing with poor anti-aliasing, weak stroke/cap/join/Bezier support; fails the crisp stylized line-art and vector overlay aesthetic.
2. **`skia-python` for 2D Layers:**
   - *Pros:* Extremely powerful 2D graphics engine.
   - *Cons:* Heavier binary footprint, sparser Python documentation, and occasional Windows wheel lag on newest Python releases compared to `pycairo`.
3. **Pure GPU 2D Vector Renderer from Scratch (Signed Distance Fields / Tessellation):**
   - *Pros:* Zero external 2D library.
   - *Cons:* High engineering complexity for curves, miters, text shaping, and clipping; violates the "smallest viable architecture" rule.

## Consequences

- **Positive:** Crisp resolution-independent 2D vector graphics and text on Windows out of the box; true 3D occlusion for sprites, image planes, and Grease Pencil ribbons; clean ink outlines on all 3D geometry.
- **Negative:** Requires careful `ARGB32` → `RGBA` channel swizzling and premultiplied alpha handling between `pycairo` and `wgpu`, plus caching static 2D layers so they are not needlessly re-rasterized every frame.
- **Mitigation:** Centralize `pycairo` → `wgpu` texture upload and dirty-flag caching inside `hce.hybrid2d.compositor` with automated pixel-level alpha-fringe tests.
