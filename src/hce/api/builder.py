"""High-level ergonomic Python API for procedural scene authoring."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from hce.scene.graph import EvaluatedScene, Scene
from hce.scene.io import SerializationFormat, load_scene, save_scene
from hce.scene.schema import (
    AnimationClipSpec,
    AssetMeshGeometry,
    BevelBoxGeometry,
    CameraSpec,
    ColorRGBA,
    ConeGeometry,
    CubeGeometry,
    CustomMeshGeometry,
    CylinderGeometry,
    Element2DSpec,
    ExtrudeGeometry,
    FogConfig,
    GeometrySpec,
    ImagePlaneGeometry,
    KeyframeSpec,
    LatheGeometry,
    Layer2DSpec,
    LightSpec,
    LineArtConfig,
    LoftGeometry,
    MaterialSpec,
    MotionModifierSpec,
    PlaneGeometry,
    PostProcessConfig,
    ProceduralWaveGeometry,
    PropertyTrackSpec,
    SceneObject,
    ShotSpec,
    SphereGeometry,
    SpriteGeometry,
    Stroke3DGeometry,
    TransformSpec,
    Vec3Tuple,
)


def _to_vec3(values: Sequence[float]) -> Vec3Tuple:
    if len(values) != 3:
        raise ValueError(f"Expected 3-element vector, got {len(values)} values")
    return (float(values[0]), float(values[1]), float(values[2]))


class SceneBuilder:
    """Fluent builder around Scene for AI Agents and procedural Python scripts."""

    def __init__(self, scene: Scene) -> None:
        self._scene = scene

    @classmethod
    def create(
        cls,
        name: str = "untitled_scene",
        *,
        description: str = "",
        fps: int = 30,
        duration: float = 5.0,
        resolution: tuple[int, int] = (1280, 720),
    ) -> SceneBuilder:
        return cls(
            Scene.create(
                name=name,
                description=description,
                fps=fps,
                duration=duration,
                resolution=resolution,
            )
        )

    @classmethod
    def load(cls, path: str | Path) -> SceneBuilder:
        return cls(load_scene(path))

    @property
    def scene(self) -> Scene:
        return self._scene

    def add_material(
        self,
        material_id: str,
        *,
        name: str | None = None,
        style: Literal["flat", "gradient", "toon"] = "toon",
        base_color: ColorRGBA = (0.8, 0.8, 0.8, 1.0),
        secondary_color: ColorRGBA | None = None,
        opacity: float = 1.0,
        toon_steps: int = 3,
        texture_path: str | None = None,
        texture_wrap: Literal["repeat", "clamp"] = "repeat",
        asset_id: str | None = None,
        assets_root: str | None = None,
        normal_map_path: str | None = None,
        normal_strength: float = 1.0,
        roughness: float = 0.45,
        roughness_map_path: str | None = None,
        receive_fog: bool = True,
    ) -> SceneBuilder:
        self._scene.add_material(
            MaterialSpec(
                id=material_id,
                name=name or material_id,
                style=style,
                base_color=base_color,
                secondary_color=secondary_color,
                opacity=opacity,
                toon_steps=toon_steps,
                texture_path=texture_path,
                texture_wrap=texture_wrap,
                asset_id=asset_id,
                assets_root=assets_root,
                normal_map_path=normal_map_path,
                normal_strength=normal_strength,
                roughness=roughness,
                roughness_map_path=roughness_map_path,
                receive_fog=receive_fog,
            )
        )
        return self

    def add_camera(
        self,
        camera_id: str = "main_camera",
        *,
        name: str | None = None,
        projection: Literal["perspective", "orthographic"] = "perspective",
        position: Sequence[float] = (0.0, 2.0, 6.0),
        target: Sequence[float] = (0.0, 0.0, 0.0),
        up: Sequence[float] = (0.0, 1.0, 0.0),
        fov_deg: float = 45.0,
        ortho_size: float = 5.0,
        near: float = 0.1,
        far: float = 200.0,
        active: bool = True,
    ) -> SceneBuilder:
        self._scene.add_camera(
            CameraSpec(
                id=camera_id,
                name=name or camera_id,
                projection=projection,
                position=_to_vec3(position),
                target=_to_vec3(target),
                up=_to_vec3(up),
                fov_deg=fov_deg,
                ortho_size=ortho_size,
                near=near,
                far=far,
            ),
            set_active=active,
        )
        return self

    def add_light(
        self,
        light_id: str,
        *,
        name: str | None = None,
        light_type: Literal["directional", "ambient", "point", "spot"] = "directional",
        color: ColorRGBA = (1.0, 0.98, 0.94, 1.0),
        intensity: float = 1.0,
        direction: Sequence[float] = (-0.5, -1.0, -0.4),
        position: Sequence[float] = (3.0, 4.0, 3.0),
        radius: float = 12.0,
        inner_cone_deg: float = 18.0,
        outer_cone_deg: float = 32.0,
        cast_shadows: bool = True,
    ) -> SceneBuilder:
        self._scene.add_light(
            LightSpec(
                id=light_id,
                name=name or light_id,
                type=light_type,
                color=color,
                intensity=intensity,
                direction=_to_vec3(direction),
                position=_to_vec3(position),
                radius=radius,
                inner_cone_deg=inner_cone_deg,
                outer_cone_deg=outer_cone_deg,
                cast_shadows=cast_shadows,
            )
        )
        return self

    def _add_node(
        self,
        object_id: str,
        geometry: GeometrySpec | None,
        *,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        visible: bool = True,
        material_id: str | None = None,
        outline_enabled: bool = True,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        self._scene.add_object(
            SceneObject(
                id=object_id,
                name=name or object_id,
                parent_id=parent_id,
                visible=visible,
                transform=TransformSpec(
                    position=_to_vec3(position),
                    rotation=_to_vec3(rotation),
                    scale=_to_vec3(scale),
                ),
                geometry=geometry,
                material_id=material_id,
                outline_enabled=outline_enabled,
                tags=list(tags),
            )
        )
        return self

    def add_group(
        self,
        object_id: str,
        *,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            None,
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            tags=tags,
        )

    def add_cube(
        self,
        object_id: str,
        *,
        width: float = 1.0,
        height: float = 1.0,
        depth: float = 1.0,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            CubeGeometry(width=width, height=height, depth=depth),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            tags=tags,
        )

    def add_sphere(
        self,
        object_id: str,
        *,
        radius: float = 0.5,
        segments: int = 24,
        rings: int = 16,
        flat_shaded: bool = False,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            SphereGeometry(
                radius=radius,
                segments=segments,
                rings=rings,
                flat_shaded=flat_shaded,
            ),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            tags=tags,
        )

    def add_plane(
        self,
        object_id: str,
        *,
        width: float = 1.0,
        depth: float = 1.0,
        subdivisions_x: int = 1,
        subdivisions_z: int = 1,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        outline_enabled: bool = True,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            PlaneGeometry(
                width=width,
                depth=depth,
                subdivisions_x=subdivisions_x,
                subdivisions_z=subdivisions_z,
            ),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            outline_enabled=outline_enabled,
            tags=tags,
        )

    def add_cylinder(
        self,
        object_id: str,
        *,
        radius_top: float = 0.5,
        radius_bottom: float = 0.5,
        height: float = 1.0,
        segments: int = 24,
        capped: bool = True,
        flat_shaded: bool = False,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            CylinderGeometry(
                radius_top=radius_top,
                radius_bottom=radius_bottom,
                height=height,
                segments=segments,
                capped=capped,
                flat_shaded=flat_shaded,
            ),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            tags=tags,
        )

    def add_cone(
        self,
        object_id: str,
        *,
        radius: float = 0.5,
        height: float = 1.0,
        segments: int = 24,
        capped: bool = True,
        flat_shaded: bool = False,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            ConeGeometry(
                radius=radius,
                height=height,
                segments=segments,
                capped=capped,
                flat_shaded=flat_shaded,
            ),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            tags=tags,
        )

    def add_custom_mesh(
        self,
        object_id: str,
        *,
        vertices: Sequence[Sequence[float]],
        indices: Sequence[Sequence[int]],
        normals: Sequence[Sequence[float]] | None = None,
        uvs: Sequence[Sequence[float]] | None = None,
        flat_shaded: bool = False,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            CustomMeshGeometry(
                vertices=[_to_vec3(v) for v in vertices],
                indices=[(int(t[0]), int(t[1]), int(t[2])) for t in indices],
                normals=[_to_vec3(n) for n in normals] if normals is not None else None,
                uvs=[(float(u[0]), float(u[1])) for u in uvs] if uvs is not None else None,
                flat_shaded=flat_shaded,
            ),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            tags=tags,
        )

    def add_procedural_wave(
        self,
        object_id: str,
        *,
        width: float = 4.0,
        depth: float = 4.0,
        subdivisions_x: int = 16,
        subdivisions_z: int = 16,
        amplitude: float = 0.35,
        frequency: float = 1.5,
        phase: float = 0.0,
        flat_shaded: bool = True,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            ProceduralWaveGeometry(
                width=width,
                depth=depth,
                subdivisions_x=subdivisions_x,
                subdivisions_z=subdivisions_z,
                amplitude=amplitude,
                frequency=frequency,
                phase=phase,
                flat_shaded=flat_shaded,
            ),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            tags=tags,
        )

    def add_extrude(
        self,
        object_id: str,
        *,
        points_2d: Sequence[tuple[float, float]],
        depth: float = 1.0,
        cap_top: bool = True,
        cap_bottom: bool = True,
        bevel_width: float = 0.0,
        bevel_segments: int = 1,
        flat_shaded: bool = False,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        outline_enabled: bool = True,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            ExtrudeGeometry(
                points_2d=[(float(p[0]), float(p[1])) for p in points_2d],
                depth=depth,
                cap_top=cap_top,
                cap_bottom=cap_bottom,
                bevel_width=bevel_width,
                bevel_segments=bevel_segments,
                flat_shaded=flat_shaded,
            ),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            outline_enabled=outline_enabled,
            tags=tags,
        )

    def add_bevel_box(
        self,
        object_id: str,
        *,
        width: float = 1.0,
        height: float = 1.0,
        depth: float = 1.0,
        bevel_radius: float = 0.08,
        segments: int = 2,
        flat_shaded: bool = False,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        outline_enabled: bool = True,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            BevelBoxGeometry(
                width=width,
                height=height,
                depth=depth,
                bevel_radius=bevel_radius,
                segments=segments,
                flat_shaded=flat_shaded,
            ),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            outline_enabled=outline_enabled,
            tags=tags,
        )

    def add_lathe(
        self,
        object_id: str,
        *,
        profile_ry: Sequence[tuple[float, float]],
        segments: int = 24,
        angle_deg: float = 360.0,
        flat_shaded: bool = False,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        outline_enabled: bool = True,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            LatheGeometry(
                profile_ry=[(float(r), float(y)) for r, y in profile_ry],
                segments=segments,
                angle_deg=angle_deg,
                flat_shaded=flat_shaded,
            ),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            outline_enabled=outline_enabled,
            tags=tags,
        )

    def add_loft(
        self,
        object_id: str,
        *,
        profiles_3d: Sequence[Sequence[Sequence[float]]],
        closed_ring: bool = True,
        closed_loft: bool = False,
        cap_ends: bool = True,
        flat_shaded: bool = False,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        outline_enabled: bool = True,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            LoftGeometry(
                profiles_3d=[[_to_vec3(pt) for pt in ring] for ring in profiles_3d],
                closed_ring=closed_ring,
                closed_loft=closed_loft,
                cap_ends=cap_ends,
                flat_shaded=flat_shaded,
            ),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            outline_enabled=outline_enabled,
            tags=tags,
        )

    def add_asset_mesh(
        self,
        object_id: str,
        *,
        asset_id: str | None = None,
        mesh_path: str | None = None,
        assets_root: str | None = None,
        up_axis: Literal["y", "z"] = "y",
        scale_factor: float = 1.0,
        target_height_m: float | None = None,
        pivot: Literal["bottom_center", "center", "origin"] = "origin",
        flat_shaded: bool = False,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        outline_enabled: bool = True,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            AssetMeshGeometry(
                asset_id=asset_id,
                mesh_path=mesh_path,
                assets_root=assets_root,
                up_axis=up_axis,
                scale_factor=scale_factor,
                target_height_m=target_height_m,
                pivot=pivot,
                flat_shaded=flat_shaded,
            ),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            outline_enabled=outline_enabled,
            tags=tags,
        )

    def add_image_plane(
        self,
        object_id: str,
        *,
        width: float = 1.0,
        height: float = 1.0,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        outline_enabled: bool = False,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            ImagePlaneGeometry(width=width, height=height),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            outline_enabled=outline_enabled,
            tags=tags,
        )

    def add_sprite(
        self,
        object_id: str,
        *,
        width: float = 1.0,
        height: float = 1.0,
        billboard: Literal["spherical", "cylindrical"] = "spherical",
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        outline_enabled: bool = False,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            SpriteGeometry(width=width, height=height, billboard=billboard),
            name=name,
            parent_id=parent_id,
            position=position,
            scale=scale,
            material_id=material_id,
            outline_enabled=outline_enabled,
            tags=tags,
        )

    def add_stroke_3d(
        self,
        object_id: str,
        points: Sequence[Sequence[float]],
        *,
        width: float = 0.06,
        closed: bool = False,
        radial_segments: int = 6,
        name: str | None = None,
        parent_id: str | None = None,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        material_id: str | None = None,
        outline_enabled: bool = True,
        tags: Sequence[str] = (),
    ) -> SceneBuilder:
        return self._add_node(
            object_id,
            Stroke3DGeometry(
                points=[_to_vec3(p) for p in points],
                width=width,
                closed=closed,
                radial_segments=radial_segments,
            ),
            name=name,
            parent_id=parent_id,
            position=position,
            rotation=rotation,
            scale=scale,
            material_id=material_id,
            outline_enabled=outline_enabled,
            tags=tags,
        )

    def set_line_art(
        self,
        *,
        enabled: bool = True,
        color: ColorRGBA = (0.06, 0.07, 0.11, 1.0),
        thickness: float = 1.5,
        depth_threshold: float = 0.06,
        normal_threshold: float = 0.42,
        use_inverted_hull: bool = False,
        hull_width: float = 0.025,
    ) -> SceneBuilder:
        self._scene.set_line_art(
            LineArtConfig(
                enabled=enabled,
                color=color,
                thickness=thickness,
                depth_threshold=depth_threshold,
                normal_threshold=normal_threshold,
                use_inverted_hull=use_inverted_hull,
                hull_width=hull_width,
            )
        )
        return self

    def add_2d_layer(
        self,
        layer_id: str,
        *,
        placement: Literal["background", "foreground"] = "foreground",
        elements: Sequence[Element2DSpec] = (),
        opacity: float = 1.0,
        visible: bool = True,
        name: str | None = None,
    ) -> SceneBuilder:
        self._scene.add_2d_layer(
            Layer2DSpec(
                id=layer_id,
                name=name or layer_id,
                placement=placement,
                visible=visible,
                opacity=opacity,
                elements=list(elements),
            )
        )
        return self

    def set_fog(
        self,
        *,
        enabled: bool = True,
        mode: Literal["linear", "exp", "exp2"] = "linear",
        color: ColorRGBA = (0.88, 0.90, 0.84, 1.0),
        start: float = 10.0,
        end: float = 45.0,
        density: float = 0.035,
        height_falloff: float = 0.0,
        height_base: float = 0.0,
        affect_backdrops: bool = False,
    ) -> SceneBuilder:
        self._scene.set_fog(
            FogConfig(
                enabled=enabled,
                mode=mode,
                color=color,
                start=start,
                end=end,
                density=density,
                height_falloff=height_falloff,
                height_base=height_base,
                affect_backdrops=affect_backdrops,
            )
        )
        return self

    def set_post_process(
        self,
        *,
        enabled: bool = True,
        exposure: float = 1.0,
        contrast: float = 1.0,
        saturation: float = 1.0,
        tint: Sequence[float] = (1.0, 1.0, 1.0),
        vignette_strength: float = 0.0,
        vignette_softness: float = 0.55,
        bloom_strength: float = 0.0,
        bloom_threshold: float = 0.78,
    ) -> SceneBuilder:
        self._scene.set_post_process(
            PostProcessConfig(
                enabled=enabled,
                exposure=exposure,
                contrast=contrast,
                saturation=saturation,
                tint=_to_vec3(tint),
                vignette_strength=vignette_strength,
                vignette_softness=vignette_softness,
                bloom_strength=bloom_strength,
                bloom_threshold=bloom_threshold,
            )
        )
        return self

    def add_shot(
        self,
        shot_id: str,
        *,
        camera_id: str,
        start_time: float,
        end_time: float,
        transition: Literal["cut", "fade_black"] = "cut",
        transition_duration: float = 0.0,
        name: str | None = None,
    ) -> SceneBuilder:
        self._scene.add_shot(
            ShotSpec(
                id=shot_id,
                name=name or shot_id,
                camera_id=camera_id,
                start_time=start_time,
                end_time=end_time,
                transition=transition,
                transition_duration=transition_duration,
            )
        )
        return self

    def orbit_camera(
        self,
        camera_id: str,
        *,
        center: Sequence[float] = (0.0, 1.0, 0.0),
        radius: float = 6.5,
        start_angle_deg: float = -35.0,
        end_angle_deg: float = 45.0,
        height_start: float = 3.0,
        height_end: float | None = None,
        start_time: float = 0.0,
        end_time: float = 3.0,
        samples: int = 24,
        easing: str = "ease_in_out_sine",
        clip_id: str | None = None,
    ) -> SceneBuilder:
        from hce.renderer.choreography import create_orbit_camera_clip

        clip = create_orbit_camera_clip(
            camera_id,
            center=center,
            radius=radius,
            start_angle_deg=start_angle_deg,
            end_angle_deg=end_angle_deg,
            height_start=height_start,
            height_end=height_end,
            start_time=start_time,
            end_time=end_time,
            samples=samples,
            easing=easing,
            clip_id=clip_id,
        )
        self._scene.add_animation_clip(clip)
        return self

    def dolly_camera(
        self,
        camera_id: str,
        *,
        start_pos: Sequence[float],
        end_pos: Sequence[float],
        start_target: Sequence[float],
        end_target: Sequence[float],
        start_time: float = 0.0,
        end_time: float = 2.5,
        easing: str = "ease_in_out_cubic",
        arc_height: float = 0.0,
        fov_start: float | None = None,
        fov_end: float | None = None,
        clip_id: str | None = None,
    ) -> SceneBuilder:
        from hce.renderer.choreography import create_dolly_camera_clip

        clip = create_dolly_camera_clip(
            camera_id,
            start_pos=start_pos,
            end_pos=end_pos,
            start_target=start_target,
            end_target=end_target,
            start_time=start_time,
            end_time=end_time,
            easing=easing,
            arc_height=arc_height,
            fov_start=fov_start,
            fov_end=fov_end,
            clip_id=clip_id,
        )
        self._scene.add_animation_clip(clip)
        return self

    def evaluate(self, time: float = 0.0) -> EvaluatedScene:
        return self._scene.evaluate(time=time)

    def add_animation_clip(self, clip: AnimationClipSpec) -> SceneBuilder:
        self._scene.add_animation_clip(clip)
        return self

    def animate_object(
        self,
        object_id: str,
        prop: Literal["position", "rotation", "scale"],
        keyframes: Sequence[KeyframeSpec],
        *,
        clip_id: str | None = None,
        blend_mode: Literal["override", "additive"] = "override",
        modifiers: Sequence[MotionModifierSpec] = (),
        start_time: float = 0.0,
        end_time: float | None = None,
        time_scale: float = 1.0,
        loop: bool = False,
        weight: float = 1.0,
    ) -> SceneBuilder:
        existing_count = len(self._scene.list_animation_clips())
        cid = clip_id or f"clip_{object_id}_{prop}_{existing_count + 1}"
        track = PropertyTrackSpec(
            target_id=object_id,
            target_kind="object",
            property=prop,
            blend_mode=blend_mode,
            keyframes=list(keyframes),
            modifiers=list(modifiers),
        )
        self._scene.add_animation_clip(
            AnimationClipSpec(
                id=cid,
                start_time=start_time,
                end_time=end_time,
                time_scale=time_scale,
                loop=loop,
                weight=weight,
                tracks=[track],
            )
        )
        return self

    def animate_camera(
        self,
        camera_id: str,
        prop: Literal["position", "target", "fov_deg", "ortho_size"],
        keyframes: Sequence[KeyframeSpec],
        *,
        clip_id: str | None = None,
        blend_mode: Literal["override", "additive"] = "override",
        modifiers: Sequence[MotionModifierSpec] = (),
        start_time: float = 0.0,
        end_time: float | None = None,
        time_scale: float = 1.0,
        loop: bool = False,
        weight: float = 1.0,
    ) -> SceneBuilder:
        existing_count = len(self._scene.list_animation_clips())
        cid = clip_id or f"clip_cam_{camera_id}_{prop}_{existing_count + 1}"
        track = PropertyTrackSpec(
            target_id=camera_id,
            target_kind="camera",
            property=prop,
            blend_mode=blend_mode,
            keyframes=list(keyframes),
            modifiers=list(modifiers),
        )
        self._scene.add_animation_clip(
            AnimationClipSpec(
                id=cid,
                start_time=start_time,
                end_time=end_time,
                time_scale=time_scale,
                loop=loop,
                weight=weight,
                tracks=[track],
            )
        )
        return self

    def save(self, path: str | Path, *, fmt: SerializationFormat = "auto") -> Path:
        return save_scene(self._scene, path, fmt=fmt)


def create_scene(
    name: str = "untitled_scene",
    *,
    description: str = "",
    fps: int = 30,
    duration: float = 5.0,
    resolution: tuple[int, int] = (1280, 720),
) -> SceneBuilder:
    """Create a new SceneBuilder instance."""
    return SceneBuilder.create(
        name=name,
        description=description,
        fps=fps,
        duration=duration,
        resolution=resolution,
    )
