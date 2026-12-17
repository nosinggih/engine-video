"""Versioned machine-readable scene schema (Pydantic v2)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION = "1.1"

Vec3Tuple = tuple[float, float, float]
ColorRGBA = tuple[float, float, float, float]


class TransformSpec(BaseModel):
    """Local 3D transform (right-handed Y-up, Euler XYZ in degrees)."""

    model_config = ConfigDict(extra="forbid")

    position: Vec3Tuple = (0.0, 0.0, 0.0)
    rotation: Vec3Tuple = (0.0, 0.0, 0.0)
    scale: Vec3Tuple = (1.0, 1.0, 1.0)


class CubeGeometry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["cube"] = "cube"
    width: float = Field(default=1.0, gt=0.0)
    height: float = Field(default=1.0, gt=0.0)
    depth: float = Field(default=1.0, gt=0.0)


class SphereGeometry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["sphere"] = "sphere"
    radius: float = Field(default=0.5, gt=0.0)
    segments: int = Field(default=24, ge=3)
    rings: int = Field(default=16, ge=2)
    flat_shaded: bool = False


class PlaneGeometry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["plane"] = "plane"
    width: float = Field(default=1.0, gt=0.0)
    depth: float = Field(default=1.0, gt=0.0)
    subdivisions_x: int = Field(default=1, ge=1)
    subdivisions_z: int = Field(default=1, ge=1)


class CylinderGeometry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["cylinder"] = "cylinder"
    radius_top: float = Field(default=0.5, ge=0.0)
    radius_bottom: float = Field(default=0.5, ge=0.0)
    height: float = Field(default=1.0, gt=0.0)
    segments: int = Field(default=24, ge=3)
    capped: bool = True
    flat_shaded: bool = False

    @model_validator(mode="after")
    def _validate_non_zero_radii(self) -> CylinderGeometry:
        if self.radius_top == 0.0 and self.radius_bottom == 0.0:
            raise ValueError("Cylinder radius_top and radius_bottom cannot both be zero")
        return self


class ConeGeometry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["cone"] = "cone"
    radius: float = Field(default=0.5, gt=0.0)
    height: float = Field(default=1.0, gt=0.0)
    segments: int = Field(default=24, ge=3)
    capped: bool = True
    flat_shaded: bool = False


class CustomMeshGeometry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["custom_mesh"] = "custom_mesh"
    vertices: list[Vec3Tuple] = Field(min_length=3)
    indices: list[tuple[int, int, int]] = Field(min_length=1)
    normals: list[Vec3Tuple] | None = None
    uvs: list[tuple[float, float]] | None = None
    flat_shaded: bool = False


class ProceduralWaveGeometry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["procedural_wave"] = "procedural_wave"
    width: float = Field(default=4.0, gt=0.0)
    depth: float = Field(default=4.0, gt=0.0)
    subdivisions_x: int = Field(default=16, ge=1)
    subdivisions_z: int = Field(default=16, ge=1)
    amplitude: float = 0.35
    frequency: float = Field(default=1.5, gt=0.0)
    phase: float = 0.0
    flat_shaded: bool = True


class ImagePlaneGeometry(BaseModel):
    """Vertical 2D image plane living in 3D space with full transforms and occlusion."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["image_plane"] = "image_plane"
    width: float = Field(default=1.0, gt=0.0)
    height: float = Field(default=1.0, gt=0.0)


class SpriteGeometry(BaseModel):
    """Camera-facing 2D sprite billboard embedded in 3D world space."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["sprite"] = "sprite"
    width: float = Field(default=1.0, gt=0.0)
    height: float = Field(default=1.0, gt=0.0)
    billboard: Literal["spherical", "cylindrical"] = "spherical"


class Stroke3DGeometry(BaseModel):
    """Grease Pencil-inspired 3D vector stroke rendered as a depth-tested ribbon/tube."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["stroke_3d"] = "stroke_3d"
    points: list[Vec3Tuple] = Field(min_length=2)
    width: float = Field(default=0.06, gt=0.0)
    closed: bool = False
    radial_segments: int = Field(default=6, ge=3, le=24)


class ExtrudeGeometry(BaseModel):
    """Procedural vertical extrusion of a 2D (x, z) polygon with optional bevels."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["extrude"] = "extrude"
    points_2d: list[tuple[float, float]] = Field(min_length=3)
    depth: float = Field(default=1.0, gt=0.0)
    cap_top: bool = True
    cap_bottom: bool = True
    bevel_width: float = Field(default=0.0, ge=0.0)
    bevel_segments: int = Field(default=1, ge=1)
    flat_shaded: bool = False


class BevelBoxGeometry(BaseModel):
    """Watertight rounded/beveled box with analytical normals."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["bevel_box"] = "bevel_box"
    width: float = Field(default=1.0, gt=0.0)
    height: float = Field(default=1.0, gt=0.0)
    depth: float = Field(default=1.0, gt=0.0)
    bevel_radius: float = Field(default=0.08, gt=0.0)
    segments: int = Field(default=2, ge=1)
    flat_shaded: bool = False


class LatheGeometry(BaseModel):
    """Rotational mesh generated by revolving a 2D (radius, y) profile around +Y."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["lathe"] = "lathe"
    profile_ry: list[tuple[float, float]] = Field(min_length=2)
    segments: int = Field(default=24, ge=3)
    angle_deg: float = Field(default=360.0, gt=0.0, le=360.0)
    flat_shaded: bool = False


class LoftGeometry(BaseModel):
    """Skinned 3D mesh connecting an ordered sequence of 3D cross-section rings."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["loft"] = "loft"
    profiles_3d: list[list[Vec3Tuple]] = Field(min_length=2)
    closed_ring: bool = True
    closed_loft: bool = False
    cap_ends: bool = True
    flat_shaded: bool = False


class AssetMeshGeometry(BaseModel):
    """External 3D mesh loaded from the local AssetRegistry (asset_id) or a .glb/.gltf/.obj path."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["asset_mesh"] = "asset_mesh"
    asset_id: str | None = None
    mesh_path: str | None = None
    assets_root: str | None = None
    up_axis: Literal["y", "z"] = "y"
    scale_factor: float = Field(default=1.0, gt=0.0)
    target_height_m: float | None = Field(default=None, gt=0.0)
    pivot: Literal["bottom_center", "center", "origin"] = "origin"
    flat_shaded: bool = False

    @model_validator(mode="after")
    def _validate_source(self) -> AssetMeshGeometry:
        if not self.asset_id and not self.mesh_path:
            raise ValueError("AssetMeshGeometry requires either 'asset_id' or 'mesh_path'")
        return self


GeometrySpec = Annotated[
    CubeGeometry
    | SphereGeometry
    | PlaneGeometry
    | CylinderGeometry
    | ConeGeometry
    | CustomMeshGeometry
    | ProceduralWaveGeometry
    | ImagePlaneGeometry
    | SpriteGeometry
    | Stroke3DGeometry
    | ExtrudeGeometry
    | BevelBoxGeometry
    | LatheGeometry
    | LoftGeometry
    | AssetMeshGeometry,
    Field(discriminator="type"),
]


class LineArtConfig(BaseModel):
    """Stylized 3D ink outline & crease line-art settings (Pass 3)."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    color: ColorRGBA = (0.06, 0.07, 0.11, 1.0)
    thickness: float = Field(default=1.5, gt=0.0, le=8.0)
    depth_threshold: float = Field(default=0.06, gt=0.0)
    normal_threshold: float = Field(default=0.42, gt=0.0)
    use_inverted_hull: bool = False
    hull_width: float = Field(default=0.025, gt=0.0, le=0.5)


class FogConfig(BaseModel):
    """Atmospheric distance fog / morning haze settings for 3D depth separation."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    mode: Literal["linear", "exp", "exp2"] = "linear"
    color: ColorRGBA = (0.88, 0.90, 0.84, 1.0)
    start: float = Field(default=10.0, ge=0.0)
    end: float = Field(default=45.0, gt=0.0)
    density: float = Field(default=0.035, ge=0.0, le=2.0)
    height_falloff: float = Field(default=0.0, ge=0.0, le=2.0)
    height_base: float = 0.0
    affect_backdrops: bool = False

    @model_validator(mode="after")
    def _validate_fog_range(self) -> FogConfig:
        if self.end <= self.start:
            raise ValueError("Fog end distance must be greater than start distance")
        return self


class PostProcessConfig(BaseModel):
    """Stylized color grading, bloom/glow, and vignette settings (Pass 4)."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    exposure: float = Field(default=1.0, gt=0.0, le=4.0)
    contrast: float = Field(default=1.0, ge=0.2, le=3.0)
    saturation: float = Field(default=1.0, ge=0.0, le=3.0)
    tint: Vec3Tuple = (1.0, 1.0, 1.0)
    vignette_strength: float = Field(default=0.0, ge=0.0, le=1.0)
    vignette_softness: float = Field(default=0.55, gt=0.05, le=1.0)
    bloom_strength: float = Field(default=0.0, ge=0.0, le=1.5)
    bloom_threshold: float = Field(default=0.78, ge=0.1, le=0.99)


class ShotSpec(BaseModel):
    """Multi-shot camera sequencing interval with optional fade-to-black transitions."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str | None = None
    camera_id: str = Field(min_length=1)
    start_time: float = Field(ge=0.0)
    end_time: float = Field(gt=0.0)
    transition: Literal["cut", "fade_black"] = "cut"
    transition_duration: float = Field(default=0.0, ge=0.0)

    @model_validator(mode="after")
    def _validate_shot_window(self) -> ShotSpec:
        if self.name is None:
            self.name = self.id
        if self.end_time <= self.start_time:
            raise ValueError("Shot end_time must be greater than start_time")
        return self


class Line2DElement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["line"] = "line"
    points: list[tuple[float, float]] = Field(min_length=2)
    color: ColorRGBA = (1.0, 1.0, 1.0, 1.0)
    stroke_width: float = Field(default=0.005, gt=0.0)
    closed: bool = False
    fill_color: ColorRGBA | None = None
    line_cap: Literal["butt", "round", "square"] = "round"
    line_join: Literal["miter", "round", "bevel"] = "round"
    dash: list[float] | None = None


class Rect2DElement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["rect"] = "rect"
    x: float
    y: float
    width: float = Field(gt=0.0)
    height: float = Field(gt=0.0)
    corner_radius: float = Field(default=0.0, ge=0.0)
    fill_color: ColorRGBA | None = None
    stroke_color: ColorRGBA | None = None
    stroke_width: float = Field(default=0.0, ge=0.0)


class Circle2DElement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["circle"] = "circle"
    cx: float
    cy: float
    radius: float = Field(gt=0.0)
    fill_color: ColorRGBA | None = None
    stroke_color: ColorRGBA | None = None
    stroke_width: float = Field(default=0.0, ge=0.0)


class Text2DElement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["text"] = "text"
    text: str
    x: float
    y: float
    font_size: float = Field(default=0.045, gt=0.0, le=0.5)
    font_family: str = "Sans"
    bold: bool = True
    color: ColorRGBA = (1.0, 1.0, 1.0, 1.0)
    align: Literal["left", "center", "right"] = "left"
    shadow_color: ColorRGBA | None = None


class Image2DElement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["image"] = "image"
    path: str = Field(min_length=1)
    x: float
    y: float
    width: float = Field(gt=0.0)
    height: float = Field(gt=0.0)
    opacity: float = Field(default=1.0, ge=0.0, le=1.0)


Element2DSpec = Annotated[
    Line2DElement | Rect2DElement | Circle2DElement | Text2DElement | Image2DElement,
    Field(discriminator="type"),
]


class Layer2DSpec(BaseModel):
    """Screen-space 2D vector and overlay composition layer (normalized [0,1] coordinates)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str | None = None
    placement: Literal["background", "foreground"] = "foreground"
    visible: bool = True
    opacity: float = Field(default=1.0, ge=0.0, le=1.0)
    elements: list[Element2DSpec] = Field(default_factory=list)

    @model_validator(mode="after")
    def _default_layer_name(self) -> Layer2DSpec:
        if self.name is None:
            self.name = self.id
        return self


class MaterialSpec(BaseModel):
    """Stylized material definition (validated in Phase 1, rendered in Phase 2+)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str | None = None
    style: Literal["flat", "gradient", "toon"] = "toon"
    base_color: ColorRGBA = (0.8, 0.8, 0.8, 1.0)
    secondary_color: ColorRGBA | None = None
    opacity: float = Field(default=1.0, ge=0.0, le=1.0)
    toon_steps: int = Field(default=3, ge=1, le=8)
    texture_path: str | None = None
    texture_wrap: Literal["repeat", "clamp"] = "repeat"
    asset_id: str | None = None
    assets_root: str | None = None
    normal_map_path: str | None = None
    normal_strength: float = Field(default=1.0, ge=0.0, le=3.0)
    roughness: float = Field(default=0.45, ge=0.04, le=1.0)
    roughness_map_path: str | None = None
    receive_fog: bool = True


class CameraSpec(BaseModel):
    """Camera specification supporting perspective and orthographic projections."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str | None = None
    projection: Literal["perspective", "orthographic"] = "perspective"
    position: Vec3Tuple = (0.0, 2.0, 6.0)
    target: Vec3Tuple = (0.0, 0.0, 0.0)
    up: Vec3Tuple = (0.0, 1.0, 0.0)
    fov_deg: float = Field(default=45.0, gt=1.0, lt=179.0)
    ortho_size: float = Field(default=5.0, gt=0.0)
    near: float = Field(default=0.1, gt=0.0)
    far: float = Field(default=200.0, gt=0.1)

    @model_validator(mode="after")
    def _validate_clip_planes(self) -> CameraSpec:
        if self.far <= self.near:
            raise ValueError("Camera far plane must be greater than near plane")
        return self


class LightSpec(BaseModel):
    """Scene light definition (directional, ambient, point, or spot)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str | None = None
    type: Literal["directional", "ambient", "point", "spot"] = "directional"
    color: ColorRGBA = (1.0, 0.98, 0.94, 1.0)
    intensity: float = Field(default=1.0, ge=0.0)
    direction: Vec3Tuple = (-0.5, -1.0, -0.4)
    position: Vec3Tuple = (3.0, 4.0, 3.0)
    radius: float = Field(default=12.0, gt=0.0)
    inner_cone_deg: float = Field(default=18.0, gt=0.0, lt=89.0)
    outer_cone_deg: float = Field(default=32.0, gt=0.0, lt=90.0)
    cast_shadows: bool = True

    @model_validator(mode="after")
    def _validate_spot_cones(self) -> LightSpec:
        if self.outer_cone_deg < self.inner_cone_deg:
            raise ValueError("Spot light outer_cone_deg must be >= inner_cone_deg")
        return self


class AnticipationModifierSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["anticipation"] = "anticipation"
    duration: float = Field(default=0.25, gt=0.0)
    strength: float = Field(default=0.35, ge=0.0)
    action_time: float | None = None


class SpringFollowThroughModifierSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["spring_follow_through"] = "spring_follow_through"
    stiffness: float = Field(default=18.0, gt=0.1)
    damping_ratio: float = Field(default=0.45, ge=0.05)
    substep_hz: int = Field(default=240, ge=60, le=1000)


class SquashStretchModifierSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["squash_stretch"] = "squash_stretch"
    intensity: float = Field(default=0.25, ge=0.0)
    max_stretch: float = Field(default=1.45, ge=1.0, le=3.0)
    preserve_volume: bool = True


class OscillationModifierSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["oscillation"] = "oscillation"
    axis: Vec3Tuple = (0.0, 1.0, 0.0)
    amplitude: float = 0.15
    frequency: float = Field(default=2.0, gt=0.0)
    phase: float = 0.0
    damping: float = Field(default=0.0, ge=0.0)


class OverlapDelayModifierSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["overlap_delay"] = "overlap_delay"
    delay: float = Field(default=0.12, ge=0.0)


class PosterizeTimeModifierSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["posterize_time"] = "posterize_time"
    hold_frames: int = Field(default=2, ge=1, le=24)


MotionModifierSpec = Annotated[
    AnticipationModifierSpec
    | SpringFollowThroughModifierSpec
    | SquashStretchModifierSpec
    | OscillationModifierSpec
    | OverlapDelayModifierSpec
    | PosterizeTimeModifierSpec,
    Field(discriminator="type"),
]


class KeyframeSpec(BaseModel):
    """A single timestamped keyframe with interpolation & motion parameters."""

    model_config = ConfigDict(extra="forbid")

    time: float = Field(ge=0.0)
    value: Vec3Tuple | float
    interpolation: Literal["step", "linear", "bezier", "arc", "catmull_rom", "slerp"] = "linear"
    easing: str = "linear"
    bezier_handles: tuple[float, float, float, float] | None = None
    arc_height: float = 0.0
    arc_axis: Vec3Tuple = (0.0, 1.0, 0.0)


class PropertyTrackSpec(BaseModel):
    """Animates a single property of an object or camera."""

    model_config = ConfigDict(extra="forbid")

    target_id: str = Field(min_length=1)
    target_kind: Literal["object", "camera"] = "object"
    property: Literal["position", "rotation", "scale", "target", "fov_deg", "ortho_size"]
    blend_mode: Literal["override", "additive"] = "override"
    keyframes: list[KeyframeSpec] = Field(default_factory=list)
    modifiers: list[MotionModifierSpec] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_property_compatibility(self) -> PropertyTrackSpec:
        scalar_props = {"fov_deg", "ortho_size"}
        vec_props = {"position", "rotation", "scale", "target"}
        if self.target_kind == "object" and self.property not in {"position", "rotation", "scale"}:
            raise ValueError(
                f"Object track property must be position/rotation/scale, got '{self.property}'"
            )
        if self.target_kind == "camera" and self.property not in {
            "position",
            "target",
            "fov_deg",
            "ortho_size",
        }:
            raise ValueError(
                f"Camera track property must be position/target/fov_deg/ortho_size, "
                f"got '{self.property}'"
            )
        for kf in self.keyframes:
            if self.property in scalar_props and not isinstance(kf.value, (int, float)):
                raise ValueError(f"Property '{self.property}' requires scalar keyframe values")
            if self.property in vec_props and isinstance(kf.value, (int, float)):
                raise ValueError(f"Property '{self.property}' requires 3D vector keyframe values")
        return self


class AnimationClipSpec(BaseModel):
    """A sequenced collection of property tracks evaluated deterministically on the timeline."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str | None = None
    start_time: float = Field(default=0.0, ge=0.0)
    end_time: float | None = Field(default=None, gt=0.0)
    time_scale: float = Field(default=1.0, gt=0.0)
    loop: bool = False
    weight: float = Field(default=1.0, ge=0.0, le=1.0)
    tracks: list[PropertyTrackSpec] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_window(self) -> AnimationClipSpec:
        if self.name is None:
            self.name = self.id
        if self.end_time is not None and self.end_time <= self.start_time:
            raise ValueError("AnimationClip end_time must be greater than start_time")
        return self


class SceneObject(BaseModel):
    """A node in the 3D scene hierarchy (mesh object or empty group)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str | None = None
    parent_id: str | None = None
    visible: bool = True
    transform: TransformSpec = Field(default_factory=TransformSpec)
    geometry: GeometrySpec | None = None
    material_id: str | None = None
    outline_enabled: bool = True
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _default_name(self) -> SceneObject:
        if self.name is None:
            self.name = self.id
        if self.parent_id == self.id:
            raise ValueError(f"Object '{self.id}' cannot be its own parent")
        return self


class SceneSpec(BaseModel):
    """Top-level serializable scene specification."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = SCHEMA_VERSION
    name: str = Field(default="untitled_scene", min_length=1)
    description: str = ""
    fps: int = Field(default=30, ge=1, le=240)
    duration: float = Field(default=5.0, gt=0.0)
    resolution: tuple[int, int] = (1280, 720)
    background_color: ColorRGBA = (0.08, 0.09, 0.12, 1.0)
    objects: list[SceneObject] = Field(default_factory=list)
    materials: list[MaterialSpec] = Field(default_factory=list)
    cameras: list[CameraSpec] = Field(default_factory=list)
    lights: list[LightSpec] = Field(default_factory=list)
    animations: list[AnimationClipSpec] = Field(default_factory=list)
    layers_2d: list[Layer2DSpec] = Field(default_factory=list)
    line_art: LineArtConfig = Field(default_factory=LineArtConfig)
    fog: FogConfig = Field(default_factory=FogConfig)
    post_process: PostProcessConfig = Field(default_factory=PostProcessConfig)
    shots: list[ShotSpec] = Field(default_factory=list)
    active_camera_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("resolution")
    @classmethod
    def _validate_resolution(cls, value: tuple[int, int]) -> tuple[int, int]:
        width, height = value
        if width < 16 or height < 16:
            raise ValueError("Resolution width and height must be >= 16 pixels")
        return value

    @model_validator(mode="after")
    def _validate_references_and_acyclic_graph(self) -> SceneSpec:
        # 1. Unique IDs
        obj_map: dict[str, SceneObject] = {}
        for obj in self.objects:
            if obj.id in obj_map:
                raise ValueError(f"Duplicate object id: '{obj.id}'")
            obj_map[obj.id] = obj

        mat_ids: set[str] = set()
        for mat in self.materials:
            if mat.id in mat_ids:
                raise ValueError(f"Duplicate material id: '{mat.id}'")
            mat_ids.add(mat.id)

        cam_ids: set[str] = set()
        for cam in self.cameras:
            if cam.id in cam_ids:
                raise ValueError(f"Duplicate camera id: '{cam.id}'")
            cam_ids.add(cam.id)

        light_ids: set[str] = set()
        for light in self.lights:
            if light.id in light_ids:
                raise ValueError(f"Duplicate light id: '{light.id}'")
            light_ids.add(light.id)

        layer_ids: set[str] = set()
        for layer in self.layers_2d:
            if layer.id in layer_ids:
                raise ValueError(f"Duplicate 2D layer id: '{layer.id}'")
            layer_ids.add(layer.id)

        shot_ids: set[str] = set()
        for shot in self.shots:
            if shot.id in shot_ids:
                raise ValueError(f"Duplicate shot id: '{shot.id}'")
            shot_ids.add(shot.id)
            if shot.camera_id not in cam_ids:
                raise ValueError(
                    f"Shot '{shot.id}' references unknown camera '{shot.camera_id}'"
                )

        clip_ids: set[str] = set()
        for clip in self.animations:
            if clip.id in clip_ids:
                raise ValueError(f"Duplicate animation clip id: '{clip.id}'")
            clip_ids.add(clip.id)
            for track in clip.tracks:
                if track.target_kind == "object" and track.target_id not in obj_map:
                    raise ValueError(
                        f"Animation clip '{clip.id}' targets unknown object '{track.target_id}'"
                    )
                if track.target_kind == "camera" and track.target_id not in cam_ids:
                    raise ValueError(
                        f"Animation clip '{clip.id}' targets unknown camera '{track.target_id}'"
                    )

        # 2. Referential integrity
        for obj in self.objects:
            if obj.parent_id is not None and obj.parent_id not in obj_map:
                raise ValueError(
                    f"Object '{obj.id}' references unknown parent_id '{obj.parent_id}'"
                )
            if obj.material_id is not None and obj.material_id not in mat_ids:
                raise ValueError(
                    f"Object '{obj.id}' references unknown material_id '{obj.material_id}'"
                )

        if self.active_camera_id is not None and self.active_camera_id not in cam_ids:
            raise ValueError(
                f"active_camera_id '{self.active_camera_id}' does not match any camera"
            )

        # 3. Acyclic parent-child hierarchy check (3-color DFS)
        state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=visited
        for obj_id in obj_map:
            if state.get(obj_id, 0) != 0:
                continue
            path: list[str] = []
            curr: str | None = obj_id
            while curr is not None:
                st = state.get(curr, 0)
                if st == 1:
                    cycle_start = path.index(curr)
                    cycle_str = " -> ".join([*path[cycle_start:], curr])
                    raise ValueError(f"Cyclic object hierarchy detected: {cycle_str}")
                if st == 2:
                    break
                state[curr] = 1
                path.append(curr)
                curr = obj_map[curr].parent_id
            for visited_id in path:
                state[visited_id] = 2

        return self
