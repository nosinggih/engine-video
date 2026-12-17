"""Cinematic camera choreography, staging framing helpers, and multi-shot resolution."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

from hce.core.math3d import AABB
from hce.motion.easing import apply_easing
from hce.scene.schema import (
    AnimationClipSpec,
    KeyframeSpec,
    PropertyTrackSpec,
    ShotSpec,
    Vec3Tuple,
)


def compute_framing_camera(
    bounds: AABB,
    *,
    fov_deg: float = 45.0,
    azimuth_deg: float = 32.0,
    elevation_deg: float = 22.0,
    fill_ratio: float = 0.72,
    aspect: float = 16.0 / 9.0,
) -> tuple[Vec3Tuple, Vec3Tuple]:
    """Compute (position, target) that cleanly frames `bounds` with cinematic staging."""
    center = np.array(bounds.center, dtype=np.float64)
    half_ext = np.array(bounds.size, dtype=np.float64) * 0.5
    radius = max(float(np.linalg.norm(half_ext)), 0.5)

    half_fov_v = math.radians(fov_deg) * 0.5
    half_fov_h = math.atan(math.tan(half_fov_v) * aspect)
    limiting_fov = min(half_fov_v, half_fov_h)
    dist = radius / max(math.sin(limiting_fov) * max(0.1, min(0.95, fill_ratio)), 1e-4)

    az = math.radians(azimuth_deg)
    el = math.radians(elevation_deg)
    offset = np.array(
        [
            dist * math.cos(el) * math.sin(az),
            dist * math.sin(el),
            dist * math.cos(el) * math.cos(az),
        ],
        dtype=np.float64,
    )
    pos = center + offset
    return (
        (float(pos[0]), float(pos[1]), float(pos[2])),
        (float(center[0]), float(center[1]), float(center[2])),
    )


def create_orbit_camera_clip(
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
) -> AnimationClipSpec:
    """Generate a deterministic smooth 3D orbit AnimationClipSpec for a camera."""
    h_end = height_start if height_end is None else height_end
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
    n = max(2, int(samples))
    duration = max(1e-4, end_time - start_time)

    pos_kfs: list[KeyframeSpec] = []
    for i in range(n + 1):
        u_raw = i / float(n)
        u = apply_easing(u_raw, easing=easing)
        angle = math.radians(start_angle_deg + (end_angle_deg - start_angle_deg) * u)
        h = height_start + (h_end - height_start) * u
        px = cx + radius * math.sin(angle)
        pz = cz + radius * math.cos(angle)
        pos_kfs.append(
            KeyframeSpec(
                time=u_raw * duration,
                value=(px, h, pz),
                interpolation="linear",
            )
        )

    target_kfs = [
        KeyframeSpec(time=0.0, value=(cx, cy, cz)),
        KeyframeSpec(time=duration, value=(cx, cy, cz)),
    ]

    return AnimationClipSpec(
        id=clip_id or f"orbit_{camera_id}",
        start_time=start_time,
        end_time=end_time,
        tracks=[
            PropertyTrackSpec(
                target_id=camera_id,
                target_kind="camera",
                property="position",
                keyframes=pos_kfs,
            ),
            PropertyTrackSpec(
                target_id=camera_id,
                target_kind="camera",
                property="target",
                keyframes=target_kfs,
            ),
        ],
    )


def create_dolly_camera_clip(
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
) -> AnimationClipSpec:
    """Generate a smooth cinematic dolly/push-in/dolly-zoom AnimationClipSpec."""
    duration = max(1e-4, end_time - start_time)
    p0: Vec3Tuple = (float(start_pos[0]), float(start_pos[1]), float(start_pos[2]))
    p1: Vec3Tuple = (float(end_pos[0]), float(end_pos[1]), float(end_pos[2]))
    t0: Vec3Tuple = (float(start_target[0]), float(start_target[1]), float(start_target[2]))
    t1: Vec3Tuple = (float(end_target[0]), float(end_target[1]), float(end_target[2]))

    tracks: list[PropertyTrackSpec] = [
        PropertyTrackSpec(
            target_id=camera_id,
            target_kind="camera",
            property="position",
            keyframes=[
                KeyframeSpec(time=0.0, value=p0),
                KeyframeSpec(
                    time=duration,
                    value=p1,
                    interpolation="arc" if abs(arc_height) > 1e-6 else "linear",
                    arc_height=arc_height,
                    easing=easing,
                ),
            ],
        ),
        PropertyTrackSpec(
            target_id=camera_id,
            target_kind="camera",
            property="target",
            keyframes=[
                KeyframeSpec(time=0.0, value=t0),
                KeyframeSpec(time=duration, value=t1, easing=easing),
            ],
        ),
    ]
    if fov_start is not None and fov_end is not None:
        tracks.append(
            PropertyTrackSpec(
                target_id=camera_id,
                target_kind="camera",
                property="fov_deg",
                keyframes=[
                    KeyframeSpec(time=0.0, value=float(fov_start)),
                    KeyframeSpec(time=duration, value=float(fov_end), easing=easing),
                ],
            )
        )

    return AnimationClipSpec(
        id=clip_id or f"dolly_{camera_id}",
        start_time=start_time,
        end_time=end_time,
        tracks=tracks,
    )


def resolve_active_shot(
    shots: Sequence[ShotSpec],
    time: float,
) -> tuple[ShotSpec | None, float]:
    """Select the active ShotSpec at `time` and compute any fade-to-black factor in [0, 1]."""
    if not shots:
        return None, 0.0

    ordered = sorted(shots, key=lambda s: s.start_time)
    active: ShotSpec | None = None
    for shot in ordered:
        if shot.start_time <= time < shot.end_time:
            active = shot
            break
    if active is None:
        # Hold first shot before start or last shot at/after final end_time
        active = ordered[0] if time < ordered[0].start_time else ordered[-1]

    fade = 0.0
    if active.transition == "fade_black" and active.transition_duration > 1e-6:
        td = active.transition_duration
        since_start = time - active.start_time
        until_end = active.end_time - time
        if 0.0 <= since_start < td:
            fade = max(fade, 1.0 - (since_start / td))
        if 0.0 <= until_end < td:
            fade = max(fade, 1.0 - (until_end / td))
        fade = max(0.0, min(1.0, fade))

    return active, fade
