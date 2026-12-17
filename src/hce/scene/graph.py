"""Runtime scene graph manager, hierarchy transforms, and deterministic evaluation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hce.core.errors import (
    CyclicHierarchyError,
    DuplicateObjectError,
    ObjectNotFoundError,
    SceneError,
)
from hce.core.math3d import (
    AABB,
    Mat4Array,
    compose_trs,
    extract_translation,
    transform_points,
)
from hce.geometry.mesh import MeshData
from hce.scene.geometry_builder import build_mesh_from_spec
from hce.scene.schema import (
    SCHEMA_VERSION,
    AnimationClipSpec,
    CameraSpec,
    FogConfig,
    GeometrySpec,
    ImagePlaneGeometry,
    Layer2DSpec,
    LightSpec,
    LineArtConfig,
    MaterialSpec,
    PostProcessConfig,
    SceneObject,
    SceneSpec,
    ShotSpec,
    SpriteGeometry,
    TransformSpec,
    Vec3Tuple,
)


@dataclass(frozen=True, slots=True)
class EvaluatedObject:
    """Immutable evaluated state of a scene object at a specific timestamp."""

    id: str
    name: str
    parent_id: str | None
    visible: bool
    local_transform: TransformSpec
    local_matrix: Mat4Array
    world_matrix: Mat4Array
    world_position: Vec3Tuple
    mesh: MeshData | None
    world_bounds: AABB | None
    material_id: str | None
    outline_enabled: bool = True
    billboard_mode: str | None = None
    is_image_card: bool = False
    is_backdrop_plane: bool = False


@dataclass(frozen=True, slots=True)
class EvaluatedScene:
    """Immutable deterministic snapshot of an entire scene at timestamp `time`."""

    scene_name: str
    schema_version: str
    time: float
    objects: dict[str, EvaluatedObject]
    cameras: dict[str, CameraSpec]
    order: tuple[str, ...]
    world_bounds: AABB | None

    @property
    def total_vertices(self) -> int:
        return sum(o.mesh.vertex_count for o in self.objects.values() if o.mesh is not None)

    @property
    def total_triangles(self) -> int:
        return sum(o.mesh.triangle_count for o in self.objects.values() if o.mesh is not None)

    def to_summary_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable summary of evaluated objects and bounds."""
        return {
            "scene_name": self.scene_name,
            "schema_version": self.schema_version,
            "time": self.time,
            "object_count": len(self.objects),
            "total_vertices": self.total_vertices,
            "total_triangles": self.total_triangles,
            "world_bounds": self.world_bounds.to_dict() if self.world_bounds else None,
            "objects": [
                {
                    "id": obj.id,
                    "name": obj.name,
                    "parent_id": obj.parent_id,
                    "visible": obj.visible,
                    "local_position": [round(v, 6) for v in obj.local_transform.position],
                    "local_rotation": [round(v, 6) for v in obj.local_transform.rotation],
                    "local_scale": [round(v, 6) for v in obj.local_transform.scale],
                    "world_position": [round(v, 6) for v in obj.world_position],
                    "material_id": obj.material_id,
                    "vertex_count": obj.mesh.vertex_count if obj.mesh else 0,
                    "triangle_count": obj.mesh.triangle_count if obj.mesh else 0,
                    "world_bounds": obj.world_bounds.to_dict() if obj.world_bounds else None,
                }
                for obj in (self.objects[oid] for oid in self.order)
            ],
        }


class Scene:
    """Mutable runtime scene manager backed by a validated SceneSpec."""

    def __init__(self, spec: SceneSpec | None = None) -> None:
        self._spec: SceneSpec = spec.model_copy(deep=True) if spec is not None else SceneSpec()
        self._objects: dict[str, SceneObject] = {o.id: o for o in self._spec.objects}
        self._materials: dict[str, MaterialSpec] = {m.id: m for m in self._spec.materials}
        self._cameras: dict[str, CameraSpec] = {c.id: c for c in self._spec.cameras}
        self._lights: dict[str, LightSpec] = {lt.id: lt for lt in self._spec.lights}
        self._animations: dict[str, AnimationClipSpec] = {
            clip.id: clip for clip in self._spec.animations
        }
        self._layers_2d: dict[str, Layer2DSpec] = {
            layer.id: layer for layer in self._spec.layers_2d
        }
        self._line_art: LineArtConfig = self._spec.line_art.model_copy(deep=True)
        self._fog: FogConfig = self._spec.fog.model_copy(deep=True)
        self._post_process: PostProcessConfig = self._spec.post_process.model_copy(deep=True)
        self._shots: dict[str, ShotSpec] = {s.id: s for s in self._spec.shots}

    @classmethod
    def create(
        cls,
        name: str = "untitled_scene",
        *,
        description: str = "",
        fps: int = 30,
        duration: float = 5.0,
        resolution: tuple[int, int] = (1280, 720),
    ) -> Scene:
        """Create a new empty Scene with default metadata."""
        spec = SceneSpec(
            schema_version=SCHEMA_VERSION,
            name=name,
            description=description,
            fps=fps,
            duration=duration,
            resolution=resolution,
        )
        return cls(spec)

    @property
    def name(self) -> str:
        return self._spec.name

    @property
    def spec(self) -> SceneSpec:
        """Return a fresh, validated deep-copy SceneSpec representing current state."""
        return self.to_spec()

    def to_spec(self) -> SceneSpec:
        """Serialize current runtime state into a validated SceneSpec."""
        return SceneSpec(
            schema_version=self._spec.schema_version,
            name=self._spec.name,
            description=self._spec.description,
            fps=self._spec.fps,
            duration=self._spec.duration,
            resolution=self._spec.resolution,
            background_color=self._spec.background_color,
            objects=[obj.model_copy(deep=True) for obj in self._objects.values()],
            materials=[mat.model_copy(deep=True) for mat in self._materials.values()],
            cameras=[cam.model_copy(deep=True) for cam in self._cameras.values()],
            lights=[lt.model_copy(deep=True) for lt in self._lights.values()],
            animations=[clip.model_copy(deep=True) for clip in self._animations.values()],
            layers_2d=[layer.model_copy(deep=True) for layer in self._layers_2d.values()],
            line_art=self._line_art.model_copy(deep=True),
            fog=self._fog.model_copy(deep=True),
            post_process=self._post_process.model_copy(deep=True),
            shots=[s.model_copy(deep=True) for s in self._shots.values()],
            active_camera_id=self._spec.active_camera_id,
            metadata=dict(self._spec.metadata),
        )

    # --- Object Management ---

    def add_object(self, obj: SceneObject) -> SceneObject:
        """Add a new object to the scene, enforcing unique IDs and valid parents."""
        if obj.id in self._objects:
            raise DuplicateObjectError(
                f"Object with id '{obj.id}' already exists",
                details={"object_id": obj.id},
            )
        if obj.parent_id is not None and obj.parent_id not in self._objects:
            raise ObjectNotFoundError(
                f"Parent object '{obj.parent_id}' not found",
                details={"object_id": obj.id, "parent_id": obj.parent_id},
            )
        if obj.material_id is not None and obj.material_id not in self._materials:
            raise SceneError(
                f"Material '{obj.material_id}' does not exist in scene",
                details={"object_id": obj.id, "material_id": obj.material_id},
            )
        stored = obj.model_copy(deep=True)
        self._objects[stored.id] = stored
        return stored

    def get_object(self, object_id: str) -> SceneObject:
        """Fetch an object by ID or raise ObjectNotFoundError."""
        obj = self._objects.get(object_id)
        if obj is None:
            raise ObjectNotFoundError(
                f"Object '{object_id}' not found",
                details={"object_id": object_id},
            )
        return obj

    def list_objects(self) -> list[SceneObject]:
        """Return objects in declaration order."""
        return list(self._objects.values())

    def children_of(self, object_id: str) -> list[SceneObject]:
        """Return direct children of an object in declaration order."""
        if object_id not in self._objects:
            raise ObjectNotFoundError(f"Object '{object_id}' not found")
        return [o for o in self._objects.values() if o.parent_id == object_id]

    def update_object(
        self,
        object_id: str,
        *,
        name: str | None = None,
        position: Vec3Tuple | None = None,
        rotation: Vec3Tuple | None = None,
        scale: Vec3Tuple | None = None,
        visible: bool | None = None,
        geometry: GeometrySpec | None = None,
        material_id: str | None = None,
        tags: list[str] | None = None,
    ) -> SceneObject:
        """Update properties of an existing scene object."""
        obj = self.get_object(object_id)
        if material_id is not None and material_id not in self._materials:
            raise SceneError(
                f"Material '{material_id}' does not exist in scene",
                details={"object_id": object_id, "material_id": material_id},
            )
        new_transform = TransformSpec(
            position=position if position is not None else obj.transform.position,
            rotation=rotation if rotation is not None else obj.transform.rotation,
            scale=scale if scale is not None else obj.transform.scale,
        )
        updated = obj.model_copy(
            update={
                "name": name if name is not None else obj.name,
                "transform": new_transform,
                "visible": visible if visible is not None else obj.visible,
                "geometry": geometry if geometry is not None else obj.geometry,
                "material_id": material_id if material_id is not None else obj.material_id,
                "tags": list(tags) if tags is not None else obj.tags,
            }
        )
        self._objects[object_id] = updated
        return updated

    def reparent_object(self, object_id: str, new_parent_id: str | None) -> SceneObject:
        """Change an object's parent, rejecting self-parenting and cycles."""
        obj = self.get_object(object_id)
        if new_parent_id == object_id:
            raise CyclicHierarchyError(
                f"Object '{object_id}' cannot be parented to itself",
                details={"object_id": object_id},
            )
        if new_parent_id is not None:
            if new_parent_id not in self._objects:
                raise ObjectNotFoundError(
                    f"Target parent '{new_parent_id}' not found",
                    details={"parent_id": new_parent_id},
                )
            # Walk up from new_parent_id to ensure object_id is not an ancestor
            cursor: str | None = new_parent_id
            while cursor is not None:
                if cursor == object_id:
                    raise CyclicHierarchyError(
                        f"Reparenting '{object_id}' under '{new_parent_id}' creates a cycle",
                        details={"object_id": object_id, "parent_id": new_parent_id},
                    )
                cursor = self._objects[cursor].parent_id

        updated = obj.model_copy(update={"parent_id": new_parent_id})
        self._objects[object_id] = updated
        return updated

    def delete_object(self, object_id: str, *, cascade: bool = False) -> list[str]:
        """Delete an object. If cascade=False, direct children are reparented to its parent."""
        obj = self.get_object(object_id)
        removed: list[str] = []

        if cascade:
            # Collect full subtree via BFS
            queue = [object_id]
            while queue:
                curr = queue.pop(0)
                removed.append(curr)
                for child in self._objects.values():
                    if child.parent_id == curr:
                        queue.append(child.id)
            for rid in removed:
                del self._objects[rid]
        else:
            grandparent = obj.parent_id
            for child_id, child in list(self._objects.items()):
                if child.parent_id == object_id:
                    self._objects[child_id] = child.model_copy(update={"parent_id": grandparent})
            del self._objects[object_id]
            removed.append(object_id)

        return removed

    # --- Material & Camera Registration ---

    def add_material(self, material: MaterialSpec) -> MaterialSpec:
        if material.id in self._materials:
            raise SceneError(
                f"Material '{material.id}' already exists",
                details={"material_id": material.id},
            )
        stored = material.model_copy(deep=True)
        self._materials[stored.id] = stored
        return stored

    def add_camera(self, camera: CameraSpec, *, set_active: bool = False) -> CameraSpec:
        if camera.id in self._cameras:
            raise SceneError(
                f"Camera '{camera.id}' already exists",
                details={"camera_id": camera.id},
            )
        stored = camera.model_copy(deep=True)
        self._cameras[stored.id] = stored
        if set_active or self._spec.active_camera_id is None:
            self._spec.active_camera_id = stored.id
        return stored

    def add_light(self, light: LightSpec) -> LightSpec:
        if light.id in self._lights:
            raise SceneError(
                f"Light '{light.id}' already exists",
                details={"light_id": light.id},
            )
        stored = light.model_copy(deep=True)
        self._lights[stored.id] = stored
        return stored

    def list_lights(self) -> list[LightSpec]:
        return list(self._lights.values())

    def add_animation_clip(self, clip: AnimationClipSpec) -> AnimationClipSpec:
        if clip.id in self._animations:
            raise SceneError(
                f"Animation clip '{clip.id}' already exists",
                details={"clip_id": clip.id},
            )
        for track in clip.tracks:
            if track.target_kind == "object" and track.target_id not in self._objects:
                raise ObjectNotFoundError(
                    f"Animation clip '{clip.id}' targets unknown object '{track.target_id}'",
                    details={"clip_id": clip.id, "target_id": track.target_id},
                )
            if track.target_kind == "camera" and track.target_id not in self._cameras:
                raise SceneError(
                    f"Animation clip '{clip.id}' targets unknown camera '{track.target_id}'",
                    details={"clip_id": clip.id, "target_id": track.target_id},
                )
        stored = clip.model_copy(deep=True)
        self._animations[stored.id] = stored
        return stored

    def list_animation_clips(self) -> list[AnimationClipSpec]:
        return list(self._animations.values())

    def add_2d_layer(self, layer: Layer2DSpec) -> Layer2DSpec:
        if layer.id in self._layers_2d:
            raise SceneError(
                f"2D layer '{layer.id}' already exists",
                details={"layer_id": layer.id},
            )
        stored = layer.model_copy(deep=True)
        self._layers_2d[stored.id] = stored
        return stored

    def list_2d_layers(self) -> list[Layer2DSpec]:
        return list(self._layers_2d.values())

    def set_line_art(self, config: LineArtConfig) -> LineArtConfig:
        self._line_art = config.model_copy(deep=True)
        return self._line_art

    def set_fog(self, config: FogConfig) -> FogConfig:
        self._fog = config.model_copy(deep=True)
        return self._fog

    def set_post_process(self, config: PostProcessConfig) -> PostProcessConfig:
        self._post_process = config.model_copy(deep=True)
        return self._post_process

    def add_shot(self, shot: ShotSpec) -> ShotSpec:
        if shot.id in self._shots:
            raise SceneError(
                f"Shot '{shot.id}' already exists",
                details={"shot_id": shot.id},
            )
        if shot.camera_id not in self._cameras:
            raise SceneError(
                f"Shot '{shot.id}' references unknown camera '{shot.camera_id}'",
                details={"shot_id": shot.id, "camera_id": shot.camera_id},
            )
        stored = shot.model_copy(deep=True)
        self._shots[stored.id] = stored
        return stored

    def list_shots(self) -> list[ShotSpec]:
        return list(self._shots.values())

    # --- Hierarchy & Transform Resolution ---

    def topological_order(self) -> list[str]:
        """Return object IDs in deterministic parent-before-child topological order."""
        ordered: list[str] = []
        visited: set[str] = set()
        visiting: set[str] = set()

        def _visit(oid: str) -> None:
            if oid in visited:
                return
            if oid in visiting:
                raise CyclicHierarchyError(f"Cycle detected involving object '{oid}'")
            visiting.add(oid)
            parent_id = self._objects[oid].parent_id
            if parent_id is not None:
                _visit(parent_id)
            visiting.remove(oid)
            visited.add(oid)
            ordered.append(oid)

        for oid in self._objects:
            _visit(oid)
        return ordered

    def get_local_matrix(self, object_id: str) -> Mat4Array:
        """Compute an object's 4x4 local TRS matrix."""
        obj = self.get_object(object_id)
        t = obj.transform
        return compose_trs(t.position, t.rotation, t.scale)

    def resolve_world_transforms(self) -> dict[str, Mat4Array]:
        """Resolve 4x4 world transform matrices for all objects deterministically."""
        world: dict[str, Mat4Array] = {}
        for oid in self.topological_order():
            local = self.get_local_matrix(oid)
            parent_id = self._objects[oid].parent_id
            world[oid] = local if parent_id is None else world[parent_id] @ local
        return world

    def get_world_matrix(self, object_id: str) -> Mat4Array:
        """Compute the resolved 4x4 world transform matrix for one object."""
        self.get_object(object_id)
        return self.resolve_world_transforms()[object_id]

    def build_mesh(self, object_id: str, *, base_dir: Path | None = None) -> MeshData | None:
        """Generate local-space MeshData for an object, or None for empty group nodes."""
        obj = self.get_object(object_id)
        if obj.geometry is None:
            return None
        return build_mesh_from_spec(obj.geometry, base_dir=base_dir)

    def evaluate(self, time: float = 0.0, *, base_dir: Path | None = None) -> EvaluatedScene:
        """Deterministically evaluate animations, transforms, cameras, and bounds at `time`."""
        from hce.animation.evaluator import evaluate_scene_animations

        spec = self.to_spec()
        order = tuple(self.topological_order())
        anim_transforms, eval_cameras = evaluate_scene_animations(spec, float(time))

        local_mats: dict[str, Mat4Array] = {}
        world_mats: dict[str, Mat4Array] = {}
        for oid in order:
            t = anim_transforms[oid]
            local_mat = compose_trs(t.position, t.rotation, t.scale)
            local_mats[oid] = local_mat
            parent_id = self._objects[oid].parent_id
            world_mats[oid] = local_mat if parent_id is None else world_mats[parent_id] @ local_mat

        evaluated: dict[str, EvaluatedObject] = {}
        all_boxes: list[AABB] = []

        for oid in order:
            obj = self._objects[oid]
            local_mat = local_mats[oid]
            world_mat = world_mats[oid]
            w_pos_arr = extract_translation(world_mat)
            world_pos: Vec3Tuple = (float(w_pos_arr[0]), float(w_pos_arr[1]), float(w_pos_arr[2]))

            mesh = (
                build_mesh_from_spec(obj.geometry, base_dir=base_dir)
                if obj.geometry is not None
                else None
            )
            world_bounds: AABB | None = None
            if mesh is not None:
                world_pts = transform_points(world_mat, mesh.positions)
                world_bounds = AABB.from_points(world_pts)
                if obj.visible:
                    all_boxes.append(world_bounds)

            billboard_mode = (
                obj.geometry.billboard if isinstance(obj.geometry, SpriteGeometry) else None
            )
            is_image_card = isinstance(obj.geometry, (ImagePlaneGeometry, SpriteGeometry))
            is_backdrop_plane = isinstance(obj.geometry, ImagePlaneGeometry)
            evaluated[oid] = EvaluatedObject(
                id=obj.id,
                name=obj.name or obj.id,
                parent_id=obj.parent_id,
                visible=obj.visible,
                local_transform=anim_transforms[oid],
                local_matrix=local_mat,
                world_matrix=world_mat,
                world_position=world_pos,
                mesh=mesh,
                world_bounds=world_bounds,
                material_id=obj.material_id,
                outline_enabled=obj.outline_enabled,
                billboard_mode=billboard_mode,
                is_image_card=is_image_card,
                is_backdrop_plane=is_backdrop_plane,
            )

        scene_bounds = AABB.merge(all_boxes) if all_boxes else None
        return EvaluatedScene(
            scene_name=self._spec.name,
            schema_version=self._spec.schema_version,
            time=float(time),
            objects=evaluated,
            cameras=eval_cameras,
            order=order,
            world_bounds=scene_bounds,
        )
