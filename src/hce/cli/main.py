"""Agent-friendly CLI for Hybrid Cinematic Engine (`hce`)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Literal

import typer

from hce import __version__
from hce.api.project import init_project
from hce.core.config import GpuBackend, RuntimeConfig
from hce.core.errors import HCEError
from hce.core.logging import configure_logging
from hce.scene.graph import Scene
from hce.scene.io import (
    export_scene_json_schema,
    load_scene,
    save_scene,
    save_scene_json_schema,
)
from hce.scene.schema import (
    SCHEMA_VERSION,
    AnimationClipSpec,
    AnticipationModifierSpec,
    CameraSpec,
    ColorRGBA,
    ConeGeometry,
    CubeGeometry,
    CylinderGeometry,
    Element2DSpec,
    FogConfig,
    GeometrySpec,
    ImagePlaneGeometry,
    KeyframeSpec,
    Layer2DSpec,
    LightSpec,
    Line2DElement,
    LineArtConfig,
    MaterialSpec,
    MotionModifierSpec,
    OscillationModifierSpec,
    OverlapDelayModifierSpec,
    PlaneGeometry,
    PosterizeTimeModifierSpec,
    PostProcessConfig,
    ProceduralWaveGeometry,
    PropertyTrackSpec,
    Rect2DElement,
    SceneObject,
    ShotSpec,
    SphereGeometry,
    SpringFollowThroughModifierSpec,
    SpriteGeometry,
    SquashStretchModifierSpec,
    Stroke3DGeometry,
    Text2DElement,
    TransformSpec,
    Vec3Tuple,
)

app = typer.Typer(
    name="hce",
    help="Hybrid Cinematic Engine — Headless, AI-first 3D & Hybrid 2D/3D Animation Engine.",
    no_args_is_help=True,
)
scene_app = typer.Typer(help="Create, inspect, and validate HCE scenes.")
object_app = typer.Typer(help="Add, update, list, and remove scene objects.")
material_app = typer.Typer(help="Create and manage stylized scene materials.")
camera_app = typer.Typer(help="Create and manage scene cameras.")
light_app = typer.Typer(help="Create and manage scene lights.")
animate_app = typer.Typer(help="Create and inspect deterministic timeline animations.")
style_app = typer.Typer(help="Configure stylized rendering, line-art, and post-processing.")
layer2d_app = typer.Typer(help="Create and inspect screen-space 2D composition layers.")
shot_app = typer.Typer(help="Sequence multi-camera shots and transitions.")
asset_app = typer.Typer(help="Manage, import, cutout, search, and validate HCE assets.")
schema_app = typer.Typer(help="Inspect and export machine-readable scene schemas.")

app.add_typer(scene_app, name="scene")
app.add_typer(object_app, name="object")
app.add_typer(material_app, name="material")
app.add_typer(camera_app, name="camera")
app.add_typer(light_app, name="light")
app.add_typer(animate_app, name="animate")
app.add_typer(style_app, name="style")
app.add_typer(layer2d_app, name="layer2d")
app.add_typer(shot_app, name="shot")
app.add_typer(asset_app, name="asset")
app.add_typer(schema_app, name="schema")


def _emit_ok(command: str, data: dict[str, Any], *, as_json: bool) -> None:
    if as_json:
        typer.echo(json.dumps({"ok": True, "command": command, "data": data}, indent=2))
    else:
        for key, value in data.items():
            typer.echo(f"{key}: {value}")


def _emit_error(command: str, exc: HCEError, *, as_json: bool) -> None:
    if as_json:
        typer.echo(
            json.dumps(
                {"ok": False, "command": command, "error": exc.to_dict()},
                indent=2,
            )
        )
    else:
        typer.echo(f"Error [{exc.code}]: {exc.message}", err=True)
    raise typer.Exit(code=1)


def _parse_vec3(raw: str | None, *, flag_name: str) -> Vec3Tuple | None:
    if raw is None:
        return None
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) != 3:
        raise HCEError(
            f"Flag {flag_name} expects 3 comma-separated floats (e.g. '1,2,3'), got '{raw}'",
            code="INVALID_ARGUMENT",
        )
    try:
        return (float(parts[0]), float(parts[1]), float(parts[2]))
    except ValueError as exc:
        raise HCEError(
            f"Flag {flag_name} contains non-numeric values: '{raw}'",
            code="INVALID_ARGUMENT",
        ) from exc


def _parse_color(raw: str | None, *, flag_name: str) -> ColorRGBA | None:
    if raw is None:
        return None
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) not in {3, 4}:
        raise HCEError(
            f"Flag {flag_name} expects 3 or 4 comma-separated floats in [0,1], got '{raw}'",
            code="INVALID_ARGUMENT",
        )
    try:
        vals = [float(p) for p in parts]
    except ValueError as exc:
        raise HCEError(
            f"Flag {flag_name} contains non-numeric values: '{raw}'",
            code="INVALID_ARGUMENT",
        ) from exc
    a = vals[3] if len(vals) == 4 else 1.0
    return (vals[0], vals[1], vals[2], a)


@app.callback()
def _root_callback() -> None:
    cfg = RuntimeConfig.from_env()
    configure_logging(level=cfg.log_level, log_format=cfg.log_format)


@app.command("info")
def cmd_info(
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Show engine version, schema version, and runtime configuration."""
    cfg = RuntimeConfig.from_env()
    data = {
        "engine": "Hybrid Cinematic Engine (HCE)",
        "version": __version__,
        "schema_version": SCHEMA_VERSION,
        "python": sys.version.split()[0],
        "gpu_backend_preference": cfg.gpu_backend,
    }
    _emit_ok("info", data, as_json=as_json)


@app.command("init")
def cmd_init(
    directory: Path = typer.Argument(..., help="Directory to initialize as an HCE project."),
    name: str | None = typer.Option(None, "--name", help="Project name."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Initialize a new HCE project directory structure."""
    try:
        manifest_path, manifest = init_project(directory, name=name)
        _emit_ok(
            "init",
            {
                "project_dir": str(manifest_path.parent),
                "manifest": str(manifest_path),
                "name": manifest.name,
                "schema_version": manifest.schema_version,
            },
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("init", exc, as_json=as_json)


@schema_app.command("export")
def cmd_schema_export(
    out: Path | None = typer.Option(
        None,
        "--out",
        "-o",
        help="Optional output path to write JSON Schema; prints to stdout if omitted.",
    ),
) -> None:
    """Export the SceneSpec JSON Schema for AI Agent validation."""
    if out is not None:
        saved = save_scene_json_schema(out)
        typer.echo(json.dumps({"ok": True, "command": "schema export", "path": str(saved)}))
    else:
        typer.echo(json.dumps(export_scene_json_schema(), indent=2))


@scene_app.command("create")
def cmd_scene_create(
    path: Path = typer.Argument(..., help="Target scene file path (.json or .yaml)."),
    name: str = typer.Option("untitled_scene", "--name", help="Scene name."),
    description: str = typer.Option("", "--description", help="Scene description."),
    fps: int = typer.Option(30, "--fps", min=1, max=240, help="Frames per second."),
    duration: float = typer.Option(5.0, "--duration", min=0.01, help="Scene duration in seconds."),
    width: int = typer.Option(1280, "--width", min=16, help="Render width in pixels."),
    height: int = typer.Option(720, "--height", min=16, help="Render height in pixels."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Create and save a new empty scene specification."""
    try:
        scene = Scene.create(
            name=name,
            description=description,
            fps=fps,
            duration=duration,
            resolution=(width, height),
        )
        saved = save_scene(scene, path)
        _emit_ok(
            "scene create",
            {
                "path": str(saved),
                "name": scene.name,
                "schema_version": SCHEMA_VERSION,
                "fps": fps,
                "duration": duration,
                "resolution": [width, height],
            },
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("scene create", exc, as_json=as_json)


@scene_app.command("validate")
def cmd_scene_validate(
    path: Path = typer.Argument(..., help="Scene file path (.json or .yaml)."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Validate a scene file's schema, references, hierarchy, and procedural geometry."""
    try:
        scene = load_scene(path)
        evaluated = scene.evaluate(time=0.0)
        _emit_ok(
            "scene validate",
            {
                "valid": True,
                "path": str(path),
                "scene_name": evaluated.scene_name,
                "schema_version": evaluated.schema_version,
                "object_count": len(evaluated.objects),
                "total_vertices": evaluated.total_vertices,
                "total_triangles": evaluated.total_triangles,
            },
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("scene validate", exc, as_json=as_json)


@scene_app.command("inspect")
def cmd_scene_inspect(
    path: Path = typer.Argument(..., help="Scene file path (.json or .yaml)."),
    time: float = typer.Option(0.0, "--time", help="Timestamp in seconds to evaluate."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Evaluate a scene and report hierarchy, world transforms, mesh stats, and bounds."""
    try:
        scene = load_scene(path)
        evaluated = scene.evaluate(time=time)
        summary = evaluated.to_summary_dict()
        summary["path"] = str(path)
        _emit_ok("scene inspect", summary, as_json=as_json)
    except HCEError as exc:
        _emit_error("scene inspect", exc, as_json=as_json)


ObjectTypeChoice = Literal[
    "group",
    "cube",
    "sphere",
    "plane",
    "cylinder",
    "cone",
    "procedural_wave",
    "image_plane",
    "sprite",
    "stroke_3d",
]


def _parse_points_3d(raw: str | None) -> list[Vec3Tuple]:
    if not raw:
        raise HCEError(
            "--points is required for stroke_3d (semicolon-separated 'x,y,z;x,y,z')",
            code="INVALID_ARGUMENT",
        )
    pts: list[Vec3Tuple] = []
    for item in raw.split(";"):
        item_s = item.strip()
        if not item_s:
            continue
        p = _parse_vec3(item_s, flag_name="--points")
        assert p is not None
        pts.append(p)
    if len(pts) < 2:
        raise HCEError("stroke_3d requires at least 2 points", code="INVALID_ARGUMENT")
    return pts


def _build_cli_geometry(
    obj_type: ObjectTypeChoice,
    *,
    width: float,
    height: float,
    depth: float,
    radius: float,
    segments: int,
    rings: int,
    flat_shaded: bool,
    billboard: Literal["spherical", "cylindrical"],
    points: str | None,
    stroke_width: float,
) -> GeometrySpec | None:
    if obj_type == "group":
        return None
    if obj_type == "cube":
        return CubeGeometry(width=width, height=height, depth=depth)
    if obj_type == "sphere":
        return SphereGeometry(
            radius=radius, segments=segments, rings=rings, flat_shaded=flat_shaded
        )
    if obj_type == "plane":
        return PlaneGeometry(width=width, depth=depth)
    if obj_type == "cylinder":
        return CylinderGeometry(
            radius_top=radius,
            radius_bottom=radius,
            height=height,
            segments=segments,
            flat_shaded=flat_shaded,
        )
    if obj_type == "cone":
        return ConeGeometry(
            radius=radius,
            height=height,
            segments=segments,
            flat_shaded=flat_shaded,
        )
    if obj_type == "image_plane":
        return ImagePlaneGeometry(width=width, height=height)
    if obj_type == "sprite":
        return SpriteGeometry(width=width, height=height, billboard=billboard)
    if obj_type == "stroke_3d":
        return Stroke3DGeometry(points=_parse_points_3d(points), width=stroke_width)
    return ProceduralWaveGeometry(width=width, depth=depth, flat_shaded=flat_shaded)


@object_app.command("add")
def cmd_object_add(
    scene_path: Path = typer.Argument(..., help="Scene file path to modify."),
    object_id: str = typer.Option(..., "--id", help="Unique object ID."),
    obj_type: ObjectTypeChoice = typer.Option("cube", "--type", help="Geometry or group type."),
    name: str | None = typer.Option(None, "--name", help="Display name (defaults to ID)."),
    parent: str | None = typer.Option(None, "--parent", help="Optional parent object ID."),
    pos: str | None = typer.Option(None, "--pos", help="Local position as x,y,z."),
    rot: str | None = typer.Option(None, "--rot", help="Local rotation (deg) as x,y,z."),
    scale: str | None = typer.Option(None, "--scale", help="Local scale as x,y,z."),
    width: float = typer.Option(1.0, "--width", help="Width (cube/plane/wave)."),
    height: float = typer.Option(1.0, "--height", help="Height (cube/cylinder/cone)."),
    depth: float = typer.Option(1.0, "--depth", help="Depth (cube/plane/wave)."),
    radius: float = typer.Option(0.5, "--radius", help="Radius (sphere/cylinder/cone)."),
    segments: int = typer.Option(24, "--segments", help="Radial segments."),
    rings: int = typer.Option(16, "--rings", help="Sphere rings."),
    flat_shaded: bool = typer.Option(
        False, "--flat-shaded", help="Use crisp low-poly flat normals."
    ),
    billboard: Literal["spherical", "cylindrical"] = typer.Option(
        "spherical", "--billboard", help="Sprite billboard mode."
    ),
    points: str | None = typer.Option(
        None, "--points", help="Semicolon-separated 3D points 'x,y,z;...' for stroke_3d."
    ),
    stroke_width: float = typer.Option(0.06, "--stroke-width", help="Stroke3D width."),
    outline: bool = typer.Option(
        True, "--outline/--no-outline", help="Participate in stylized 3D line art."
    ),
    material: str | None = typer.Option(None, "--material", help="Optional material ID."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Add a 3D primitive, world-space 2D element, or group object to an existing scene file."""
    try:
        scene = load_scene(scene_path)
        position = _parse_vec3(pos, flag_name="--pos") or (0.0, 0.0, 0.0)
        rotation = _parse_vec3(rot, flag_name="--rot") or (0.0, 0.0, 0.0)
        scale_v = _parse_vec3(scale, flag_name="--scale") or (1.0, 1.0, 1.0)
        geom = _build_cli_geometry(
            obj_type,
            width=width,
            height=height,
            depth=depth,
            radius=radius,
            segments=segments,
            rings=rings,
            flat_shaded=flat_shaded,
            billboard=billboard,
            points=points,
            stroke_width=stroke_width,
        )
        added = scene.add_object(
            SceneObject(
                id=object_id,
                name=name or object_id,
                parent_id=parent,
                transform=TransformSpec(position=position, rotation=rotation, scale=scale_v),
                geometry=geom,
                material_id=material,
                outline_enabled=outline,
            )
        )
        save_scene(scene, scene_path)
        _emit_ok(
            "object add",
            {
                "scene": str(scene_path),
                "object_id": added.id,
                "type": obj_type,
                "parent_id": added.parent_id,
                "position": list(added.transform.position),
            },
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("object add", exc, as_json=as_json)


@object_app.command("update")
def cmd_object_update(
    scene_path: Path = typer.Argument(..., help="Scene file path to modify."),
    object_id: str = typer.Option(..., "--id", help="Object ID to update."),
    name: str | None = typer.Option(None, "--name", help="New display name."),
    parent: str | None = typer.Option(None, "--parent", help="Reparent under this object ID."),
    unparent: bool = typer.Option(False, "--unparent", help="Detach object to scene root."),
    pos: str | None = typer.Option(None, "--pos", help="New local position x,y,z."),
    rot: str | None = typer.Option(None, "--rot", help="New local rotation (deg) x,y,z."),
    scale: str | None = typer.Option(None, "--scale", help="New local scale x,y,z."),
    visible: bool | None = typer.Option(None, "--visible/--hidden", help="Toggle visibility."),
    material: str | None = typer.Option(None, "--material", help="Assign material ID."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Update transforms, visibility, or parent hierarchy of a scene object."""
    try:
        scene = load_scene(scene_path)
        if unparent:
            scene.reparent_object(object_id, None)
        elif parent is not None:
            scene.reparent_object(object_id, parent)

        updated = scene.update_object(
            object_id,
            name=name,
            position=_parse_vec3(pos, flag_name="--pos"),
            rotation=_parse_vec3(rot, flag_name="--rot"),
            scale=_parse_vec3(scale, flag_name="--scale"),
            visible=visible,
            material_id=material,
        )
        save_scene(scene, scene_path)
        _emit_ok(
            "object update",
            {
                "scene": str(scene_path),
                "object_id": updated.id,
                "parent_id": updated.parent_id,
                "visible": updated.visible,
                "transform": updated.transform.model_dump(),
            },
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("object update", exc, as_json=as_json)


@object_app.command("remove")
def cmd_object_remove(
    scene_path: Path = typer.Argument(..., help="Scene file path to modify."),
    object_id: str = typer.Option(..., "--id", help="Object ID to remove."),
    cascade: bool = typer.Option(
        False, "--cascade", help="Also delete all descendant objects."
    ),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Remove an object from a scene."""
    try:
        scene = load_scene(scene_path)
        removed_ids = scene.delete_object(object_id, cascade=cascade)
        save_scene(scene, scene_path)
        _emit_ok(
            "object remove",
            {"scene": str(scene_path), "removed": removed_ids},
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("object remove", exc, as_json=as_json)


@object_app.command("list")
def cmd_object_list(
    scene_path: Path = typer.Argument(..., help="Scene file path."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """List all objects in a scene."""
    try:
        scene = load_scene(scene_path)
        items = [
            {
                "id": obj.id,
                "name": obj.name,
                "parent_id": obj.parent_id,
                "type": obj.geometry.type if obj.geometry is not None else "group",
                "visible": obj.visible,
            }
            for obj in scene.list_objects()
        ]
        _emit_ok("object list", {"scene": str(scene_path), "objects": items}, as_json=as_json)
    except HCEError as exc:
        _emit_error("object list", exc, as_json=as_json)


@material_app.command("add")
def cmd_material_add(
    scene_path: Path = typer.Argument(..., help="Scene file path to modify."),
    material_id: str = typer.Option(..., "--id", help="Unique material ID."),
    style: Literal["flat", "gradient", "toon"] = typer.Option(
        "toon", "--style", help="Stylized shading model."
    ),
    color: str = typer.Option("0.8,0.8,0.8,1.0", "--color", help="Base color r,g,b[,a] in [0,1]."),
    secondary_color: str | None = typer.Option(
        None, "--secondary-color", help="Optional gradient/rim color r,g,b[,a]."
    ),
    opacity: float = typer.Option(1.0, "--opacity", min=0.0, max=1.0, help="Material opacity."),
    toon_steps: int = typer.Option(3, "--toon-steps", min=1, max=8, help="Toon shading bands."),
    texture: str | None = typer.Option(None, "--texture", help="Optional texture image path."),
    texture_wrap: Literal["repeat", "clamp"] = typer.Option(
        "repeat", "--texture-wrap", help="Texture addressing mode: repeat|clamp."
    ),
    normal_map: str | None = typer.Option(
        None, "--normal-map", help="Optional tangent-space normal map path."
    ),
    normal_strength: float = typer.Option(
        1.0, "--normal-strength", min=0.0, max=3.0, help="Normal map perturbation strength."
    ),
    roughness: float = typer.Option(
        0.45, "--roughness", min=0.04, max=1.0, help="Surface roughness [0.04..1.0]."
    ),
    roughness_map: str | None = typer.Option(
        None, "--roughness-map", help="Optional grayscale roughness map path."
    ),
    receive_fog: bool = typer.Option(True, "--fog/--no-fog", help="Apply atmospheric fog."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Add a stylized material definition to a scene."""
    try:
        scene = load_scene(scene_path)
        base_col = _parse_color(color, flag_name="--color") or (0.8, 0.8, 0.8, 1.0)
        sec_col = _parse_color(secondary_color, flag_name="--secondary-color")
        added = scene.add_material(
            MaterialSpec(
                id=material_id,
                name=material_id,
                style=style,
                base_color=base_col,
                secondary_color=sec_col,
                opacity=opacity,
                toon_steps=toon_steps,
                texture_path=texture,
                texture_wrap=texture_wrap,
                normal_map_path=normal_map,
                normal_strength=normal_strength,
                roughness=roughness,
                roughness_map_path=roughness_map,
                receive_fog=receive_fog,
            )
        )
        save_scene(scene, scene_path)
        _emit_ok(
            "material add",
            {"scene": str(scene_path), "material_id": added.id, "style": added.style},
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("material add", exc, as_json=as_json)


@camera_app.command("add")
def cmd_camera_add(
    scene_path: Path = typer.Argument(..., help="Scene file path to modify."),
    camera_id: str = typer.Option(..., "--id", help="Unique camera ID."),
    projection: Literal["perspective", "orthographic"] = typer.Option(
        "perspective", "--projection", help="Projection type."
    ),
    pos: str = typer.Option("0,2.5,6.5", "--pos", help="Camera position x,y,z."),
    target: str = typer.Option("0,0.5,0", "--target", help="Look-at target x,y,z."),
    fov: float = typer.Option(45.0, "--fov", help="Vertical FOV in degrees (perspective)."),
    ortho_size: float = typer.Option(5.0, "--ortho-size", help="Vertical span (orthographic)."),
    active: bool = typer.Option(True, "--active/--inactive", help="Set as active camera."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Add a perspective or orthographic camera to a scene."""
    try:
        scene = load_scene(scene_path)
        cam_pos = _parse_vec3(pos, flag_name="--pos") or (0.0, 2.5, 6.5)
        cam_target = _parse_vec3(target, flag_name="--target") or (0.0, 0.5, 0.0)
        added = scene.add_camera(
            CameraSpec(
                id=camera_id,
                name=camera_id,
                projection=projection,
                position=cam_pos,
                target=cam_target,
                fov_deg=fov,
                ortho_size=ortho_size,
            ),
            set_active=active,
        )
        save_scene(scene, scene_path)
        _emit_ok(
            "camera add",
            {
                "scene": str(scene_path),
                "camera_id": added.id,
                "projection": added.projection,
                "active": active,
            },
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("camera add", exc, as_json=as_json)


@light_app.command("add")
def cmd_light_add(
    scene_path: Path = typer.Argument(..., help="Scene file path to modify."),
    light_id: str = typer.Option(..., "--id", help="Unique light ID."),
    light_type: Literal["directional", "ambient", "point", "spot"] = typer.Option(
        "directional", "--type", help="Light type: directional|ambient|point|spot."
    ),
    color: str = typer.Option("1.0,0.98,0.94,1.0", "--color", help="Light color r,g,b[,a]."),
    intensity: float = typer.Option(1.0, "--intensity", min=0.0, help="Light intensity."),
    direction: str = typer.Option(
        "-0.5,-1.0,-0.4", "--dir", help="Directional/spot ray vector x,y,z."
    ),
    pos: str = typer.Option("3,4,3", "--pos", help="Point/spot light position x,y,z."),
    radius: float = typer.Option(12.0, "--radius", help="Point/spot attenuation radius."),
    inner_cone: float = typer.Option(18.0, "--inner-cone", help="Spot inner cone angle (deg)."),
    outer_cone: float = typer.Option(32.0, "--outer-cone", help="Spot outer cone angle (deg)."),
    cast_shadows: bool = typer.Option(True, "--shadows/--no-shadows", help="Cast shadow map."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Add a directional, ambient, point, or spot light to a scene."""
    try:
        scene = load_scene(scene_path)
        col = _parse_color(color, flag_name="--color") or (1.0, 0.98, 0.94, 1.0)
        dir_v = _parse_vec3(direction, flag_name="--dir") or (-0.5, -1.0, -0.4)
        pos_v = _parse_vec3(pos, flag_name="--pos") or (3.0, 4.0, 3.0)
        added = scene.add_light(
            LightSpec(
                id=light_id,
                name=light_id,
                type=light_type,
                color=col,
                intensity=intensity,
                direction=dir_v,
                position=pos_v,
                radius=radius,
                inner_cone_deg=inner_cone,
                outer_cone_deg=outer_cone,
                cast_shadows=cast_shadows,
            )
        )
        save_scene(scene, scene_path)
        _emit_ok(
            "light add",
            {"scene": str(scene_path), "light_id": added.id, "type": added.type},
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("light add", exc, as_json=as_json)


@app.command("eval")
def cmd_eval(
    scene_path: Path = typer.Argument(..., help="Scene file path (.json or .yaml)."),
    time: float = typer.Option(0.0, "--time", help="Timestamp in seconds to evaluate."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Deterministically evaluate scene animations, transforms, and bounds at `time`."""
    try:
        scene = load_scene(scene_path)
        evaluated = scene.evaluate(time=time)
        summary = evaluated.to_summary_dict()
        summary["path"] = str(scene_path)
        summary["cameras"] = {
            cid: cam.model_dump(mode="json") for cid, cam in evaluated.cameras.items()
        }
        _emit_ok("eval", summary, as_json=as_json)
    except HCEError as exc:
        _emit_error("eval", exc, as_json=as_json)


def _parse_keyframes_spec(
    raw: str,
    *,
    is_scalar: bool,
    interpolation: Literal["step", "linear", "bezier", "arc", "catmull_rom", "slerp"],
    easing: str,
    arc_height: float,
) -> list[KeyframeSpec]:
    entries = [e.strip() for e in raw.split(";") if e.strip()]
    if not entries:
        raise HCEError("--keyframes requires at least one 'time:value' entry", code="INVALID_ARG")
    result: list[KeyframeSpec] = []
    for entry in entries:
        if ":" not in entry:
            raise HCEError(
                f"Invalid keyframe '{entry}'; expected 'time:x,y,z' or 'time:scalar'",
                code="INVALID_ARGUMENT",
            )
        t_str, v_str = entry.split(":", 1)
        try:
            t_val = float(t_str.strip())
        except ValueError as exc:
            raise HCEError(
                f"Invalid keyframe timestamp '{t_str}'", code="INVALID_ARGUMENT"
            ) from exc

        if is_scalar:
            try:
                val: Vec3Tuple | float = float(v_str.strip())
            except ValueError as exc:
                raise HCEError(
                    f"Invalid scalar keyframe value '{v_str}'", code="INVALID_ARGUMENT"
                ) from exc
        else:
            parsed = _parse_vec3(v_str.strip(), flag_name="--keyframes")
            assert parsed is not None
            val = parsed

        result.append(
            KeyframeSpec(
                time=t_val,
                value=val,
                interpolation=interpolation,
                easing=easing,
                arc_height=arc_height,
            )
        )
    return result


@animate_app.command("add")
def cmd_animate_add(
    scene_path: Path = typer.Argument(..., help="Scene file path to modify."),
    target: str = typer.Option(..., "--target", help="Target object or camera ID."),
    prop: Literal[
        "position", "rotation", "scale", "target", "fov_deg", "ortho_size"
    ] = typer.Option("position", "--property", help="Property to animate."),
    keyframes: str = typer.Option(
        ..., "--keyframes", help="Semicolon-separated 't:x,y,z' or 't:val' pairs."
    ),
    target_kind: Literal["object", "camera"] = typer.Option(
        "object", "--target-kind", help="Target type: object|camera."
    ),
    clip_id: str | None = typer.Option(None, "--clip-id", help="Optional animation clip ID."),
    interpolation: Literal[
        "step", "linear", "bezier", "arc", "catmull_rom", "slerp"
    ] = typer.Option("linear", "--interpolation", help="Keyframe interpolation mode."),
    easing: str = typer.Option("linear", "--easing", help="Easing curve name."),
    arc_height: float = typer.Option(0.0, "--arc-height", help="Arc lift height for arc mode."),
    blend_mode: Literal["override", "additive"] = typer.Option(
        "override", "--blend-mode", help="Track blend mode."
    ),
    start_time: float = typer.Option(0.0, "--start-time", min=0.0, help="Clip start time (s)."),
    end_time: float | None = typer.Option(None, "--end-time", help="Optional clip end time (s)."),
    loop: bool = typer.Option(False, "--loop", help="Loop clip over [start_time, end_time]."),
    anticipation: str | None = typer.Option(
        None, "--anticipation", help="Anticipation modifier 'duration:strength' (e.g. '0.25:0.35')."
    ),
    spring: str | None = typer.Option(
        None, "--spring", help="Spring follow-through 'stiffness:damping' (e.g. '18:0.45')."
    ),
    squash_stretch: float | None = typer.Option(
        None, "--squash-stretch", help="Velocity squash & stretch intensity (e.g. 0.3)."
    ),
    overlap_delay: float | None = typer.Option(
        None, "--overlap-delay", help="Overlapping action delay in seconds."
    ),
    posterize: int | None = typer.Option(
        None, "--posterize", help="Posterize time hold_frames (e.g. 2 for animating on 2s)."
    ),
    oscillation: str | None = typer.Option(
        None,
        "--oscillation",
        help="Secondary oscillation 'ax,ay,az:amp:freq' (e.g. '0,1,0:0.15:2').",
    ),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Add a deterministic animation clip with keyframes and motion modifiers."""
    try:
        scene = load_scene(scene_path)
        is_scalar = prop in {"fov_deg", "ortho_size"}
        kfs = _parse_keyframes_spec(
            keyframes,
            is_scalar=is_scalar,
            interpolation=interpolation,
            easing=easing,
            arc_height=arc_height,
        )
        modifiers: list[MotionModifierSpec] = []
        if overlap_delay is not None:
            modifiers.append(OverlapDelayModifierSpec(delay=overlap_delay))
        if posterize is not None:
            modifiers.append(PosterizeTimeModifierSpec(hold_frames=posterize))
        if anticipation is not None:
            parts = anticipation.split(":")
            if len(parts) != 2:
                raise HCEError(
                    "--anticipation expects 'duration:strength'", code="INVALID_ARGUMENT"
                )
            modifiers.append(
                AnticipationModifierSpec(duration=float(parts[0]), strength=float(parts[1]))
            )
        if spring is not None:
            parts = spring.split(":")
            if len(parts) != 2:
                raise HCEError("--spring expects 'stiffness:damping'", code="INVALID_ARGUMENT")
            modifiers.append(
                SpringFollowThroughModifierSpec(
                    stiffness=float(parts[0]), damping_ratio=float(parts[1])
                )
            )
        if squash_stretch is not None:
            modifiers.append(SquashStretchModifierSpec(intensity=squash_stretch))
        if oscillation is not None:
            parts = oscillation.split(":")
            if len(parts) != 3:
                raise HCEError(
                    "--oscillation expects 'ax,ay,az:amplitude:frequency'", code="INVALID_ARGUMENT"
                )
            ax = _parse_vec3(parts[0], flag_name="--oscillation")
            assert ax is not None
            modifiers.append(
                OscillationModifierSpec(
                    axis=ax, amplitude=float(parts[1]), frequency=float(parts[2])
                )
            )

        cid = clip_id or f"clip_{target}_{prop}_{len(scene.list_animation_clips()) + 1}"
        clip = AnimationClipSpec(
            id=cid,
            start_time=start_time,
            end_time=end_time,
            loop=loop,
            tracks=[
                PropertyTrackSpec(
                    target_id=target,
                    target_kind=target_kind,
                    property=prop,
                    blend_mode=blend_mode,
                    keyframes=kfs,
                    modifiers=modifiers,
                )
            ],
        )
        added = scene.add_animation_clip(clip)
        save_scene(scene, scene_path)
        _emit_ok(
            "animate add",
            {
                "scene": str(scene_path),
                "clip_id": added.id,
                "target": target,
                "property": prop,
                "keyframe_count": len(kfs),
                "modifier_count": len(modifiers),
            },
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("animate add", exc, as_json=as_json)


@animate_app.command("list")
def cmd_animate_list(
    scene_path: Path = typer.Argument(..., help="Scene file path."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """List all animation clips defined in a scene."""
    try:
        scene = load_scene(scene_path)
        clips = [
            {
                "id": c.id,
                "start_time": c.start_time,
                "end_time": c.end_time,
                "loop": c.loop,
                "track_count": len(c.tracks),
            }
            for c in scene.list_animation_clips()
        ]
        _emit_ok("animate list", {"scene": str(scene_path), "clips": clips}, as_json=as_json)
    except HCEError as exc:
        _emit_error("animate list", exc, as_json=as_json)


@style_app.command("line-art")
def cmd_style_line_art(
    scene_path: Path = typer.Argument(..., help="Scene file path to modify."),
    enabled: bool = typer.Option(True, "--enable/--disable", help="Enable/disable 3D line art."),
    color: str = typer.Option("0.06,0.07,0.11,1.0", "--color", help="Ink color r,g,b[,a]."),
    thickness: float = typer.Option(1.5, "--thickness", help="Screen-space line thickness (px)."),
    depth_threshold: float = typer.Option(0.06, "--depth-threshold", help="Depth edge threshold."),
    normal_threshold: float = typer.Option(
        0.42, "--normal-threshold", help="Normal crease threshold."
    ),
    inverted_hull: bool = typer.Option(
        False, "--inverted-hull/--no-inverted-hull", help="Enable bold inverted-hull contour pass."
    ),
    hull_width: float = typer.Option(0.025, "--hull-width", help="Inverted-hull extrusion width."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Configure stylized 3D ink outlines & crease line-art for a scene."""
    try:
        scene = load_scene(scene_path)
        ink = _parse_color(color, flag_name="--color") or (0.06, 0.07, 0.11, 1.0)
        cfg = scene.set_line_art(
            LineArtConfig(
                enabled=enabled,
                color=ink,
                thickness=thickness,
                depth_threshold=depth_threshold,
                normal_threshold=normal_threshold,
                use_inverted_hull=inverted_hull,
                hull_width=hull_width,
            )
        )
        save_scene(scene, scene_path)
        _emit_ok("style line-art", {"scene": str(scene_path), **cfg.model_dump()}, as_json=as_json)
    except HCEError as exc:
        _emit_error("style line-art", exc, as_json=as_json)


@style_app.command("fog")
def cmd_style_fog(
    scene_path: Path = typer.Argument(..., help="Scene file path to modify."),
    enabled: bool = typer.Option(
        True, "--enable/--disable", help="Enable/disable atmospheric fog."
    ),
    mode: Literal["linear", "exp", "exp2"] = typer.Option(
        "linear", "--mode", help="Fog falloff mode: linear|exp|exp2."
    ),
    color: str = typer.Option("0.88,0.90,0.84,1.0", "--color", help="Fog color r,g,b[,a]."),
    start: float = typer.Option(10.0, "--start", min=0.0, help="Fog start distance (m)."),
    end: float = typer.Option(45.0, "--end", help="Fog full-opacity distance (m, linear mode)."),
    density: float = typer.Option(0.035, "--density", min=0.0, help="Fog density (exp/exp2)."),
    height_falloff: float = typer.Option(
        0.0, "--height-falloff", min=0.0, help="Vertical valley mist decay rate."
    ),
    height_base: float = typer.Option(0.0, "--height-base", help="Base Y height for ground mist."),
    affect_backdrops: bool = typer.Option(
        False, "--affect-backdrops/--preserve-backdrops", help="Whether fog blends image planes."
    ),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Configure atmospheric distance fog / morning haze for a scene."""
    try:
        scene = load_scene(scene_path)
        fog_col = _parse_color(color, flag_name="--color") or (0.88, 0.90, 0.84, 1.0)
        cfg = scene.set_fog(
            FogConfig(
                enabled=enabled,
                mode=mode,
                color=fog_col,
                start=start,
                end=end,
                density=density,
                height_falloff=height_falloff,
                height_base=height_base,
                affect_backdrops=affect_backdrops,
            )
        )
        save_scene(scene, scene_path)
        _emit_ok("style fog", {"scene": str(scene_path), **cfg.model_dump()}, as_json=as_json)
    except HCEError as exc:
        _emit_error("style fog", exc, as_json=as_json)


@style_app.command("post-process")
def cmd_style_post_process(
    scene_path: Path = typer.Argument(..., help="Scene file path to modify."),
    enabled: bool = typer.Option(
        True, "--enable/--disable", help="Enable/disable post-processing."
    ),
    exposure: float = typer.Option(1.0, "--exposure", help="Exposure multiplier."),
    contrast: float = typer.Option(1.0, "--contrast", help="Contrast multiplier."),
    saturation: float = typer.Option(1.0, "--saturation", help="Color saturation multiplier."),
    vignette: float = typer.Option(0.0, "--vignette", help="Vignette strength [0..1]."),
    bloom: float = typer.Option(0.0, "--bloom", help="Stylized bloom strength [0..1.5]."),
    bloom_threshold: float = typer.Option(0.78, "--bloom-threshold", help="Bloom threshold."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Configure stylized color grading, bloom, and vignette post-processing."""
    try:
        scene = load_scene(scene_path)
        cfg = scene.set_post_process(
            PostProcessConfig(
                enabled=enabled,
                exposure=exposure,
                contrast=contrast,
                saturation=saturation,
                vignette_strength=vignette,
                bloom_strength=bloom,
                bloom_threshold=bloom_threshold,
            )
        )
        save_scene(scene, scene_path)
        _emit_ok(
            "style post-process", {"scene": str(scene_path), **cfg.model_dump()}, as_json=as_json
        )
    except HCEError as exc:
        _emit_error("style post-process", exc, as_json=as_json)


@shot_app.command("add")
def cmd_shot_add(
    scene_path: Path = typer.Argument(..., help="Scene file path to modify."),
    shot_id: str = typer.Option(..., "--id", help="Unique shot ID."),
    camera_id: str = typer.Option(..., "--camera", help="Camera ID for this shot."),
    start_time: float = typer.Option(..., "--start", min=0.0, help="Shot start time (s)."),
    end_time: float = typer.Option(..., "--end", help="Shot end time (s)."),
    transition: Literal["cut", "fade_black"] = typer.Option(
        "cut", "--transition", help="Transition type: cut|fade_black."
    ),
    transition_duration: float = typer.Option(
        0.0, "--transition-duration", min=0.0, help="Transition duration in seconds."
    ),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Add a sequenced camera shot to a scene."""
    try:
        scene = load_scene(scene_path)
        added = scene.add_shot(
            ShotSpec(
                id=shot_id,
                camera_id=camera_id,
                start_time=start_time,
                end_time=end_time,
                transition=transition,
                transition_duration=transition_duration,
            )
        )
        save_scene(scene, scene_path)
        _emit_ok("shot add", {"scene": str(scene_path), **added.model_dump()}, as_json=as_json)
    except HCEError as exc:
        _emit_error("shot add", exc, as_json=as_json)


@shot_app.command("list")
def cmd_shot_list(
    scene_path: Path = typer.Argument(..., help="Scene file path."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """List all sequenced shots in a scene."""
    try:
        scene = load_scene(scene_path)
        shots = [s.model_dump() for s in scene.list_shots()]
        _emit_ok("shot list", {"scene": str(scene_path), "shots": shots}, as_json=as_json)
    except HCEError as exc:
        _emit_error("shot list", exc, as_json=as_json)


@layer2d_app.command("add")
def cmd_layer2d_add(
    scene_path: Path = typer.Argument(..., help="Scene file path to modify."),
    layer_id: str = typer.Option(..., "--id", help="Unique 2D layer ID."),
    placement: Literal["background", "foreground"] = typer.Option(
        "foreground", "--placement", help="Composite placement: background|foreground."
    ),
    opacity: float = typer.Option(1.0, "--opacity", min=0.0, max=1.0, help="Layer opacity."),
    text: str | None = typer.Option(None, "--text", help="Optional 2D overlay text."),
    x: float = typer.Option(0.05, "--x", help="Normalized X position [0..1]."),
    y: float = typer.Option(0.1, "--y", help="Normalized Y position [0..1]."),
    font_size: float = typer.Option(0.045, "--font-size", help="Normalized text size."),
    color: str = typer.Option("1.0,1.0,1.0,1.0", "--color", help="Color r,g,b[,a]."),
    rect: str | None = typer.Option(None, "--rect", help="Optional rect 'x,y,w,h' normalized."),
    line: str | None = typer.Option(
        None, "--line", help="Optional 2D polyline 'x1,y1;x2,y2;...' normalized."
    ),
    stroke_width: float = typer.Option(0.005, "--stroke-width", help="Normalized line width."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Add a 2D vector / overlay layer (`pycairo`) to a scene."""
    try:
        scene = load_scene(scene_path)
        col = _parse_color(color, flag_name="--color") or (1.0, 1.0, 1.0, 1.0)
        elements: list[Element2DSpec] = []

        if rect is not None:
            parts = [float(p.strip()) for p in rect.split(",")]
            if len(parts) != 4:
                raise HCEError("--rect expects 'x,y,w,h'", code="INVALID_ARGUMENT")
            elements.append(
                Rect2DElement(
                    x=parts[0],
                    y=parts[1],
                    width=parts[2],
                    height=parts[3],
                    fill_color=col,
                )
            )
        if line is not None:
            pts_2d: list[tuple[float, float]] = []
            for pair in line.split(";"):
                ps = [float(v.strip()) for v in pair.split(",")]
                if len(ps) != 2:
                    raise HCEError("--line expects 'x1,y1;x2,y2;...'", code="INVALID_ARGUMENT")
                pts_2d.append((ps[0], ps[1]))
            elements.append(Line2DElement(points=pts_2d, color=col, stroke_width=stroke_width))
        if text is not None:
            elements.append(Text2DElement(text=text, x=x, y=y, font_size=font_size, color=col))

        added = scene.add_2d_layer(
            Layer2DSpec(
                id=layer_id,
                placement=placement,
                opacity=opacity,
                elements=elements,
            )
        )
        save_scene(scene, scene_path)
        _emit_ok(
            "layer2d add",
            {
                "scene": str(scene_path),
                "layer_id": added.id,
                "placement": added.placement,
                "element_count": len(added.elements),
            },
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("layer2d add", exc, as_json=as_json)


@layer2d_app.command("list")
def cmd_layer2d_list(
    scene_path: Path = typer.Argument(..., help="Scene file path."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """List all 2D composition layers in a scene."""
    try:
        scene = load_scene(scene_path)
        layers = [
            {
                "id": ly.id,
                "placement": ly.placement,
                "visible": ly.visible,
                "opacity": ly.opacity,
                "element_count": len(ly.elements),
            }
            for ly in scene.list_2d_layers()
        ]
        _emit_ok("layer2d list", {"scene": str(scene_path), "layers_2d": layers}, as_json=as_json)
    except HCEError as exc:
        _emit_error("layer2d list", exc, as_json=as_json)


@app.command("preview")
def cmd_preview(
    scene_path: Path = typer.Argument(..., help="Scene file path (.json or .yaml)."),
    out: Path = typer.Option(..., "--out", "-o", help="Output PNG path."),
    time: float = typer.Option(0.0, "--time", help="Timestamp in seconds (single-frame mode)."),
    contact_sheet: int = typer.Option(
        0,
        "--contact-sheet",
        min=0,
        help="When > 0, render N evenly spaced keyframes into a labeled contact sheet grid.",
    ),
    cols: int = typer.Option(3, "--cols", min=1, help="Contact sheet columns."),
    start: float = typer.Option(0.0, "--start", min=0.0, help="Contact sheet start time (s)."),
    end: float | None = typer.Option(None, "--end", help="Contact sheet end time (s)."),
    width: int = typer.Option(640, "--width", min=16, help="Frame or tile width in pixels."),
    height: int = typer.Option(360, "--height", min=16, help="Frame or tile height in pixels."),
    camera: str | None = typer.Option(None, "--camera", help="Optional camera ID override."),
    shadows: bool = typer.Option(True, "--shadows/--no-shadows", help="Enable shadow map."),
    backend: GpuBackend = typer.Option("auto", "--backend", help="GPU backend: auto|d3d12|vulkan."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Render a fast headless single-frame preview or multi-keyframe contact sheet PNG."""
    try:
        from hce.export.png import save_png
        from hce.renderer.preview import render_contact_sheet, render_preview

        scene = load_scene(scene_path)
        if contact_sheet > 0:
            sheet = render_contact_sheet(
                scene,
                count=contact_sheet,
                start_time=start,
                end_time=end,
                tile_width=width,
                tile_height=height,
                cols=cols,
                camera_id=camera,
                shadows=shadows,
                backend=backend,
                base_dir=scene_path.parent,
            )
            saved = save_png(sheet.image, out)
            payload = sheet.to_metadata_dict()
            payload["mode"] = "contact_sheet"
            payload["output"] = str(saved)
        else:
            result = render_preview(
                scene,
                time=time,
                width=width,
                height=height,
                camera_id=camera,
                shadows=shadows,
                backend=backend,
                base_dir=scene_path.parent,
            )
            saved = save_png(result.image, out)
            payload = result.to_metadata_dict()
            payload["mode"] = "single_frame"
            payload["output"] = str(saved)
        _emit_ok("preview", payload, as_json=as_json)
    except HCEError as exc:
        _emit_error("preview", exc, as_json=as_json)


@app.command("render")
def cmd_render(
    scene_path: Path = typer.Argument(..., help="Scene file path (.json or .yaml)."),
    out_dir: Path = typer.Option(..., "--out-dir", "-o", help="Output directory for PNG sequence."),
    start_frame: int = typer.Option(0, "--start-frame", min=0, help="First frame index."),
    end_frame: int | None = typer.Option(None, "--end-frame", help="Last frame index (inclusive)."),
    fps: int | None = typer.Option(None, "--fps", min=1, max=240, help="Override scene FPS."),
    width: int | None = typer.Option(None, "--width", min=16, help="Override render width."),
    height: int | None = typer.Option(None, "--height", min=16, help="Override render height."),
    camera: str | None = typer.Option(None, "--camera", help="Optional camera ID override."),
    samples: int = typer.Option(4, "--samples", help="MSAA sample count (1 or 4)."),
    shadow_size: int = typer.Option(1024, "--shadow-size", min=64, help="Shadow map resolution."),
    shadows: bool = typer.Option(True, "--shadows/--no-shadows", help="Enable shadow map."),
    backend: GpuBackend = typer.Option("auto", "--backend", help="GPU backend: auto|d3d12|vulkan."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Render an animated scene deterministically into a PNG image sequence."""
    try:
        from hce.export.sequence import render_image_sequence

        scene = load_scene(scene_path)
        seq = render_image_sequence(
            scene,
            out_dir,
            start_frame=start_frame,
            end_frame=end_frame,
            fps=fps,
            width=width,
            height=height,
            samples=samples,
            shadows=shadows,
            shadow_map_size=shadow_size,
            camera_id=camera,
            backend=backend,
            base_dir=scene_path.parent,
        )
        _emit_ok("render", seq.to_metadata_dict(), as_json=as_json)
    except HCEError as exc:
        _emit_error("render", exc, as_json=as_json)


@app.command("export")
def cmd_export(
    scene_path: Path = typer.Argument(..., help="Scene file path (.json or .yaml)."),
    out: Path = typer.Option(..., "--out", "-o", help="Output MP4 video path."),
    start_frame: int = typer.Option(0, "--start-frame", min=0, help="First frame index."),
    end_frame: int | None = typer.Option(None, "--end-frame", help="Last frame index (inclusive)."),
    fps: int | None = typer.Option(None, "--fps", min=1, max=240, help="Override scene FPS."),
    width: int | None = typer.Option(None, "--width", min=16, help="Override video width (even)."),
    height: int | None = typer.Option(
        None, "--height", min=16, help="Override video height (even)."
    ),
    codec: str = typer.Option("libx264", "--codec", help="FFmpeg video codec (default: libx264)."),
    crf: int = typer.Option(
        18, "--crf", min=0, max=51, help="Quality CRF (lower = higher quality)."
    ),
    preset: str = typer.Option("medium", "--preset", help="FFmpeg encoder speed preset."),
    samples: int = typer.Option(4, "--samples", help="MSAA sample count (1 or 4)."),
    shadow_size: int = typer.Option(1024, "--shadow-size", min=64, help="Shadow map resolution."),
    shadows: bool = typer.Option(True, "--shadows/--no-shadows", help="Enable shadow map."),
    camera: str | None = typer.Option(None, "--camera", help="Optional camera ID override."),
    keep_frames: Path | None = typer.Option(
        None, "--keep-frames", help="Optional directory to also retain raw PNG sequence."
    ),
    backend: GpuBackend = typer.Option("auto", "--backend", help="GPU backend: auto|d3d12|vulkan."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Render an animated scene headlessly and export directly to MP4 video via FFmpeg."""
    try:
        from hce.export.video import export_video

        scene = load_scene(scene_path)
        res = export_video(
            scene,
            out,
            fps=fps,
            width=width,
            height=height,
            start_frame=start_frame,
            end_frame=end_frame,
            codec=codec,
            crf=crf,
            preset=preset,
            samples=samples,
            shadows=shadows,
            shadow_map_size=shadow_size,
            camera_id=camera,
            backend=backend,
            base_dir=scene_path.parent,
            keep_frames_dir=keep_frames,
        )
        _emit_ok("export", res.to_metadata_dict(), as_json=as_json)
    except HCEError as exc:
        _emit_error("export", exc, as_json=as_json)


@app.command("render-frame")
def cmd_render_frame(
    scene_path: Path = typer.Argument(..., help="Scene file path (.json or .yaml)."),
    out: Path = typer.Option(..., "--out", "-o", help="Output PNG path."),
    time: float = typer.Option(0.0, "--time", help="Timestamp in seconds."),
    width: int | None = typer.Option(None, "--width", min=16, help="Override render width."),
    height: int | None = typer.Option(None, "--height", min=16, help="Override render height."),
    camera: str | None = typer.Option(None, "--camera", help="Optional camera ID override."),
    samples: int = typer.Option(4, "--samples", help="MSAA sample count (1 or 4)."),
    shadow_size: int = typer.Option(1024, "--shadow-size", min=64, help="Shadow map resolution."),
    shadows: bool = typer.Option(True, "--shadows/--no-shadows", help="Enable shadow map."),
    backend: GpuBackend = typer.Option("auto", "--backend", help="GPU backend: auto|d3d12|vulkan."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Render a full-quality single headless frame to PNG."""
    try:
        from hce.export.png import save_png
        from hce.renderer.engine import HeadlessRenderer, RenderConfig

        scene = load_scene(scene_path)
        renderer = HeadlessRenderer(backend=backend)
        result = renderer.render(
            scene,
            RenderConfig(
                width=width,
                height=height,
                samples=samples,
                shadows=shadows,
                shadow_map_size=shadow_size,
                camera_id=camera,
                time=time,
                base_dir=scene_path.parent,
            ),
        )
        saved = save_png(result.image, out)
        payload = result.to_metadata_dict()
        payload["output"] = str(saved)
        _emit_ok("render-frame", payload, as_json=as_json)
    except HCEError as exc:
        _emit_error("render-frame", exc, as_json=as_json)


@asset_app.command("init")
def cmd_asset_init(
    directory: Path = typer.Argument(
        Path("assets"), help="Root directory for the HCE assets taxonomy."
    ),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Scaffold the canonical assets/ directory structure and catalog manifest."""
    try:
        from hce.assets.registry import init_asset_workspace

        root = init_asset_workspace(directory)
        _emit_ok(
            "asset init",
            {"assets_root": str(root), "catalog": str(root / "manifests" / "catalog.json")},
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("asset init", exc, as_json=as_json)


@asset_app.command("register")
def cmd_asset_register(
    asset_dir: Path = typer.Argument(..., help="Directory containing the asset payload file."),
    asset_id: str = typer.Option(..., "--id", help="Unique asset identifier."),
    file_name: str = typer.Option(..., "--file", help="Relative primary file inside asset_dir."),
    name: str | None = typer.Option(None, "--name", help="Human-readable asset name."),
    kind: Literal["mesh", "sprite", "backdrop", "texture", "material_pack"] = typer.Option(
        "mesh", "--kind", help="Asset kind."
    ),
    category: str = typer.Option("props", "--category", help="Asset category folder/label."),
    style: str = typer.Option("stylized", "--style", help="Visual style tag."),
    source: Literal["handcrafted", "procedural", "ai_generated", "imported"] = typer.Option(
        "imported", "--source", help="Asset provenance source."
    ),
    tags: str = typer.Option("", "--tags", help="Comma-separated search tags."),
    pivot: Literal["bottom_center", "center", "origin"] = typer.Option(
        "bottom_center", "--pivot", help="Declared asset pivot convention."
    ),
    alpha_mode: Literal["opaque", "cutout", "blend"] = typer.Option(
        "opaque", "--alpha-mode", help="Alpha mode (opaque|cutout|blend)."
    ),
    assets_root: Path = typer.Option(Path("assets"), "--assets-root", help="Assets root folder."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Register an asset directory with versioned asset.json and rebuild the catalog."""
    try:
        from hce.assets.registry import AssetRegistry
        from hce.assets.schema import AssetMetadata

        tag_list = [t.strip() for t in tags.split(",") if t.strip()]
        meta = AssetMetadata(
            id=asset_id,
            name=name or asset_id,
            kind=kind,
            category=category,
            style=style,
            source=source,
            file=file_name,
            tags=tag_list,
            pivot=pivot,
            alpha_mode=alpha_mode,
        )
        reg = AssetRegistry(assets_root)
        meta_path = reg.register(asset_dir, meta, rebuild_catalog=True)
        _emit_ok(
            "asset register",
            {
                "id": meta.id,
                "metadata_path": str(meta_path),
                "catalog": str(reg.catalog_path),
            },
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("asset register", exc, as_json=as_json)


@asset_app.command("import")
def cmd_asset_import(
    source_file: Path = typer.Argument(..., help="External .glb, .gltf, or .obj mesh file."),
    asset_id: str = typer.Option(..., "--id", help="Unique asset ID to register."),
    name: str | None = typer.Option(None, "--name", help="Human-readable asset name."),
    category: str = typer.Option("props", "--category", help="Library category subfolder."),
    style: str = typer.Option("stylized", "--style", help="Visual style label."),
    tags: str = typer.Option("", "--tags", help="Comma-separated search tags."),
    up_axis: Literal["y", "z"] = typer.Option("y", "--up-axis", help="Source mesh up axis (y|z)."),
    scale: float = typer.Option(1.0, "--scale", min=1e-6, help="Uniform scale multiplier."),
    target_height: float | None = typer.Option(
        None, "--target-height", min=1e-6, help="Optional target height in meters."
    ),
    pivot: Literal["bottom_center", "center", "origin"] = typer.Option(
        "bottom_center", "--pivot", help="Target pivot alignment."
    ),
    flat_shaded: bool = typer.Option(
        False, "--flat-shaded", help="Convert to flat low-poly facets."
    ),
    assets_root: Path = typer.Option(Path("assets"), "--assets-root", help="Assets root folder."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Import and normalize a .glb/.gltf/.obj mesh into assets/library/<category>/<id>/."""
    try:
        from hce.assets.importer import import_mesh_asset
        from hce.assets.registry import AssetRegistry, init_asset_workspace

        root = init_asset_workspace(assets_root)
        dest_dir = root / "library" / category / asset_id
        tag_list = [t.strip() for t in tags.split(",") if t.strip()]
        meta, info, glb_path = import_mesh_asset(
            source_file,
            dest_dir,
            asset_id=asset_id,
            name=name,
            category=category,
            style=style,
            tags=tag_list,
            up_axis=up_axis,
            scale_factor=scale,
            target_height_m=target_height,
            pivot=pivot,
            flat_shaded=flat_shaded,
        )
        reg = AssetRegistry(root)
        meta_path = reg.register(dest_dir, meta, rebuild_catalog=True)
        _emit_ok(
            "asset import",
            {
                "id": meta.id,
                "model_path": str(glb_path),
                "metadata_path": str(meta_path),
                "triangles": info.mesh.triangle_count,
                "vertices": info.mesh.vertex_count,
                "dimensions": list(meta.dimensions or ()),
                "scale_applied": info.scale_applied,
            },
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("asset import", exc, as_json=as_json)


@asset_app.command("cutout")
def cmd_asset_cutout(
    input_image: Path = typer.Argument(..., help="Input PNG/JPG image on solid background."),
    output: Path = typer.Option(..., "--output", "-o", help="Output defringed RGBA PNG path."),
    threshold: float = typer.Option(42.0, "--threshold", min=0.0, help="Background RGB distance."),
    feather: float = typer.Option(14.0, "--feather", min=0.0, help="Soft edge feather range."),
    pad: int = typer.Option(4, "--pad", min=0, help="Transparent border padding in pixels."),
    no_crop: bool = typer.Option(False, "--no-crop", help="Disable tight opaque bounding crop."),
    flip: bool = typer.Option(False, "--flip", help="Flip sprite horizontally."),
    register_id: str | None = typer.Option(
        None, "--register-id", help="Optional asset ID to register in assets/library/<category>/."
    ),
    category: str = typer.Option("sprites", "--category", help="Category when registering."),
    style: str = typer.Option("stylized", "--style", help="Visual style when registering."),
    tags: str = typer.Option("", "--tags", help="Comma-separated tags when registering."),
    assets_root: Path = typer.Option(Path("assets"), "--assets-root", help="Assets root folder."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Remove solid background, defringe edges, and pad a 2D sprite PNG for clean 3D billboards."""
    try:
        from hce.assets.cutout import CutoutOptions, process_sprite_cutout
        from hce.assets.registry import AssetRegistry, init_asset_workspace
        from hce.assets.schema import AssetMetadata

        opts = CutoutOptions(
            threshold=threshold,
            feather=feather,
            pad_px=pad,
            crop_tight=not no_crop,
            flip_horizontal=flip,
        )
        res = process_sprite_cutout(input_image, output, opts)
        payload: dict[str, Any] = {
            "output": str(res.output_path),
            "width": res.width,
            "height": res.height,
            "aspect_ratio": round(res.aspect_ratio, 4),
            "opaque_ratio": round(res.opaque_ratio, 4),
            "bg_color_used": list(res.bg_color_used),
            "defringe_rgb_used": list(res.defringe_rgb_used),
        }

        if register_id is not None:
            root = init_asset_workspace(assets_root)
            dest_dir = root / "library" / category / register_id
            dest_dir.mkdir(parents=True, exist_ok=True)
            copied_png = dest_dir / res.output_path.name
            if copied_png.resolve() != res.output_path.resolve():
                copied_png.write_bytes(res.output_path.read_bytes())
            tag_list = [t.strip() for t in tags.split(",") if t.strip()]
            meta = AssetMetadata(
                id=register_id,
                kind="sprite",
                category=category,
                style=style,
                source="ai_generated",
                file=copied_png.name,
                tags=tag_list,
                pivot="bottom_center",
                alpha_mode="cutout",
                metadata={"width": res.width, "height": res.height},
            )
            reg = AssetRegistry(root)
            meta_path = reg.register(dest_dir, meta, rebuild_catalog=True)
            payload["registered_id"] = register_id
            payload["metadata_path"] = str(meta_path)

        _emit_ok("asset cutout", payload, as_json=as_json)
    except HCEError as exc:
        _emit_error("asset cutout", exc, as_json=as_json)


@asset_app.command("search")
def cmd_asset_search(
    query: str | None = typer.Option(None, "--query", "-q", help="Free-text search terms."),
    category: str | None = typer.Option(None, "--category", help="Filter by category."),
    style: str | None = typer.Option(None, "--style", help="Filter by visual style."),
    kind: Literal["mesh", "sprite", "backdrop", "texture", "material_pack"] | None = typer.Option(
        None, "--kind", help="Filter by asset kind."
    ),
    source: Literal["handcrafted", "procedural", "ai_generated", "imported"] | None = typer.Option(
        None, "--source", help="Filter by asset source."
    ),
    tag: list[str] = typer.Option([], "--tag", help="Required tag (repeatable)."),
    max_triangles: int | None = typer.Option(
        None, "--max-triangles", min=1, help="Filter meshes at or below triangle budget."
    ),
    library_only: bool = typer.Option(False, "--library-only", help="Exclude generated/ tier."),
    assets_root: Path = typer.Option(Path("assets"), "--assets-root", help="Assets root folder."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Search registered local assets for AI-agent reuse before creating new geometry."""
    try:
        from hce.assets.registry import AssetRegistry

        reg = AssetRegistry(assets_root)
        matches = reg.search(
            query=query,
            category=category,
            style=style,
            kind=kind,
            source=source,
            tags=tag or None,
            max_triangles=max_triangles,
            include_generated=not library_only,
        )
        _emit_ok(
            "asset search",
            {
                "count": len(matches),
                "assets": [m.model_dump(mode="json") for m in matches],
            },
            as_json=as_json,
        )
    except HCEError as exc:
        _emit_error("asset search", exc, as_json=as_json)


@asset_app.command("validate")
def cmd_asset_validate(
    target: str = typer.Argument(..., help="Asset directory path, asset.json path, or asset ID."),
    assets_root: Path = typer.Option(Path("assets"), "--assets-root", help="Assets root folder."),
    as_json: bool = typer.Option(False, "--json", help="Emit structured JSON output."),
) -> None:
    """Validate an asset's metadata, mesh/image payload, bounds, and sprite alpha edges."""
    try:
        from hce.assets.registry import AssetRegistry
        from hce.assets.validator import validate_asset

        p = Path(target)
        if p.exists():
            asset_target: Path = p
        else:
            reg = AssetRegistry(assets_root)
            entry = reg.resolve_entry(target)
            asset_target = (reg.root_dir / entry.asset_dir).resolve()

        report = validate_asset(asset_target)
        _emit_ok("asset validate", report.model_dump(mode="json"), as_json=as_json)
        if not report.valid:
            raise typer.Exit(code=1)
    except HCEError as exc:
        _emit_error("asset validate", exc, as_json=as_json)


if __name__ == "__main__":
    app()
