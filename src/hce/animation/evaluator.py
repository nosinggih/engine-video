"""Deterministic timestamp-based animation clip, track, and modifier evaluator."""

from __future__ import annotations

import numpy as np

from hce.core.math3d import Vec3Array, as_vec3
from hce.motion.easing import apply_easing
from hce.motion.principles import (
    compute_squash_stretch_scale,
    evaluate_anticipation_offset,
    evaluate_arc_position,
    evaluate_catmull_rom,
    evaluate_oscillation,
    evaluate_spring_damper_track,
    posterize_time,
    slerp_euler_deg,
)
from hce.scene.schema import (
    AnimationClipSpec,
    AnticipationModifierSpec,
    CameraSpec,
    KeyframeSpec,
    OscillationModifierSpec,
    OverlapDelayModifierSpec,
    PosterizeTimeModifierSpec,
    PropertyTrackSpec,
    SceneSpec,
    SpringFollowThroughModifierSpec,
    SquashStretchModifierSpec,
    TransformSpec,
    Vec3Tuple,
)


def _as_vec3_value(val: Vec3Tuple | float) -> Vec3Array:
    if isinstance(val, (int, float)):
        return np.array([float(val), float(val), float(val)], dtype=np.float64)
    return as_vec3(val)


def _tuple3(arr: Vec3Array) -> Vec3Tuple:
    return (float(arr[0]), float(arr[1]), float(arr[2]))


def _sample_keyframes_vec3(
    keyframes: list[KeyframeSpec],
    t: float,
    default_value: Vec3Array,
) -> Vec3Array:
    if not keyframes:
        return default_value.copy()

    kfs = sorted(keyframes, key=lambda k: k.time)
    if len(kfs) == 1 or t <= kfs[0].time:
        return _as_vec3_value(kfs[0].value)
    if t >= kfs[-1].time:
        return _as_vec3_value(kfs[-1].value)

    # Locate enclosing segment [kfs[idx], kfs[idx+1]]
    seg_idx = 0
    for i in range(len(kfs) - 1):
        if kfs[i].time <= t <= kfs[i + 1].time:
            seg_idx = i
            break

    kf0 = kfs[seg_idx]
    kf1 = kfs[seg_idx + 1]
    span = kf1.time - kf0.time
    if span <= 1e-9:
        return _as_vec3_value(kf1.value)

    raw_u = (t - kf0.time) / span
    interp = kf1.interpolation
    if interp == "step":
        return _as_vec3_value(kf0.value)

    u = apply_easing(raw_u, easing=kf1.easing, bezier_handles=kf1.bezier_handles)
    v0 = _as_vec3_value(kf0.value)
    v1 = _as_vec3_value(kf1.value)

    if interp == "arc":
        return evaluate_arc_position(
            v0, v1, u, arc_height=kf1.arc_height, arc_axis=kf1.arc_axis
        )
    if interp == "slerp":
        return slerp_euler_deg(v0, v1, u)
    if interp == "catmull_rom":
        p_prev = _as_vec3_value(kfs[max(0, seg_idx - 1)].value)
        p_next = _as_vec3_value(kfs[min(len(kfs) - 1, seg_idx + 2)].value)
        return evaluate_catmull_rom(p_prev, v0, v1, p_next, u)

    # Default linear / bezier (easing already applied to u)
    return v0 + (v1 - v0) * u


def _sample_keyframes_scalar(
    keyframes: list[KeyframeSpec],
    t: float,
    default_value: float,
) -> float:
    if not keyframes:
        return float(default_value)

    kfs = sorted(keyframes, key=lambda k: k.time)
    if len(kfs) == 1 or t <= kfs[0].time:
        return float(kfs[0].value)  # type: ignore[arg-type]
    if t >= kfs[-1].time:
        return float(kfs[-1].value)  # type: ignore[arg-type]

    kf0 = kfs[0]
    kf1 = kfs[1]
    for i in range(len(kfs) - 1):
        if kfs[i].time <= t <= kfs[i + 1].time:
            kf0, kf1 = kfs[i], kfs[i + 1]
            break

    span = kf1.time - kf0.time
    if span <= 1e-9:
        return float(kf1.value)  # type: ignore[arg-type]
    if kf1.interpolation == "step":
        return float(kf0.value)  # type: ignore[arg-type]

    raw_u = (t - kf0.time) / span
    u = apply_easing(raw_u, easing=kf1.easing, bezier_handles=kf1.bezier_handles)
    v0 = float(kf0.value)  # type: ignore[arg-type]
    v1 = float(kf1.value)  # type: ignore[arg-type]
    return v0 + (v1 - v0) * u


def _evaluate_track_vec3_raw(
    track: PropertyTrackSpec,
    local_t: float,
    base_value: Vec3Array,
    fps: int,
) -> Vec3Array:
    """Evaluate a 3D property track including timing, anticipation, spring, and oscillation."""
    eval_t = local_t
    for mod in track.modifiers:
        if isinstance(mod, OverlapDelayModifierSpec):
            eval_t = eval_t - mod.delay
        elif isinstance(mod, PosterizeTimeModifierSpec):
            eval_t = posterize_time(eval_t, hold_frames=mod.hold_frames, fps=fps)

    kfs = sorted(track.keyframes, key=lambda k: k.time)

    def _base_curve(tau: float) -> Vec3Array:
        val = _sample_keyframes_vec3(kfs, tau, base_value)
        for mod in track.modifiers:
            if isinstance(mod, AnticipationModifierSpec) and len(kfs) >= 2:
                action_t = mod.action_time if mod.action_time is not None else kfs[0].time
                # Find the keyframe segment starting at or right after action_t
                seg_i = 0
                for idx in range(len(kfs) - 1):
                    if kfs[idx].time <= action_t + 1e-6:
                        seg_i = idx
                move_dir = _as_vec3_value(kfs[seg_i + 1].value) - _as_vec3_value(kfs[seg_i].value)
                offset = evaluate_anticipation_offset(
                    tau,
                    action_start_time=action_t,
                    duration=mod.duration,
                    direction=move_dir,
                    strength=mod.strength,
                )
                val = np.add(val, offset)
        return val

    # Check if a spring-damper follow-through modifier is attached
    spring_mod: SpringFollowThroughModifierSpec | None = None
    for mod in track.modifiers:
        if isinstance(mod, SpringFollowThroughModifierSpec):
            spring_mod = mod

    if spring_mod is not None:
        t_origin = 0.0
        result = evaluate_spring_damper_track(
            _base_curve,
            t_start=t_origin,
            t_eval=eval_t,
            stiffness=spring_mod.stiffness,
            damping_ratio=spring_mod.damping_ratio,
            substep_hz=spring_mod.substep_hz,
        )
    else:
        result = _base_curve(eval_t)

    # Apply additive procedural oscillations after base/spring evaluation
    for mod in track.modifiers:
        if isinstance(mod, OscillationModifierSpec):
            result = result + evaluate_oscillation(
                eval_t,
                axis=mod.axis,
                amplitude=mod.amplitude,
                frequency=mod.frequency,
                phase=mod.phase,
                damping=mod.damping,
            )

    return result


def _clip_local_time(clip: AnimationClipSpec, global_t: float) -> tuple[bool, float]:
    """Compute whether `clip` is active at `global_t` and its local evaluation time."""
    if global_t < clip.start_time:
        return False, 0.0

    local_t = (global_t - clip.start_time) * clip.time_scale
    if clip.end_time is not None:
        clip_span = (clip.end_time - clip.start_time) * clip.time_scale
        if clip.loop and clip_span > 1e-9:
            local_t = local_t % clip_span
        elif global_t > clip.end_time:
            # Hold final clip pose cleanly if past end_time (standard NLA hold)
            local_t = clip_span
    return True, local_t


def evaluate_scene_animations(
    spec: SceneSpec,
    time: float,
) -> tuple[dict[str, TransformSpec], dict[str, CameraSpec]]:
    """Deterministically evaluate all animation clips in `spec` at timestamp `time`.

    Returns:
        (object_transforms, cameras): Resolved local TransformSpec per object ID and
        evaluated CameraSpec per camera ID.
    """
    obj_positions: dict[str, Vec3Array] = {
        o.id: as_vec3(o.transform.position) for o in spec.objects
    }
    obj_rotations: dict[str, Vec3Array] = {
        o.id: as_vec3(o.transform.rotation) for o in spec.objects
    }
    obj_scales: dict[str, Vec3Array] = {o.id: as_vec3(o.transform.scale) for o in spec.objects}
    # Multiplicative squash-and-stretch factors accumulated from position tracks
    squash_mults: dict[str, Vec3Array] = {
        o.id: np.ones(3, dtype=np.float64) for o in spec.objects
    }

    cam_states: dict[str, CameraSpec] = {c.id: c.model_copy(deep=True) for c in spec.cameras}

    for clip in spec.animations:
        active, local_t = _clip_local_time(clip, time)
        if not active or clip.weight <= 0.0:
            continue
        w = clip.weight

        for track in clip.tracks:
            if track.target_kind == "object":
                oid = track.target_id
                if track.property == "position":
                    base_v = obj_positions[oid]
                    val = _evaluate_track_vec3_raw(track, local_t, base_v, spec.fps)
                    if track.blend_mode == "additive":
                        obj_positions[oid] = base_v + val * w
                    else:
                        obj_positions[oid] = base_v * (1.0 - w) + val * w

                    # Velocity-driven volume-preserving squash & stretch (Principle 1)
                    for mod in track.modifiers:
                        if isinstance(mod, SquashStretchModifierSpec):
                            eps = 1e-3
                            p_prev = _evaluate_track_vec3_raw(
                                track, max(0.0, local_t - eps), base_v, spec.fps
                            )
                            p_next = _evaluate_track_vec3_raw(
                                track, local_t + eps, base_v, spec.fps
                            )
                            denom = (local_t + eps) - max(0.0, local_t - eps)
                            vel = (p_next - p_prev) / max(denom, 1e-6)
                            ss = compute_squash_stretch_scale(
                                vel,
                                intensity=mod.intensity * w,
                                max_stretch=mod.max_stretch,
                                preserve_volume=mod.preserve_volume,
                            )
                            squash_mults[oid] = squash_mults[oid] * ss

                elif track.property == "rotation":
                    base_v = obj_rotations[oid]
                    val = _evaluate_track_vec3_raw(track, local_t, base_v, spec.fps)
                    if track.blend_mode == "additive":
                        obj_rotations[oid] = base_v + val * w
                    else:
                        obj_rotations[oid] = base_v * (1.0 - w) + val * w

                elif track.property == "scale":
                    base_v = obj_scales[oid]
                    val = _evaluate_track_vec3_raw(track, local_t, base_v, spec.fps)
                    if track.blend_mode == "additive":
                        obj_scales[oid] = base_v + val * w
                    else:
                        obj_scales[oid] = base_v * (1.0 - w) + val * w

            elif track.target_kind == "camera":
                cid = track.target_id
                cam = cam_states[cid]
                if track.property == "position":
                    base_v = as_vec3(cam.position)
                    val = _evaluate_track_vec3_raw(track, local_t, base_v, spec.fps)
                    new_v = base_v + val * w if track.blend_mode == "additive" else (
                        base_v * (1.0 - w) + val * w
                    )
                    cam_states[cid] = cam.model_copy(update={"position": _tuple3(new_v)})
                elif track.property == "target":
                    base_v = as_vec3(cam.target)
                    val = _evaluate_track_vec3_raw(track, local_t, base_v, spec.fps)
                    new_v = base_v + val * w if track.blend_mode == "additive" else (
                        base_v * (1.0 - w) + val * w
                    )
                    cam_states[cid] = cam.model_copy(update={"target": _tuple3(new_v)})
                elif track.property == "fov_deg":
                    eval_s = _sample_keyframes_scalar(track.keyframes, local_t, cam.fov_deg)
                    new_fov = (
                        cam.fov_deg + eval_s * w
                        if track.blend_mode == "additive"
                        else cam.fov_deg * (1.0 - w) + eval_s * w
                    )
                    cam_states[cid] = cam.model_copy(
                        update={"fov_deg": max(5.0, min(175.0, float(new_fov)))}
                    )
                elif track.property == "ortho_size":
                    eval_s = _sample_keyframes_scalar(track.keyframes, local_t, cam.ortho_size)
                    new_sz = (
                        cam.ortho_size + eval_s * w
                        if track.blend_mode == "additive"
                        else cam.ortho_size * (1.0 - w) + eval_s * w
                    )
                    cam_states[cid] = cam.model_copy(
                        update={"ortho_size": max(0.05, float(new_sz))}
                    )

    resolved_transforms: dict[str, TransformSpec] = {}
    for obj in spec.objects:
        oid = obj.id
        final_scale = obj_scales[oid] * squash_mults[oid]
        resolved_transforms[oid] = TransformSpec(
            position=_tuple3(obj_positions[oid]),
            rotation=_tuple3(obj_rotations[oid]),
            scale=_tuple3(final_scale),
        )

    return resolved_transforms, cam_states
