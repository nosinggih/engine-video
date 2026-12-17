"""Pure-Python/NumPy 3D mesh importer (.obj, .glb, .gltf), normalizer, and minimal writers."""

from __future__ import annotations

import base64
import contextlib
import json
import math
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import numpy as np
from numpy.typing import NDArray

from hce.assets.schema import AssetMetadata, AssetPivot
from hce.core.errors import AssetImportError
from hce.core.math3d import Mat4Array, quat_to_matrix, translation_matrix
from hce.geometry.mesh import (
    Float32Array,
    MeshData,
    UInt32Array,
    compute_smooth_normals,
    convert_to_flat_shaded,
    merge_meshes,
    transform_mesh,
)

GLB_MAGIC = 0x46546C67  # "glTF"
GLB_VERSION = 2
GLB_CHUNK_JSON = 0x4E4F534A  # "JSON"
GLB_CHUNK_BIN = 0x004E4942  # "BIN\0"

_COMPONENT_DTYPES: dict[int, tuple[np.dtype[Any], int]] = {
    5120: (np.dtype("<i1"), 1),
    5121: (np.dtype("<u1"), 1),
    5122: (np.dtype("<i2"), 2),
    5123: (np.dtype("<u2"), 2),
    5125: (np.dtype("<u4"), 4),
    5126: (np.dtype("<f4"), 4),
}

_TYPE_COMPONENTS: dict[str, int] = {
    "SCALAR": 1,
    "VEC2": 2,
    "VEC3": 3,
    "VEC4": 4,
    "MAT2": 4,
    "MAT3": 9,
    "MAT4": 16,
}


@dataclass(frozen=True, slots=True)
class ImportedMeshInfo:
    """Normalized MeshData plus provenance diagnostics from an external 3D file."""

    mesh: MeshData
    source_path: Path
    source_format: Literal["obj", "glb", "gltf"]
    had_normals: bool
    had_uvs: bool
    dropped_degenerate_triangles: int = 0
    scale_applied: float = 1.0
    dimensions: tuple[float, float, float] = (0.0, 0.0, 0.0)
    base_color_hint: tuple[float, float, float, float] | None = None
    extracted_textures: list[Path] = field(default_factory=list)


def _synthesize_box_uvs(positions: Float32Array, normals: Float32Array) -> Float32Array:
    """Generate deterministic tri-planar fallback UVs in [0, 1] when a mesh lacks UVs."""
    mins = np.min(positions, axis=0)
    spans = np.maximum(np.max(positions, axis=0) - mins, 1e-6)
    norm_p = (positions - mins) / spans

    abs_n = np.abs(normals)
    uv = np.empty((positions.shape[0], 2), dtype=np.float32)

    use_x = (abs_n[:, 0] >= abs_n[:, 1]) & (abs_n[:, 0] >= abs_n[:, 2])
    use_y = (~use_x) & (abs_n[:, 1] >= abs_n[:, 2])
    use_z = (~use_x) & (~use_y)

    uv[use_x, 0] = norm_p[use_x, 2]
    uv[use_x, 1] = norm_p[use_x, 1]
    uv[use_y, 0] = norm_p[use_y, 0]
    uv[use_y, 1] = norm_p[use_y, 2]
    uv[use_z, 0] = norm_p[use_z, 0]
    uv[use_z, 1] = norm_p[use_z, 1]
    return uv


def _drop_degenerate_triangles(
    positions: Float32Array, indices: UInt32Array
) -> tuple[UInt32Array, int]:
    """Filter out triangles with zero area or repeated vertex indices."""
    v0 = positions[indices[:, 0]].astype(np.float64)
    v1 = positions[indices[:, 1]].astype(np.float64)
    v2 = positions[indices[:, 2]].astype(np.float64)
    cross = np.cross(v1 - v0, v2 - v0)
    area_sq = np.sum(cross * cross, axis=1)
    valid = area_sq > 1e-18
    dropped = int(np.sum(~valid))
    if not np.any(valid):
        raise AssetImportError("Imported mesh contains only degenerate zero-area triangles")
    return np.ascontiguousarray(indices[valid], dtype=np.uint32), dropped


def normalize_mesh(
    mesh: MeshData,
    *,
    up_axis: Literal["y", "z"] = "y",
    scale_factor: float = 1.0,
    target_height_m: float | None = None,
    pivot: AssetPivot = "bottom_center",
    flat_shaded: bool = False,
) -> tuple[MeshData, float, tuple[float, float, float]]:
    """Normalize coordinate axis, scale, and pivot of a MeshData deterministically.

    Returns ``(normalized_mesh, total_scale_applied, (width_x, height_y, depth_z))``.
    """
    if scale_factor <= 0.0:
        raise AssetImportError(f"scale_factor must be > 0, got {scale_factor}")
    if target_height_m is not None and target_height_m <= 0.0:
        raise AssetImportError(f"target_height_m must be > 0, got {target_height_m}")

    work = mesh

    # 1. Z-up to right-handed Y-up (-90 deg around X: (x, y, z) -> (x, z, -y))
    if up_axis == "z":
        rot_x = np.array(
            [
                [1.0, 0.0, 0.0, 0.0],
                [0.0, 0.0, 1.0, 0.0],
                [0.0, -1.0, 0.0, 0.0],
                [0.0, 0.0, 0.0, 1.0],
            ],
            dtype=np.float64,
        )
        work = transform_mesh(work, rot_x)

    # 2. Scale normalization
    bounds = work.bounds()
    size = bounds.size
    applied_scale = float(scale_factor)
    if target_height_m is not None:
        current_h = float(size[1])
        if current_h <= 1e-8:
            raise AssetImportError("Cannot scale mesh to target_height_m: mesh height is zero")
        applied_scale = float(target_height_m) / current_h

    if abs(applied_scale - 1.0) > 1e-9:
        scale_mat = np.diag([applied_scale, applied_scale, applied_scale, 1.0]).astype(np.float64)
        work = transform_mesh(work, scale_mat)

    # 3. Pivot alignment
    bounds = work.bounds()
    if pivot == "bottom_center":
        cx = 0.5 * (bounds.min_point[0] + bounds.max_point[0])
        cy = bounds.min_point[1]
        cz = 0.5 * (bounds.min_point[2] + bounds.max_point[2])
        work = transform_mesh(work, translation_matrix((-cx, -cy, -cz)))
    elif pivot == "center":
        c = bounds.center
        work = transform_mesh(work, translation_matrix((-c[0], -c[1], -c[2])))

    if flat_shaded:
        work = convert_to_flat_shaded(work)

    final_bounds = work.bounds()
    dims = final_bounds.size
    return work, applied_scale, (float(dims[0]), float(dims[1]), float(dims[2]))


def _parse_obj_index(token: str, count: int) -> int | None:
    if not token:
        return None
    idx = int(token)
    resolved = count + idx if idx < 0 else idx - 1
    if resolved < 0 or resolved >= count:
        raise AssetImportError(f"OBJ index {token} out of range for count {count}")
    return resolved


def _load_obj_raw(path: Path) -> tuple[MeshData, bool, bool, int]:
    """Parse a Wavefront .obj file into raw MeshData."""
    verts: list[tuple[float, float, float]] = []
    texcoords: list[tuple[float, float]] = []
    normals: list[tuple[float, float, float]] = []

    out_pos: list[tuple[float, float, float]] = []
    out_uv: list[tuple[float, float]] = []
    out_nrm: list[tuple[float, float, float]] = []
    out_tris: list[tuple[int, int, int]] = []
    vert_cache: dict[tuple[int, int | None, int | None], int] = {}

    saw_any_uv = False
    saw_any_normal = False

    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        raise AssetImportError(f"Failed to read OBJ file '{path}': {exc}") from exc

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        tag = parts[0]
        if tag == "v" and len(parts) >= 4:
            verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif tag == "vt" and len(parts) >= 3:
            texcoords.append((float(parts[1]), float(parts[2])))
        elif tag == "vn" and len(parts) >= 4:
            normals.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif tag == "f" and len(parts) >= 4:
            face_v_ids: list[int] = []
            for tok in parts[1:]:
                comps = tok.split("/")
                vi = _parse_obj_index(comps[0], len(verts))
                if vi is None:
                    raise AssetImportError(f"OBJ face missing vertex index in '{tok}'")
                ti = _parse_obj_index(comps[1], len(texcoords)) if len(comps) > 1 else None
                ni = _parse_obj_index(comps[2], len(normals)) if len(comps) > 2 else None
                if ti is not None:
                    saw_any_uv = True
                if ni is not None:
                    saw_any_normal = True

                key = (vi, ti, ni)
                cached = vert_cache.get(key)
                if cached is None:
                    cached = len(out_pos)
                    vert_cache[key] = cached
                    out_pos.append(verts[vi])
                    out_uv.append(texcoords[ti] if ti is not None else (0.0, 0.0))
                    out_nrm.append(normals[ni] if ni is not None else (0.0, 0.0, 0.0))
                face_v_ids.append(cached)

            # Fan triangulation for triangles, quads, and convex n-gons
            for k in range(1, len(face_v_ids) - 1):
                out_tris.append((face_v_ids[0], face_v_ids[k], face_v_ids[k + 1]))

    if not out_pos or not out_tris:
        raise AssetImportError(f"OBJ file '{path}' contains no triangle faces")

    pos_arr = np.asarray(out_pos, dtype=np.float32)
    idx_arr, dropped = _drop_degenerate_triangles(pos_arr, np.asarray(out_tris, dtype=np.uint32))

    if saw_any_normal:
        nrm_arr = np.asarray(out_nrm, dtype=np.float32)
        lengths = np.linalg.norm(nrm_arr, axis=1, keepdims=True)
        missing_n = lengths[:, 0] < 1e-6
        if np.any(missing_n):
            computed = compute_smooth_normals(pos_arr, idx_arr)
            nrm_arr[missing_n] = computed[missing_n]
            lengths = np.linalg.norm(nrm_arr, axis=1, keepdims=True)
        safe = np.where(lengths > 1e-8, lengths, 1.0)
        nrm_arr = (nrm_arr / safe).astype(np.float32)
    else:
        nrm_arr = compute_smooth_normals(pos_arr, idx_arr)

    if saw_any_uv:
        uv_arr = np.asarray(out_uv, dtype=np.float32)
    else:
        uv_arr = _synthesize_box_uvs(pos_arr, nrm_arr)

    mesh = MeshData(positions=pos_arr, normals=nrm_arr, uvs=uv_arr, indices=idx_arr)
    return mesh, saw_any_normal, saw_any_uv, dropped


def _decode_gltf_buffers(
    gltf: dict[str, Any], base_dir: Path, bin_chunk: bytes | None
) -> list[bytes]:
    buffers_meta = gltf.get("buffers", [])
    resolved: list[bytes] = []
    for idx, buf in enumerate(buffers_meta):
        uri = buf.get("uri")
        if uri is None:
            if idx == 0 and bin_chunk is not None:
                resolved.append(bin_chunk)
            else:
                raise AssetImportError(f"glTF buffer {idx} missing URI and no BIN chunk present")
        elif isinstance(uri, str) and uri.startswith("data:"):
            comma = uri.find(",")
            if comma < 0:
                raise AssetImportError(f"Malformed data URI in glTF buffer {idx}")
            resolved.append(base64.b64decode(uri[comma + 1 :]))
        elif isinstance(uri, str):
            buf_path = (base_dir / uri).resolve()
            if not buf_path.exists():
                raise AssetImportError(f"glTF external buffer not found: {buf_path}")
            resolved.append(buf_path.read_bytes())
        else:
            raise AssetImportError(f"Invalid URI in glTF buffer {idx}")
    return resolved


def _read_gltf_accessor(
    gltf: dict[str, Any], buffers: list[bytes], accessor_index: int
) -> NDArray[Any]:
    accessors = gltf.get("accessors", [])
    if accessor_index < 0 or accessor_index >= len(accessors):
        raise AssetImportError(f"glTF accessor index {accessor_index} out of range")
    acc = accessors[accessor_index]
    comp_type = int(acc["componentType"])
    acc_type = str(acc["type"])
    count = int(acc["count"])
    if comp_type not in _COMPONENT_DTYPES or acc_type not in _TYPE_COMPONENTS:
        raise AssetImportError(f"Unsupported glTF accessor format: {comp_type} / {acc_type}")

    dtype, comp_bytes = _COMPONENT_DTYPES[comp_type]
    num_comps = _TYPE_COMPONENTS[acc_type]
    elem_bytes = comp_bytes * num_comps

    bv_index = acc.get("bufferView")
    if bv_index is None:
        arr = np.zeros((count, num_comps), dtype=dtype)
        return arr.reshape(count) if num_comps == 1 else arr

    bv = gltf["bufferViews"][int(bv_index)]
    buf = buffers[int(bv["buffer"])]
    offset = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    stride = int(bv.get("byteStride", 0))

    if stride == 0 or stride == elem_bytes:
        end = offset + count * elem_bytes
        if end > len(buf):
            raise AssetImportError(f"glTF accessor {accessor_index} exceeds buffer bounds")
        arr = np.frombuffer(buf, dtype=dtype, count=count * num_comps, offset=offset).copy()
        arr = arr.reshape((count, num_comps))
    else:
        arr = np.empty((count, num_comps), dtype=dtype)
        for i in range(count):
            pos = offset + i * stride
            if pos + elem_bytes > len(buf):
                raise AssetImportError(f"glTF strided accessor {accessor_index} exceeds buffer")
            arr[i] = np.frombuffer(buf, dtype=dtype, count=num_comps, offset=pos)

    if acc.get("normalized", False):
        if comp_type == 5121:  # u8
            arr = arr.astype(np.float32) / 255.0
        elif comp_type == 5123:  # u16
            arr = arr.astype(np.float32) / 65535.0
        elif comp_type == 5120:  # i8
            arr = np.maximum(arr.astype(np.float32) / 127.0, -1.0)
        elif comp_type == 5122:  # i16
            arr = np.maximum(arr.astype(np.float32) / 32767.0, -1.0)

    return arr.reshape(count) if num_comps == 1 else arr


def _node_local_matrix(node: dict[str, Any]) -> Mat4Array:
    if "matrix" in node:
        raw = np.asarray(node["matrix"], dtype=np.float64)
        if raw.shape != (16,):
            raise AssetImportError("glTF node matrix must have 16 floats")
        # glTF matrices are column-major; transpose to HCE row-major convention
        return raw.reshape((4, 4)).T.copy()

    t = node.get("translation", [0.0, 0.0, 0.0])
    r = node.get("rotation", [0.0, 0.0, 0.0, 1.0])  # [x, y, z, w]
    s = node.get("scale", [1.0, 1.0, 1.0])

    t_mat = translation_matrix((float(t[0]), float(t[1]), float(t[2])))
    # Both glTF 2.0 and HCE quat_to_matrix use [x, y, z, w] order
    r_mat = quat_to_matrix(np.array([float(r[0]), float(r[1]), float(r[2]), float(r[3])]))
    s_mat = np.diag([float(s[0]), float(s[1]), float(s[2]), 1.0]).astype(np.float64)
    return (t_mat @ r_mat @ s_mat).astype(np.float64)


def _extract_gltf_textures(
    gltf: dict[str, Any], buffers: list[bytes], base_dir: Path, extract_dir: Path
) -> list[Path]:
    extracted: list[Path] = []
    images = gltf.get("images", [])
    if not images:
        return extracted
    extract_dir.mkdir(parents=True, exist_ok=True)
    for idx, img in enumerate(images):
        mime = str(img.get("mimeType", "image/png"))
        ext = ".jpg" if "jpeg" in mime or "jpg" in mime else ".png"
        name = str(img.get("name") or f"texture_{idx:02d}")
        safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
        out_path = extract_dir / f"{safe_name}{ext}"

        if "bufferView" in img:
            bv = gltf["bufferViews"][int(img["bufferView"])]
            buf = buffers[int(bv["buffer"])]
            off = int(bv.get("byteOffset", 0))
            length = int(bv["byteLength"])
            out_path.write_bytes(buf[off : off + length])
            extracted.append(out_path)
        elif "uri" in img and isinstance(img["uri"], str):
            uri = img["uri"]
            if uri.startswith("data:"):
                comma = uri.find(",")
                if comma >= 0:
                    out_path.write_bytes(base64.b64decode(uri[comma + 1 :]))
                    extracted.append(out_path)
            else:
                src_img = (base_dir / uri).resolve()
                if src_img.exists():
                    out_path = extract_dir / src_img.name
                    out_path.write_bytes(src_img.read_bytes())
                    extracted.append(out_path)
    return extracted


def _load_gltf_raw(
    path: Path,
    *,
    is_glb: bool,
    extract_textures_dir: Path | None = None,
) -> tuple[MeshData, bool, bool, int, tuple[float, float, float, float] | None, list[Path]]:
    """Parse a glTF 2.0 (.glb or .gltf) file into raw combined MeshData."""
    bin_chunk: bytes | None = None
    if is_glb:
        raw = path.read_bytes()
        if len(raw) < 20:
            raise AssetImportError(f"GLB file '{path}' is truncated")
        magic, version, _total_len = struct.unpack_from("<III", raw, 0)
        if magic != GLB_MAGIC or version != GLB_VERSION:
            raise AssetImportError(f"File '{path}' is not a valid glTF 2.0 GLB")
        offset = 12
        gltf_json: dict[str, Any] | None = None
        while offset + 8 <= len(raw):
            chunk_len, chunk_type = struct.unpack_from("<II", raw, offset)
            offset += 8
            chunk_data = raw[offset : offset + chunk_len]
            offset += chunk_len
            if chunk_type == GLB_CHUNK_JSON:
                gltf_json = json.loads(chunk_data.decode("utf-8"))
            elif chunk_type == GLB_CHUNK_BIN:
                bin_chunk = chunk_data
        if gltf_json is None:
            raise AssetImportError(f"GLB file '{path}' is missing JSON chunk")
    else:
        try:
            gltf_json = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise AssetImportError(f"Failed to parse glTF JSON '{path}': {exc}") from exc

    buffers = _decode_gltf_buffers(gltf_json, path.parent, bin_chunk)
    meshes_meta = gltf_json.get("meshes", [])
    if not meshes_meta:
        raise AssetImportError(f"glTF file '{path}' contains no meshes")

    # Collect (mesh_index, world_matrix) pairs from scene graph
    nodes = gltf_json.get("nodes", [])
    mesh_instances: list[tuple[int, Mat4Array]] = []

    if nodes:
        scenes = gltf_json.get("scenes", [])
        scene_idx = int(gltf_json.get("scene", 0))
        if scenes and 0 <= scene_idx < len(scenes):
            root_nodes = [int(n) for n in scenes[scene_idx].get("nodes", [])]
        else:
            child_set: set[int] = set()
            for n in nodes:
                for c in n.get("children", []):
                    child_set.add(int(c))
            root_nodes = [i for i in range(len(nodes)) if i not in child_set]

        def _visit(node_idx: int, parent_mat: Mat4Array) -> None:
            node = nodes[node_idx]
            world_mat = (parent_mat @ _node_local_matrix(node)).astype(np.float64)
            if "mesh" in node:
                mesh_instances.append((int(node["mesh"]), world_mat))
            for child_idx in node.get("children", []):
                _visit(int(child_idx), world_mat)

        ident = np.eye(4, dtype=np.float64)
        for root_idx in root_nodes:
            _visit(root_idx, ident)

    if not mesh_instances:
        ident = np.eye(4, dtype=np.float64)
        mesh_instances = [(i, ident) for i in range(len(meshes_meta))]

    parts: list[MeshData] = []
    all_had_normals = True
    all_had_uvs = True
    total_dropped = 0
    base_color_hint: tuple[float, float, float, float] | None = None

    materials = gltf_json.get("materials", [])

    for mesh_idx, world_mat in mesh_instances:
        mesh_def = meshes_meta[mesh_idx]
        for prim in mesh_def.get("primitives", []):
            mode = int(prim.get("mode", 4))
            if mode not in (4, 5, 6):
                continue  # skip non-triangle primitives (points/lines)
            attrs = prim.get("attributes", {})
            if "POSITION" not in attrs:
                continue

            pos_arr = _read_gltf_accessor(gltf_json, buffers, int(attrs["POSITION"])).astype(
                np.float32
            )
            n_verts = pos_arr.shape[0]

            if "indices" in prim:
                raw_idx = _read_gltf_accessor(gltf_json, buffers, int(prim["indices"])).astype(
                    np.uint32
                )
            else:
                raw_idx = np.arange(n_verts, dtype=np.uint32)

            if mode == 4:
                tri_count = len(raw_idx) // 3
                if tri_count == 0:
                    continue
                idx_arr = raw_idx[: tri_count * 3].reshape((tri_count, 3))
            elif mode == 5:  # TRIANGLE_STRIP
                tris = []
                for k in range(len(raw_idx) - 2):
                    if k % 2 == 0:
                        tris.append((raw_idx[k], raw_idx[k + 1], raw_idx[k + 2]))
                    else:
                        tris.append((raw_idx[k + 1], raw_idx[k], raw_idx[k + 2]))
                idx_arr = np.asarray(tris, dtype=np.uint32)
            else:  # TRIANGLE_FAN
                tris = [
                    (raw_idx[0], raw_idx[k], raw_idx[k + 1]) for k in range(1, len(raw_idx) - 1)
                ]
                idx_arr = np.asarray(tris, dtype=np.uint32)

            idx_arr, dropped = _drop_degenerate_triangles(pos_arr, idx_arr)
            total_dropped += dropped

            if "NORMAL" in attrs:
                nrm_arr = _read_gltf_accessor(gltf_json, buffers, int(attrs["NORMAL"])).astype(
                    np.float32
                )
            else:
                all_had_normals = False
                nrm_arr = compute_smooth_normals(pos_arr, idx_arr)

            if "TEXCOORD_0" in attrs:
                uv_arr = _read_gltf_accessor(gltf_json, buffers, int(attrs["TEXCOORD_0"])).astype(
                    np.float32
                )
            else:
                all_had_uvs = False
                uv_arr = _synthesize_box_uvs(pos_arr, nrm_arr)

            part = MeshData(positions=pos_arr, normals=nrm_arr, uvs=uv_arr, indices=idx_arr)
            part = transform_mesh(part, world_mat)
            parts.append(part)

            if base_color_hint is None and "material" in prim:
                mat_idx = int(prim["material"])
                if 0 <= mat_idx < len(materials):
                    pbr = materials[mat_idx].get("pbrMetallicRoughness", {})
                    bcf = pbr.get("baseColorFactor")
                    if isinstance(bcf, list) and len(bcf) == 4:
                        base_color_hint = (
                            float(bcf[0]),
                            float(bcf[1]),
                            float(bcf[2]),
                            float(bcf[3]),
                        )

    if not parts:
        raise AssetImportError(f"glTF file '{path}' yielded zero triangle primitives")

    extracted_tex = (
        _extract_gltf_textures(gltf_json, buffers, path.parent, extract_textures_dir)
        if extract_textures_dir is not None
        else []
    )

    combined = merge_meshes(parts)
    return combined, all_had_normals, all_had_uvs, total_dropped, base_color_hint, extracted_tex


def load_mesh_file(
    file_path: str | Path,
    *,
    up_axis: Literal["y", "z"] = "y",
    scale_factor: float = 1.0,
    target_height_m: float | None = None,
    pivot: AssetPivot = "origin",
    flat_shaded: bool = False,
    extract_textures_dir: Path | None = None,
) -> ImportedMeshInfo:
    """Load and normalize an external ``.obj``, ``.glb``, or ``.gltf`` mesh file."""
    path = Path(file_path).resolve()
    if not path.exists():
        raise AssetImportError(f"Mesh file not found: {path}")

    ext = path.suffix.lower()
    base_color_hint: tuple[float, float, float, float] | None = None
    extracted_textures: list[Path] = []

    if ext == ".obj":
        fmt: Literal["obj", "glb", "gltf"] = "obj"
        raw_mesh, had_nrm, had_uv, dropped = _load_obj_raw(path)
    elif ext == ".glb":
        fmt = "glb"
        (
            raw_mesh,
            had_nrm,
            had_uv,
            dropped,
            base_color_hint,
            extracted_textures,
        ) = _load_gltf_raw(path, is_glb=True, extract_textures_dir=extract_textures_dir)
    elif ext == ".gltf":
        fmt = "gltf"
        (
            raw_mesh,
            had_nrm,
            had_uv,
            dropped,
            base_color_hint,
            extracted_textures,
        ) = _load_gltf_raw(path, is_glb=False, extract_textures_dir=extract_textures_dir)
    else:
        raise AssetImportError(
            f"Unsupported mesh format '{ext}' for '{path}'. Supported formats: .obj, .glb, .gltf"
        )

    norm_mesh, applied_scale, dims = normalize_mesh(
        raw_mesh,
        up_axis=up_axis,
        scale_factor=scale_factor,
        target_height_m=target_height_m,
        pivot=pivot,
        flat_shaded=flat_shaded,
    )

    return ImportedMeshInfo(
        mesh=norm_mesh,
        source_path=path,
        source_format=fmt,
        had_normals=had_nrm,
        had_uvs=had_uv,
        dropped_degenerate_triangles=dropped,
        scale_applied=applied_scale,
        dimensions=dims,
        base_color_hint=base_color_hint,
        extracted_textures=extracted_textures,
    )


def write_glb_mesh(
    mesh: MeshData,
    output_path: str | Path,
    *,
    name: str = "hce_mesh",
    base_color: tuple[float, float, float, float] | None = None,
) -> Path:
    """Serialize a ``MeshData`` into a self-contained binary glTF 2.0 (``.glb``) file."""
    dst = Path(output_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    pos = np.ascontiguousarray(mesh.positions, dtype="<f4")
    nrm = np.ascontiguousarray(mesh.normals, dtype="<f4")
    uv = np.ascontiguousarray(mesh.uvs, dtype="<f4")
    idx = np.ascontiguousarray(mesh.indices.reshape(-1), dtype="<u4")

    pos_bytes = pos.tobytes()
    nrm_bytes = nrm.tobytes()
    uv_bytes = uv.tobytes()
    idx_bytes = idx.tobytes()

    bin_parts = [pos_bytes, nrm_bytes, uv_bytes, idx_bytes]
    offsets: list[int] = []
    cur = 0
    for part in bin_parts:
        offsets.append(cur)
        cur += len(part)
    bin_blob = b"".join(bin_parts)
    # Pad BIN chunk to 4-byte boundary with zeros
    bin_pad = (4 - (len(bin_blob) % 4)) % 4
    bin_blob += b"\x00" * bin_pad

    pos_min = [float(x) for x in np.min(pos, axis=0)]
    pos_max = [float(x) for x in np.max(pos, axis=0)]

    gltf_dict: dict[str, Any] = {
        "asset": {"version": "2.0", "generator": "Hybrid Cinematic Engine"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": name, "mesh": 0}],
        "meshes": [
            {
                "name": name,
                "primitives": [
                    {
                        "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                        "indices": 3,
                        "mode": 4,
                    }
                ],
            }
        ],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": offsets[0], "byteLength": len(pos_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": offsets[1], "byteLength": len(nrm_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": offsets[2], "byteLength": len(uv_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": offsets[3], "byteLength": len(idx_bytes), "target": 34963},
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": int(pos.shape[0]),
                "type": "VEC3",
                "min": pos_min,
                "max": pos_max,
            },
            {
                "bufferView": 1,
                "componentType": 5126,
                "count": int(nrm.shape[0]),
                "type": "VEC3",
            },
            {
                "bufferView": 2,
                "componentType": 5126,
                "count": int(uv.shape[0]),
                "type": "VEC2",
            },
            {
                "bufferView": 3,
                "componentType": 5125,
                "count": int(idx.shape[0]),
                "type": "SCALAR",
            },
        ],
    }

    if base_color is not None:
        gltf_dict["materials"] = [
            {"name": f"{name}_mat", "pbrMetallicRoughness": {"baseColorFactor": list(base_color)}}
        ]
        gltf_dict["meshes"][0]["primitives"][0]["material"] = 0

    json_bytes = json.dumps(gltf_dict, separators=(",", ":")).encode("utf-8")
    json_pad = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b" " * json_pad

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    header = struct.pack("<III", GLB_MAGIC, GLB_VERSION, total_len)
    chunk0 = struct.pack("<II", len(json_bytes), GLB_CHUNK_JSON) + json_bytes
    chunk1 = struct.pack("<II", len(bin_blob), GLB_CHUNK_BIN) + bin_blob

    dst.write_bytes(header + chunk0 + chunk1)
    return dst


def write_obj_mesh(mesh: MeshData, output_path: str | Path, *, name: str = "hce_mesh") -> Path:
    """Serialize a ``MeshData`` to a Wavefront ``.obj`` file."""
    dst = Path(output_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# Exported by Hybrid Cinematic Engine\no {name}"]
    for p in mesh.positions:
        lines.append(f"v {p[0]:.6f} {p[1]:.6f} {p[2]:.6f}")
    for uv in mesh.uvs:
        lines.append(f"vt {uv[0]:.6f} {uv[1]:.6f}")
    for n in mesh.normals:
        lines.append(f"vn {n[0]:.6f} {n[1]:.6f} {n[2]:.6f}")
    for tri in mesh.indices:
        a, b, c = int(tri[0]) + 1, int(tri[1]) + 1, int(tri[2]) + 1
        lines.append(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}")
    dst.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return dst


def import_mesh_asset(
    source_path: str | Path,
    dest_dir: str | Path,
    *,
    asset_id: str,
    name: str | None = None,
    category: str = "props",
    style: str = "stylized",
    tags: list[str] | None = None,
    up_axis: Literal["y", "z"] = "y",
    scale_factor: float = 1.0,
    target_height_m: float | None = None,
    pivot: AssetPivot = "bottom_center",
    flat_shaded: bool = False,
) -> tuple[AssetMetadata, ImportedMeshInfo, Path]:
    """Import, normalize, save as ``model.glb``, and generate ``AssetMetadata`` in ``dest_dir``."""
    out_dir = Path(dest_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    tex_dir = out_dir / "textures"
    info = load_mesh_file(
        source_path,
        up_axis=up_axis,
        scale_factor=scale_factor,
        target_height_m=target_height_m,
        pivot=pivot,
        flat_shaded=flat_shaded,
        extract_textures_dir=tex_dir,
    )

    glb_path = write_glb_mesh(
        info.mesh,
        out_dir / "model.glb",
        name=asset_id,
        base_color=info.base_color_hint,
    )
    rel_textures = [p.relative_to(out_dir).as_posix() for p in info.extracted_textures]
    if tex_dir.exists() and not rel_textures:
        with contextlib.suppress(OSError):
            tex_dir.rmdir()

    meta = AssetMetadata(
        id=asset_id,
        name=name or asset_id,
        kind="mesh",
        category=category,
        style=style,
        source="imported",
        file=glb_path.name,
        textures=rel_textures,
        tags=list(tags or []),
        pivot=pivot,
        units="meters",
        dimensions=(
            round(info.dimensions[0], 4),
            round(info.dimensions[1], 4),
            round(info.dimensions[2], 4),
        ),
        scale_factor=round(info.scale_applied, 6),
        triangle_count=info.mesh.triangle_count,
        has_uvs=True,
        has_normals=True,
        alpha_mode="opaque",
        metadata={
            "source_format": info.source_format,
            "source_had_normals": info.had_normals,
            "source_had_uvs": info.had_uvs,
            "dropped_degenerate_triangles": info.dropped_degenerate_triangles,
            "base_color_hint": list(info.base_color_hint) if info.base_color_hint else None,
        },
    )
    return meta, info, glb_path


def _check_finite_non_zero(val: float) -> bool:
    return math.isfinite(val) and abs(val) > 1e-9
