"""Automated structural and visual quality validator for registered HCE assets."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from hce.assets.importer import load_mesh_file
from hce.assets.registry import load_asset_metadata
from hce.assets.schema import AssetIssue, AssetValidationReport


def validate_asset(
    asset_dir_or_meta: str | Path,
    *,
    max_triangles_warning: int = 50_000,
    max_texture_dim: int = 4096,
) -> AssetValidationReport:
    """Validate an asset's ``asset.json``, payload integrity, bounds, and alpha quality."""
    issues: list[AssetIssue] = []
    metrics: dict[str, Any] = {}

    try:
        meta, asset_dir = load_asset_metadata(asset_dir_or_meta)
    except Exception as exc:
        return AssetValidationReport(
            asset_id="unknown",
            asset_dir=str(Path(asset_dir_or_meta).resolve()),
            valid=False,
            issues=[AssetIssue(code="INVALID_METADATA", severity="error", message=str(exc))],
            metrics={},
        )

    primary_path = (asset_dir / meta.file).resolve()
    if not primary_path.exists():
        issues.append(
            AssetIssue(
                code="MISSING_PRIMARY_FILE",
                severity="error",
                message=f"Primary asset file does not exist: {meta.file}",
            )
        )
        return AssetValidationReport(
            asset_id=meta.id,
            asset_dir=str(asset_dir),
            valid=False,
            issues=issues,
            metrics=metrics,
        )

    # Verify declared auxiliary textures exist
    for rel_tex in meta.textures:
        tex_path = (asset_dir / rel_tex).resolve()
        if not tex_path.exists():
            issues.append(
                AssetIssue(
                    code="MISSING_TEXTURE",
                    severity="error",
                    message=f"Declared texture file does not exist: {rel_tex}",
                )
            )

    if meta.kind == "mesh":
        try:
            info = load_mesh_file(primary_path, pivot="origin")
            mesh = info.mesh
            bounds = mesh.bounds()
            dims = bounds.size
            metrics.update(
                {
                    "vertex_count": mesh.vertex_count,
                    "triangle_count": mesh.triangle_count,
                    "dimensions": [round(float(d), 4) for d in dims],
                    "min_y": round(float(bounds.min_point[1]), 4),
                    "had_normals": info.had_normals,
                    "had_uvs": info.had_uvs,
                }
            )
            if max(dims) <= 1e-6:
                issues.append(
                    AssetIssue(
                        code="DEGENERATE_BOUNDS",
                        severity="error",
                        message="Mesh bounding box has zero extent.",
                    )
                )
            if mesh.triangle_count > max_triangles_warning:
                issues.append(
                    AssetIssue(
                        code="HIGH_TRIANGLE_COUNT",
                        severity="warning",
                        message=(
                            f"Mesh has {mesh.triangle_count} triangles (recommended <= "
                            f"{max_triangles_warning} for local stylized rendering)."
                        ),
                    )
                )
            if not info.had_uvs:
                issues.append(
                    AssetIssue(
                        code="SYNTHESIZED_UVS",
                        severity="warning",
                        message=(
                            "Mesh source file lacked UV coordinates; "
                            "fallback UVs were generated."
                        ),
                    )
                )
            if meta.pivot == "bottom_center" and abs(float(bounds.min_point[1])) > 0.02:
                issues.append(
                    AssetIssue(
                        code="PIVOT_OFFSET_WARNING",
                        severity="warning",
                        message=(
                            f"Asset declares pivot='bottom_center' but min_y is "
                            f"{bounds.min_point[1]:.3f}m (expected ~0.0m)."
                        ),
                    )
                )
        except Exception as exc:
            issues.append(
                AssetIssue(
                    code="MESH_LOAD_FAILED",
                    severity="error",
                    message=f"Failed to load mesh '{meta.file}': {exc}",
                )
            )

    elif meta.kind in ("sprite", "backdrop", "texture"):
        try:
            img = Image.open(primary_path)
            w, h = img.size
            mode = img.mode
            metrics.update({"width": w, "height": h, "mode": mode})
            if w > max_texture_dim or h > max_texture_dim:
                issues.append(
                    AssetIssue(
                        code="OVERSIZED_IMAGE",
                        severity="warning",
                        message=(
                            f"Image resolution {w}x{h} exceeds recommended {max_texture_dim}px cap."
                        ),
                    )
                )

            rgba = np.asarray(img.convert("RGBA"), dtype=np.uint8)
            alpha = rgba[:, :, 3]
            if meta.kind == "sprite" and meta.alpha_mode in ("cutout", "blend"):
                transparent_mask = alpha < 16
                opaque_mask = alpha >= 16
                has_transparency = bool(np.any(transparent_mask))
                metrics["transparent_pct"] = round(float(np.mean(transparent_mask)) * 100.0, 2)
                if not has_transparency:
                    issues.append(
                        AssetIssue(
                            code="SPRITE_MISSING_ALPHA",
                            severity="warning",
                            message=(
                                "Sprite declares cutout/blend alpha_mode but contains no "
                                "transparent pixels. Run `hce asset cutout` to remove background."
                            ),
                        )
                    )
                elif np.any(opaque_mask):
                    # Detect bright white RGB halo on transparent pixels adjacent to opaque edges
                    padded_op = np.pad(opaque_mask, ((1, 1), (1, 1)), mode="constant")
                    adj_opaque = (
                        padded_op[:-2, 1:-1]
                        | padded_op[2:, 1:-1]
                        | padded_op[1:-1, :-2]
                        | padded_op[1:-1, 2:]
                    )
                    fringe_zone = transparent_mask & adj_opaque
                    if np.any(fringe_zone):
                        fringe_rgb = rgba[fringe_zone, :3]
                        bright_white = np.all(fringe_rgb >= 240, axis=1)
                        white_pct = float(np.mean(bright_white)) * 100.0
                        metrics["transparent_edge_white_pct"] = round(white_pct, 2)
                        if white_pct > 35.0:
                            issues.append(
                                AssetIssue(
                                    code="WHITE_ALPHA_FRINGE",
                                    severity="warning",
                                    message=(
                                        f"{white_pct:.1f}% of transparent silhouette border pixels "
                                        "have near-white RGB (240+); re-run `hce asset cutout`."
                                    ),
                                )
                            )
        except Exception as exc:
            issues.append(
                AssetIssue(
                    code="IMAGE_LOAD_FAILED",
                    severity="error",
                    message=f"Failed to load image '{meta.file}': {exc}",
                )
            )

    has_errors = any(issue.severity == "error" for issue in issues)
    return AssetValidationReport(
        asset_id=meta.id,
        asset_dir=str(asset_dir),
        valid=not has_errors,
        issues=issues,
        metrics=metrics,
    )
