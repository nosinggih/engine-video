"""Procedural 3D modeling operators (extrude, bevel, lathe, loft) producing validated MeshData."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

from hce.core.errors import GeometryError
from hce.geometry.mesh import (
    MeshData,
    compute_smooth_normals,
    convert_to_flat_shaded,
    merge_meshes,
)

Point2D = tuple[float, float]
Point3D = tuple[float, float, float]


def _polygon_signed_area_2d(pts: list[tuple[float, float]]) -> float:
    """Return signed area of a 2D polygon (positive for CCW in standard XY)."""
    area = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        area += x0 * y1 - x1 * y0
    return 0.5 * area


def _point_in_triangle_2d(
    p: tuple[float, float],
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
) -> bool:
    """Return True if 2D point p lies strictly inside or on edges of CCW triangle (a, b, c)."""

    def _cross(o: tuple[float, float], u: tuple[float, float], v: tuple[float, float]) -> float:
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])

    c1 = _cross(a, b, p)
    c2 = _cross(b, c, p)
    c3 = _cross(c, a, p)
    return c1 >= -1e-10 and c2 >= -1e-10 and c3 >= -1e-10


def _ear_clip_triangulate(pts: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Triangulate a simple CCW 2D polygon using deterministic ear clipping."""
    n = len(pts)
    if n < 3:
        raise GeometryError("Polygon requires at least 3 vertices to triangulate")
    if n == 3:
        return [(0, 1, 2)]

    remaining = list(range(n))
    triangles: list[tuple[int, int, int]] = []
    max_iters = n * n + 4

    iters = 0
    while len(remaining) > 3 and iters < max_iters:
        iters += 1
        ear_found = False
        m = len(remaining)
        for i in range(m):
            i_prev = remaining[(i - 1) % m]
            i_curr = remaining[i]
            i_next = remaining[(i + 1) % m]
            a, b, c = pts[i_prev], pts[i_curr], pts[i_next]
            cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if cross <= 1e-10:
                continue  # reflex or collinear vertex

            contains_other = False
            for j in remaining:
                if j in (i_prev, i_curr, i_next):
                    continue
                if _point_in_triangle_2d(pts[j], a, b, c):
                    contains_other = True
                    break
            if not contains_other:
                triangles.append((i_prev, i_curr, i_next))
                remaining.pop(i)
                ear_found = True
                break

        if not ear_found:
            # Fallback fan for nearly-collinear degenerate polygons
            for i in range(1, len(remaining) - 1):
                triangles.append((remaining[0], remaining[i], remaining[i + 1]))
            return triangles

    if len(remaining) == 3:
        triangles.append((remaining[0], remaining[1], remaining[2]))
    return triangles


def _inset_polygon_2d(pts: list[tuple[float, float]], inset: float) -> list[tuple[float, float]]:
    """Offset a CCW 2D polygon inward along miter bisectors."""
    if inset <= 0.0:
        return list(pts)
    n = len(pts)
    result: list[tuple[float, float]] = []
    for i in range(n):
        p_prev = pts[(i - 1) % n]
        p_curr = pts[i]
        p_next = pts[(i + 1) % n]

        e1x, e1y = p_curr[0] - p_prev[0], p_curr[1] - p_prev[1]
        e2x, e2y = p_next[0] - p_curr[0], p_next[1] - p_curr[1]
        len1 = math.hypot(e1x, e1y)
        len2 = math.hypot(e2x, e2y)
        if len1 < 1e-10 or len2 < 1e-10:
            result.append(p_curr)
            continue

        # Inward normals for CCW polygon: (-ey, ex)
        n1x, n1y = -e1y / len1, e1x / len1
        n2x, n2y = -e2y / len2, e2x / len2
        bx, by = n1x + n2x, n1y + n2y
        blen = math.hypot(bx, by)
        if blen < 1e-10:
            result.append((p_curr[0] + n1x * inset, p_curr[1] + n1y * inset))
            continue

        bx /= blen
        by /= blen
        denom = max(0.35, bx * n1x + by * n1y)  # clamp sharp miter spikes
        dist = inset / denom
        result.append((p_curr[0] + bx * dist, p_curr[1] + by * dist))
    return result


def extrude_polygon(
    points_2d: Sequence[Point2D],
    depth: float = 1.0,
    *,
    cap_top: bool = True,
    cap_bottom: bool = True,
    bevel_width: float = 0.0,
    bevel_segments: int = 1,
    flat_shaded: bool = False,
) -> MeshData:
    """Extrude a 2D (x, z) polygon vertically along the Y axis into a 3D mesh.

    The polygon is placed in the XZ plane and extruded symmetrically over
    ``y in [-depth/2, +depth/2]``. Input polygons may be CW or CCW and may be concave.

    Args:
        points_2d: Ordered 2D (x, z) vertices (>= 3).
        depth: Extrusion height along the Y axis (> 0).
        cap_top: Whether to cap the +Y face.
        cap_bottom: Whether to cap the -Y face.
        bevel_width: Optional edge bevel radius along top & bottom rims (>= 0).
        bevel_segments: Number of angular steps for the bevel (>= 1).
        flat_shaded: If True, unshare vertices with crisp face normals.
    """
    if len(points_2d) < 3:
        raise GeometryError("extrude_polygon requires at least 3 2D points")
    if depth <= 0.0:
        raise GeometryError("extrude_polygon depth must be > 0")
    if bevel_width < 0.0:
        raise GeometryError("extrude_polygon bevel_width must be >= 0")
    if bevel_segments < 1:
        raise GeometryError("extrude_polygon bevel_segments must be >= 1")
    if bevel_width * 2.0 >= depth:
        raise GeometryError("extrude_polygon bevel_width must be less than depth / 2")

    # Work in 2D (u=x, v=-z) so CCW in (u, v) gives +Y outward cap normal in right-handed XZ
    uv_pts: list[tuple[float, float]] = [(float(p[0]), -float(p[1])) for p in points_2d]
    area = _polygon_signed_area_2d(uv_pts)
    if abs(area) < 1e-10:
        raise GeometryError("extrude_polygon input polygon has zero area")
    if area < 0.0:
        uv_pts.reverse()

    n = len(uv_pts)
    half_h = depth * 0.5

    # Build vertical profile rings (from bottom y=-half_h to top y=+half_h)
    rings_2d: list[list[tuple[float, float]]] = []
    ring_ys: list[float] = []

    if bevel_width > 0.0:
        # Bottom bevel: from y=-half_h (inset=bevel_width) to y=-half_h+bevel_width (inset=0)
        for s in range(bevel_segments + 1):
            theta = (math.pi * 0.5) * (s / bevel_segments)
            y = -half_h + bevel_width * (1.0 - math.cos(theta))
            inset = bevel_width * (1.0 - math.sin(theta))
            rings_2d.append(_inset_polygon_2d(uv_pts, inset))
            ring_ys.append(y)

        # Top bevel: from y=+half_h-bevel_width (inset=0) to y=+half_h (inset=bevel_width)
        for s in range(bevel_segments + 1):
            theta = (math.pi * 0.5) * (s / bevel_segments)
            y = (half_h - bevel_width) + bevel_width * math.sin(theta)
            inset = bevel_width * (1.0 - math.cos(theta))
            rings_2d.append(_inset_polygon_2d(uv_pts, inset))
            ring_ys.append(y)
    else:
        rings_2d.append(list(uv_pts))
        ring_ys.append(-half_h)
        rings_2d.append(list(uv_pts))
        ring_ys.append(half_h)

    # Compute perimeter arc lengths for clean side UVs
    cum_len = [0.0]
    for i in range(n):
        p0 = uv_pts[i]
        p1 = uv_pts[(i + 1) % n]
        cum_len.append(cum_len[-1] + math.hypot(p1[0] - p0[0], p1[1] - p0[1]))
    total_perim = max(cum_len[-1], 1e-8)

    # Bounding box for planar cap UVs
    xs = [p[0] for p in uv_pts]
    vs = [p[1] for p in uv_pts]
    min_x, max_x = min(xs), max(xs)
    min_v, max_v = min(vs), max(vs)
    span_x = max(max_x - min_x, 1e-8)
    span_v = max(max_v - min_v, 1e-8)

    parts: list[MeshData] = []

    # 1. Side walls (built as distinct quads per segment for crisp edge normals when unbeveled,
    #    or smoothly connected rings across bevels)
    num_rings = len(rings_2d)
    side_pos: list[list[float]] = []
    side_uv: list[list[float]] = []
    side_idx: list[list[int]] = []

    if bevel_width == 0.0:
        # Crisp flat side faces per edge
        for i in range(n):
            i_next = (i + 1) % n
            p0 = uv_pts[i]
            p1 = uv_pts[i_next]
            u0 = cum_len[i] / total_perim
            u1 = cum_len[i + 1] / total_perim
            base = len(side_pos)
            # Right-handed (x, y, z) where z = -v:
            # CCW outward: bottom_0 -> bottom_1 -> top_1 -> top_0
            side_pos.extend(
                [
                    [p0[0], -half_h, -p0[1]],
                    [p1[0], -half_h, -p1[1]],
                    [p1[0], half_h, -p1[1]],
                    [p0[0], half_h, -p0[1]],
                ]
            )
            side_uv.extend([[u0, 0.0], [u1, 0.0], [u1, 1.0], [u0, 1.0]])
            side_idx.append([base, base + 1, base + 2])
            side_idx.append([base, base + 2, base + 3])
    else:
        for r_idx in range(num_rings):
            ring = rings_2d[r_idx]
            y = ring_ys[r_idx]
            v_coord = (y + half_h) / depth
            for i in range(n + 1):
                p = ring[i % n]
                side_pos.append([p[0], y, -p[1]])
                side_uv.append([cum_len[i] / total_perim, v_coord])
        stride = n + 1
        for r_idx in range(num_rings - 1):
            for i in range(n):
                a = r_idx * stride + i
                b = r_idx * stride + i + 1
                c = (r_idx + 1) * stride + i + 1
                d = (r_idx + 1) * stride + i
                side_idx.append([a, b, c])
                side_idx.append([a, c, d])

    side_pos_arr = np.array(side_pos, dtype=np.float32)
    side_uv_arr = np.array(side_uv, dtype=np.float32)
    side_idx_arr = np.array(side_idx, dtype=np.uint32)
    side_nrm_arr = compute_smooth_normals(side_pos_arr, side_idx_arr)
    parts.append(
        MeshData(
            positions=side_pos_arr,
            normals=side_nrm_arr,
            uvs=side_uv_arr,
            indices=side_idx_arr,
        )
    )

    # 2. Top cap (+Y normal)
    if cap_top:
        top_ring = rings_2d[-1]
        cap_tris = _ear_clip_triangulate(top_ring)
        top_pos = np.array([[p[0], half_h, -p[1]] for p in top_ring], dtype=np.float32)
        top_nrm = np.tile(np.array([[0.0, 1.0, 0.0]], dtype=np.float32), (n, 1))
        top_uv = np.array(
            [[(p[0] - min_x) / span_x, (p[1] - min_v) / span_v] for p in top_ring],
            dtype=np.float32,
        )
        # In (x, -v) viewed from +Y, CCW in (x, v) is CCW in (x, -z) -> normal +Y
        top_idx = np.array(cap_tris, dtype=np.uint32)
        parts.append(MeshData(positions=top_pos, normals=top_nrm, uvs=top_uv, indices=top_idx))

    # 3. Bottom cap (-Y normal)
    if cap_bottom:
        bot_ring = rings_2d[0]
        cap_tris = _ear_clip_triangulate(bot_ring)
        bot_pos = np.array([[p[0], -half_h, -p[1]] for p in bot_ring], dtype=np.float32)
        bot_nrm = np.tile(np.array([[0.0, -1.0, 0.0]], dtype=np.float32), (n, 1))
        bot_uv = np.array(
            [[(p[0] - min_x) / span_x, (p[1] - min_v) / span_v] for p in bot_ring],
            dtype=np.float32,
        )
        # Reverse winding for -Y outward normal
        bot_idx = np.array([(t[0], t[2], t[1]) for t in cap_tris], dtype=np.uint32)
        parts.append(MeshData(positions=bot_pos, normals=bot_nrm, uvs=bot_uv, indices=bot_idx))

    mesh = merge_meshes(parts)
    return convert_to_flat_shaded(mesh) if flat_shaded else mesh


def _axis_bevel_samples(half_extent: float, radius: float, segments: int) -> list[float]:
    """Generate 1D sample positions on [-half_extent, +half_extent] clustered on bevel edges."""
    inner = half_extent - radius
    left: list[float] = []
    right: list[float] = []
    for s in range(segments + 1):
        t = s / segments
        # Use smooth cosine spacing across bevel margin so curved corners distribute evenly
        frac = 1.0 - math.cos(t * math.pi * 0.5)
        left.append(-half_extent + radius * frac)
        right.append(inner + radius * math.sin(t * math.pi * 0.5))
    if inner > 1e-7:
        return [*left, *right]
    # Pure sphere-like case when radius == half_extent
    return [*left[:-1], 0.0, *right[1:]]


def bevel_box(
    width: float = 1.0,
    height: float = 1.0,
    depth: float = 1.0,
    *,
    bevel_radius: float = 0.08,
    segments: int = 2,
    flat_shaded: bool = False,
) -> MeshData:
    """Create a watertight rounded/beveled box centered at origin with analytical normals.

    Args:
        width: Box width along X (> 0).
        height: Box height along Y (> 0).
        depth: Box depth along Z (> 0).
        bevel_radius: Corner/edge bevel radius (> 0 and < min(width, height, depth) / 2).
        segments: Number of arc subdivisions per bevel quadrant (>= 1).
        flat_shaded: If True, return flat-shaded low-poly facets.
    """
    if width <= 0.0 or height <= 0.0 or depth <= 0.0:
        raise GeometryError("bevel_box dimensions must all be > 0")
    if segments < 1:
        raise GeometryError("bevel_box segments must be >= 1")
    hx, hy, hz = width * 0.5, height * 0.5, depth * 0.5
    max_r = min(hx, hy, hz)
    if bevel_radius <= 0.0 or bevel_radius >= max_r:
        raise GeometryError(
            f"bevel_box bevel_radius must satisfy 0 < bevel_radius < {max_r:.4f}, "
            f"got {bevel_radius}"
        )

    r = bevel_radius
    ix, iy, iz = hx - r, hy - r, hz - r

    sx = _axis_bevel_samples(hx, r, segments)
    sy = _axis_bevel_samples(hy, r, segments)
    sz = _axis_bevel_samples(hz, r, segments)

    # 6 box faces: (u_samples, v_samples, point_builder, u_half, v_half)
    # Each face builder ensures CCW winding when viewed from outside.
    faces_spec: list[tuple[list[float], list[float], int, float]] = [
        # (u_axis_idx, v_axis_idx) encoded cleanly below
        (sx, sy, 2, +hz),  # +Z front: u=+X, v=+Y
        (sx, sy, 2, -hz),  # -Z back
        (sz, sy, 0, +hx),  # +X right
        (sz, sy, 0, -hx),  # -X left
        (sx, sz, 1, +hy),  # +Y top
        (sx, sz, 1, -hy),  # -Y bottom
    ]

    all_pos: list[list[float]] = []
    all_nrm: list[list[float]] = []
    all_uv: list[list[float]] = []
    all_idx: list[list[int]] = []

    def _project_rounded(px: float, py: float, pz: float) -> tuple[list[float], list[float]]:
        cx = max(-ix, min(ix, px))
        cy = max(-iy, min(iy, py))
        cz = max(-iz, min(iz, pz))
        dx, dy, dz = px - cx, py - cy, pz - cz
        length = math.sqrt(dx * dx + dy * dy + dz * dz)
        if length < 1e-12:
            return [px, py, pz], [0.0, 1.0, 0.0]
        nx, ny, nz = dx / length, dy / length, dz / length
        return [cx + nx * r, cy + ny * r, cz + nz * r], [nx, ny, nz]

    for face_idx, (u_arr, v_arr, _axis, fixed_val) in enumerate(faces_spec):
        nu = len(u_arr)
        nv = len(v_arr)
        base = len(all_pos)

        u_min, u_max = u_arr[0], u_arr[-1]
        v_min, v_max = v_arr[0], v_arr[-1]
        u_span = max(u_max - u_min, 1e-8)
        v_span = max(v_max - v_min, 1e-8)

        for iv in range(nv):
            vv = v_arr[iv]
            tv = (vv - v_min) / v_span
            for iu in range(nu):
                uu = u_arr[iu]
                tu = (uu - u_min) / u_span
                if face_idx == 0:  # +Z: u=+x, v=+y
                    px, py, pz = uu, vv, fixed_val
                elif face_idx == 1:  # -Z: u=-x, v=+y
                    px, py, pz = -uu, vv, fixed_val
                elif face_idx == 2:  # +X: u=-z, v=+y
                    px, py, pz = fixed_val, vv, -uu
                elif face_idx == 3:  # -X: u=+z, v=+y
                    px, py, pz = fixed_val, vv, uu
                elif face_idx == 4:  # +Y: u=+x, v=-z
                    px, py, pz = uu, fixed_val, -vv
                else:  # -Y: u=+x, v=+z
                    px, py, pz = uu, fixed_val, vv

                pos, nrm = _project_rounded(px, py, pz)
                all_pos.append(pos)
                all_nrm.append(nrm)
                all_uv.append([tu, tv])

        for iv in range(nv - 1):
            for iu in range(nu - 1):
                a = base + iv * nu + iu
                b = base + iv * nu + (iu + 1)
                c = base + (iv + 1) * nu + (iu + 1)
                d = base + (iv + 1) * nu + iu
                all_idx.append([a, b, c])
                all_idx.append([a, c, d])

    mesh = MeshData(
        positions=np.array(all_pos, dtype=np.float32),
        normals=np.array(all_nrm, dtype=np.float32),
        uvs=np.array(all_uv, dtype=np.float32),
        indices=np.array(all_idx, dtype=np.uint32),
    )
    return convert_to_flat_shaded(mesh) if flat_shaded else mesh


def lathe_profile(
    profile_ry: Sequence[Point2D],
    *,
    segments: int = 24,
    angle_deg: float = 360.0,
    flat_shaded: bool = False,
) -> MeshData:
    """Revolve a 2D ``(radius, y)`` profile around the +Y axis to create rotational geometry.

    Ideal for stylized wheels, tires, lanterns, vases, bottles, lamps, and tree trunks.

    Args:
        profile_ry: Sequence of ``(radius, y)`` pairs (>= 2 points, ``radius >= 0``).
        segments: Radial subdivision count around Y (>= 3).
        angle_deg: Sweep angle in degrees (``0 < angle_deg <= 360``).
        flat_shaded: If True, convert output to crisp flat-shaded facets.
    """
    if len(profile_ry) < 2:
        raise GeometryError("lathe_profile requires at least 2 (radius, y) points")
    if segments < 3:
        raise GeometryError("lathe_profile segments must be >= 3")
    if angle_deg <= 0.0 or angle_deg > 360.0:
        raise GeometryError("lathe_profile angle_deg must satisfy 0 < angle_deg <= 360")

    pts: list[tuple[float, float]] = []
    for r, y in profile_ry:
        if r < 0.0:
            raise GeometryError(f"lathe_profile radius must be >= 0, got {r}")
        pts.append((float(r), float(y)))

    if all(r <= 1e-8 for r, _ in pts):
        raise GeometryError("lathe_profile must have at least one point with radius > 0")

    # Compute arc-length V coordinate along the profile
    n_prof = len(pts)
    arc_v = [0.0]
    for i in range(n_prof - 1):
        dr = pts[i + 1][0] - pts[i][0]
        dy = pts[i + 1][1] - pts[i][1]
        arc_v.append(arc_v[-1] + math.hypot(dr, dy))
    total_v = max(arc_v[-1], 1e-8)

    # Profile tangent normals in the (r, y) plane: outward normal of (dr, dy) is (dy, -dr)
    # when profile goes bottom -> top (dy > 0 -> outward normal points +r).
    # If overall dy is negative (profile ordered top -> bottom), reverse so outward winding holds.
    if pts[-1][1] < pts[0][1]:
        pts.reverse()
        arc_v = [total_v - v for v in reversed(arc_v)]

    prof_nrm: list[tuple[float, float]] = []
    for i in range(n_prof):
        nr_sum, ny_sum = 0.0, 0.0
        if i > 0:
            dr = pts[i][0] - pts[i - 1][0]
            dy = pts[i][1] - pts[i - 1][1]
            length = math.hypot(dr, dy)
            if length > 1e-10:
                nr_sum += dy / length
                ny_sum += -dr / length
        if i < n_prof - 1:
            dr = pts[i + 1][0] - pts[i][0]
            dy = pts[i + 1][1] - pts[i][1]
            length = math.hypot(dr, dy)
            if length > 1e-10:
                nr_sum += dy / length
                ny_sum += -dr / length
        nlen = math.hypot(nr_sum, ny_sum)
        if nlen < 1e-10:
            prof_nrm.append((1.0, 0.0))
        else:
            prof_nrm.append((nr_sum / nlen, ny_sum / nlen))

    sweep_rad = math.radians(angle_deg)
    positions: list[list[float]] = []
    normals: list[list[float]] = []
    uvs: list[list[float]] = []
    indices: list[list[int]] = []

    for s in range(segments + 1):
        u = s / segments
        theta = u * sweep_rad
        cos_t = math.cos(theta)
        sin_t = math.sin(theta)
        for p_idx, (r, y) in enumerate(pts):
            # Right-handed Y-up: x = r*cos(theta), z = -r*sin(theta) so increasing theta is CCW
            positions.append([r * cos_t, y, -r * sin_t])
            nr, ny = prof_nrm[p_idx]
            if r <= 1e-8:
                # Pole normal along Y
                sign_y = -1.0 if ny < 0.0 else 1.0
                normals.append([0.0, sign_y, 0.0])
            else:
                normals.append([nr * cos_t, ny, -nr * sin_t])
            uvs.append([u, arc_v[p_idx] / total_v])

    for s in range(segments):
        for p_idx in range(n_prof - 1):
            a = s * n_prof + p_idx
            b = (s + 1) * n_prof + p_idx
            c = (s + 1) * n_prof + (p_idx + 1)
            d = s * n_prof + (p_idx + 1)
            r0 = pts[p_idx][0]
            r1 = pts[p_idx + 1][0]
            if r0 > 1e-8:
                indices.append([a, b, c])
            if r1 > 1e-8:
                indices.append([a, c, d])

    if not indices:
        raise GeometryError("lathe_profile produced zero non-degenerate triangles")

    mesh = MeshData(
        positions=np.array(positions, dtype=np.float32),
        normals=np.array(normals, dtype=np.float32),
        uvs=np.array(uvs, dtype=np.float32),
        indices=np.array(indices, dtype=np.uint32),
    )
    return convert_to_flat_shaded(mesh) if flat_shaded else mesh


def loft_profiles(
    profiles_3d: Sequence[Sequence[Point3D]],
    *,
    closed_ring: bool = True,
    closed_loft: bool = False,
    cap_ends: bool = True,
    flat_shaded: bool = False,
) -> MeshData:
    """Skin a 3D surface across an ordered sequence of 3D cross-section rings.

    Ideal for curved handlebars, bicycle tubes, organic trunks, ribbons, and banked roads.

    Args:
        profiles_3d: Sequence of >= 2 cross-section rings with identical point counts.
        closed_ring: If True, wraps the last point of each ring back to point 0.
        closed_loft: If True, connects the last ring back to ring 0 (torus/closed loop).
        cap_ends: If True (and ``closed_ring=True``, ``closed_loft=False``), caps start & end.
        flat_shaded: If True, return flat-shaded facets.
    """
    n_rings = len(profiles_3d)
    if n_rings < 2:
        raise GeometryError("loft_profiles requires at least 2 cross-section rings")
    ring_size = len(profiles_3d[0])
    min_pts = 3 if closed_ring else 2
    if ring_size < min_pts:
        raise GeometryError(
            f"loft_profiles requires at least {min_pts} points per ring, got {ring_size}"
        )
    for r_idx, ring in enumerate(profiles_3d):
        if len(ring) != ring_size:
            raise GeometryError(
                f"loft_profiles ring {r_idx} has {len(ring)} points; expected {ring_size}"
            )

    rings_arr = [np.asarray(ring, dtype=np.float64) for ring in profiles_3d]
    if closed_loft:
        rings_arr.append(rings_arr[0].copy())
    total_rings = len(rings_arr)

    # Compute V parameter along loft centroid spine
    centroids = [np.mean(r, axis=0) for r in rings_arr]
    spine_v = [0.0]
    for i in range(total_rings - 1):
        spine_v.append(spine_v[-1] + float(np.linalg.norm(centroids[i + 1] - centroids[i])))
    total_spine = max(spine_v[-1], 1e-8)

    u_steps = ring_size + 1 if closed_ring else ring_size
    positions: list[list[float]] = []
    uvs: list[list[float]] = []
    indices: list[list[int]] = []

    for r_idx, ring_np in enumerate(rings_arr):
        v_coord = spine_v[r_idx] / total_spine
        for i in range(u_steps):
            pt = ring_np[i % ring_size]
            positions.append([float(pt[0]), float(pt[1]), float(pt[2])])
            uvs.append([i / max(u_steps - 1, 1), v_coord])

    for r_idx in range(total_rings - 1):
        for i in range(u_steps - 1):
            a = r_idx * u_steps + i
            b = r_idx * u_steps + (i + 1)
            c = (r_idx + 1) * u_steps + (i + 1)
            d = (r_idx + 1) * u_steps + i
            indices.append([a, b, c])
            indices.append([a, c, d])

    pos_arr = np.array(positions, dtype=np.float32)
    uv_arr = np.array(uvs, dtype=np.float32)
    idx_arr = np.array(indices, dtype=np.uint32)
    nrm_arr = compute_smooth_normals(pos_arr, idx_arr)

    # For closed-ring tubes, ensure side normals face outward away from ring centroids
    if closed_ring:
        radial_dot_sum = 0.0
        for r_idx in range(total_rings):
            ring_c = centroids[r_idx]
            row_start = r_idx * u_steps
            for i in range(ring_size):
                v_idx = row_start + i
                rad = pos_arr[v_idx].astype(np.float64) - ring_c
                radial_dot_sum += float(np.dot(rad, nrm_arr[v_idx].astype(np.float64)))
        if radial_dot_sum < 0.0:
            idx_arr = idx_arr[:, [0, 2, 1]].copy()
            nrm_arr = compute_smooth_normals(pos_arr, idx_arr)

    parts: list[MeshData] = [
        MeshData(positions=pos_arr, normals=nrm_arr, uvs=uv_arr, indices=idx_arr)
    ]

    # Optional centroid-fan end caps for open tubes
    if closed_ring and not closed_loft and cap_ends:
        # Start cap (ring 0)
        start_ring = rings_arr[0]
        c0 = centroids[0]
        # Compute approximate cap normal from first ring vs spine direction
        spine_dir = centroids[1] - centroids[0]
        s_len = float(np.linalg.norm(spine_dir))
        cap0_n = (-spine_dir / s_len) if s_len > 1e-10 else np.array([0.0, -1.0, 0.0])

        cap0_pos = np.vstack([c0.reshape(1, 3), start_ring]).astype(np.float32)
        cap0_nrm = np.tile(cap0_n.astype(np.float32), (ring_size + 1, 1))
        cap0_uv = np.zeros((ring_size + 1, 2), dtype=np.float32)
        cap0_uv[0] = [0.5, 0.5]
        cap0_tris: list[list[int]] = []
        for i in range(ring_size):
            ang = 2.0 * math.pi * (i / ring_size)
            cap0_uv[i + 1] = [0.5 + 0.5 * math.cos(ang), 0.5 + 0.5 * math.sin(ang)]
            v1 = start_ring[i] - c0
            v2 = start_ring[(i + 1) % ring_size] - c0
            tri_n = np.cross(v1, v2)
            if float(np.dot(tri_n, cap0_n)) >= 0.0:
                cap0_tris.append([0, i + 1, ((i + 1) % ring_size) + 1])
            else:
                cap0_tris.append([0, ((i + 1) % ring_size) + 1, i + 1])
        parts.append(
            MeshData(
                positions=cap0_pos,
                normals=cap0_nrm,
                uvs=cap0_uv,
                indices=np.array(cap0_tris, dtype=np.uint32),
            )
        )

        # End cap (last ring)
        end_ring = rings_arr[-1]
        c1 = centroids[-1]
        spine_end = centroids[-1] - centroids[-2]
        e_len = float(np.linalg.norm(spine_end))
        cap1_n = (spine_end / e_len) if e_len > 1e-10 else np.array([0.0, 1.0, 0.0])

        cap1_pos = np.vstack([c1.reshape(1, 3), end_ring]).astype(np.float32)
        cap1_nrm = np.tile(cap1_n.astype(np.float32), (ring_size + 1, 1))
        cap1_uv = np.zeros((ring_size + 1, 2), dtype=np.float32)
        cap1_uv[0] = [0.5, 0.5]
        cap1_tris: list[list[int]] = []
        for i in range(ring_size):
            ang = 2.0 * math.pi * (i / ring_size)
            cap1_uv[i + 1] = [0.5 + 0.5 * math.cos(ang), 0.5 + 0.5 * math.sin(ang)]
            v1 = end_ring[i] - c1
            v2 = end_ring[(i + 1) % ring_size] - c1
            tri_n = np.cross(v1, v2)
            if float(np.dot(tri_n, cap1_n)) >= 0.0:
                cap1_tris.append([0, i + 1, ((i + 1) % ring_size) + 1])
            else:
                cap1_tris.append([0, ((i + 1) % ring_size) + 1, i + 1])
        parts.append(
            MeshData(
                positions=cap1_pos,
                normals=cap1_nrm,
                uvs=cap1_uv,
                indices=np.array(cap1_tris, dtype=np.uint32),
            )
        )

    mesh = merge_meshes(parts)
    return convert_to_flat_shaded(mesh) if flat_shaded else mesh
