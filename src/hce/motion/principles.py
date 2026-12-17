"""Physics-informed motion mathematics implementing the 12 principles of animation.

All utilities are pure, stateless, and deterministic with respect to timestamp `t`.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

import numpy as np

from hce.core.math3d import (
    Vec3Array,
    as_vec3,
    euler_xyz_deg_to_quat,
    normalize,
    quat_to_matrix,
)

Vec3Input = Sequence[float] | Vec3Array


def quat_to_euler_xyz_deg(quat: Sequence[float] | Vec3Array) -> tuple[float, float, float]:
    """Convert unit quaternion [x, y, z, w] back to Euler XYZ degrees matching R = Rz @ Ry @ Rx."""
    m = quat_to_matrix(quat)
    sy = max(-1.0, min(1.0, float(-m[2, 0])))
    ry = math.asin(sy)
    if abs(math.cos(ry)) > 1e-6:
        rx = math.atan2(float(m[2, 1]), float(m[2, 2]))
        rz = math.atan2(float(m[1, 0]), float(m[0, 0]))
    else:
        rx = math.atan2(float(-m[1, 2]), float(m[1, 1]))
        rz = 0.0
    return (math.degrees(rx), math.degrees(ry), math.degrees(rz))


def slerp_euler_deg(
    rot_a: Vec3Input,
    rot_b: Vec3Input,
    u: float,
) -> Vec3Array:
    """Spherical linear interpolation (SLERP) between two Euler XYZ degree triplets."""
    q0 = euler_xyz_deg_to_quat(rot_a)
    q1 = euler_xyz_deg_to_quat(rot_b)
    dot = float(np.dot(q0, q1))
    if dot < 0.0:
        q1 = -q1
        dot = -dot
    dot = min(1.0, max(-1.0, dot))

    if dot > 0.9995:
        q = q0 + u * (q1 - q0)
        q = q / max(float(np.linalg.norm(q)), 1e-12)
    else:
        theta_0 = math.acos(dot)
        sin_theta_0 = math.sin(theta_0)
        theta = theta_0 * u
        w0 = math.sin(theta_0 - theta) / sin_theta_0
        w1 = math.sin(theta) / sin_theta_0
        q = w0 * q0 + w1 * q1
        q = q / max(float(np.linalg.norm(q)), 1e-12)

    ex, ey, ez = quat_to_euler_xyz_deg(q)
    return np.array([ex, ey, ez], dtype=np.float64)


def evaluate_arc_position(
    p0: Vec3Input,
    p1: Vec3Input,
    u: float,
    *,
    arc_height: float = 1.0,
    arc_axis: Vec3Input = (0.0, 1.0, 0.0),
) -> Vec3Array:
    """Interpolate along a 3D parabolic arc between p0 and p1 (Principle 7: Arcs)."""
    a = as_vec3(p0)
    b = as_vec3(p1)
    axis = normalize(as_vec3(arc_axis))
    # 4*u*(1-u) peaks at 1.0 when u=0.5 and vanishes at endpoints u=0 and u=1
    lift = 4.0 * u * (1.0 - u) * arc_height
    return a + (b - a) * u + axis * lift


def evaluate_catmull_rom(
    p0: Vec3Input,
    p1: Vec3Input,
    p2: Vec3Input,
    p3: Vec3Input,
    u: float,
) -> Vec3Array:
    """Centripetal/uniform Catmull-Rom 3D spline passing cleanly through p1 -> p2."""
    v0, v1, v2, v3 = as_vec3(p0), as_vec3(p1), as_vec3(p2), as_vec3(p3)
    u2 = u * u
    u3 = u2 * u
    result: Vec3Array = 0.5 * (
        (2.0 * v1)
        + (-v0 + v2) * u
        + (2.0 * v0 - 5.0 * v1 + 4.0 * v2 - v3) * u2
        + (-v0 + 3.0 * v1 - 3.0 * v2 + v3) * u3
    )
    return result


def evaluate_orbit_position(
    center: Vec3Input,
    radius: float,
    angle_rad: float,
    *,
    height_offset: float = 0.0,
) -> Vec3Array:
    """Circular horizontal orbit position around `center` in XZ plane."""
    c = as_vec3(center)
    return np.array(
        [
            c[0] + radius * math.cos(angle_rad),
            c[1] + height_offset,
            c[2] + radius * math.sin(angle_rad),
        ],
        dtype=np.float64,
    )


def evaluate_anticipation_offset(
    t: float,
    *,
    action_start_time: float,
    duration: float,
    direction: Vec3Input,
    strength: float = 0.35,
) -> Vec3Array:
    """Smooth counter-motion wind-up preceding an action (Principle 2: Anticipation).

    Produces a zero-boundary C1 counter-displacement over `[action_start - duration, action_start]`.
    """
    if duration <= 1e-6 or strength == 0.0:
        return np.zeros(3, dtype=np.float64)
    start = action_start_time - duration
    if t <= start or t >= action_start_time:
        return np.zeros(3, dtype=np.float64)

    u = (t - start) / duration
    # sin^2(pi * u) starts at 0, peaks cleanly at u=0.5 with zero slope at both ends
    bell = math.sin(math.pi * u) ** 2
    d = normalize(as_vec3(direction))
    return -d * (strength * bell)


def evaluate_spring_damper_analytic(
    dt: float,
    *,
    initial_value: Vec3Input,
    target_value: Vec3Input,
    initial_velocity: Vec3Input = (0.0, 0.0, 0.0),
    stiffness: float = 18.0,
    damping_ratio: float = 0.45,
) -> Vec3Array:
    """Closed-form O(1) second-order spring-damper solution (Principle 5: Follow Through).

    Args:
        dt: Elapsed seconds since impulse/step start (>= 0).
        initial_value: Value at dt = 0.
        target_value: Equilibrium target.
        initial_velocity: Velocity at dt = 0.
        stiffness: Natural angular frequency omega_n (rad/s, > 0).
        damping_ratio: Zeta (<1 underdamped overshoot, ==1 critical, >1 overdamped).
    """
    x0 = as_vec3(initial_value)
    xt = as_vec3(target_value)
    if dt <= 0.0:
        return x0.copy()

    v0 = as_vec3(initial_velocity)
    y0 = x0 - xt
    wn = max(float(stiffness), 1e-4)
    zeta = max(float(damping_ratio), 0.0)

    if zeta < 1.0 - 1e-6:
        # Underdamped oscillation with natural overshoot & settling
        wd = wn * math.sqrt(1.0 - zeta * zeta)
        decay = math.exp(-zeta * wn * dt)
        a = y0
        b = (v0 + zeta * wn * y0) / wd
        y = decay * (a * math.cos(wd * dt) + b * math.sin(wd * dt))
    elif abs(zeta - 1.0) <= 1e-6:
        # Critically damped
        decay = math.exp(-wn * dt)
        y = decay * (y0 + (v0 + wn * y0) * dt)
    else:
        # Overdamped
        root = math.sqrt(zeta * zeta - 1.0)
        r1 = -wn * (zeta - root)
        r2 = -wn * (zeta + root)
        c2 = (v0 - r1 * y0) / (r2 - r1)
        c1 = y0 - c2
        y = c1 * math.exp(r1 * dt) + c2 * math.exp(r2 * dt)

    return xt + y


def evaluate_spring_damper_track(
    target_fn: Callable[[float], Vec3Array],
    *,
    t_start: float,
    t_eval: float,
    stiffness: float = 18.0,
    damping_ratio: float = 0.45,
    substep_hz: int = 240,
) -> Vec3Array:
    """Deterministic fixed-substep spring-damper following any moving target curve `target_fn(t)`.

    Because stepping always integrates from `t_start` with fixed `dt = 1 / substep_hz`,
    random-access seeks produce bit-identical results to sequential frame evaluation.
    """
    if t_eval <= t_start:
        return target_fn(t_eval).copy()

    wn = max(float(stiffness), 1e-4)
    zeta = max(float(damping_ratio), 0.0)
    k = wn * wn
    c = 2.0 * zeta * wn

    dt = 1.0 / float(max(substep_hz, 60))
    elapsed = t_eval - t_start
    full_steps = int(elapsed // dt)
    rem = elapsed - full_steps * dt

    pos = target_fn(t_start).copy()
    vel = np.zeros(3, dtype=np.float64)

    def _step(cur_t: float, step_dt: float) -> None:
        nonlocal pos, vel
        tgt = target_fn(cur_t + step_dt)
        # Semi-implicit Euler (symplectic) — unconditionally stable for high substep_hz
        acc = k * (tgt - pos) - c * vel
        vel = vel + acc * step_dt
        pos = pos + vel * step_dt

    t_cur = t_start
    for _ in range(full_steps):
        _step(t_cur, dt)
        t_cur += dt

    if rem > 1e-9:
        _step(t_cur, rem)

    return pos


def compute_squash_stretch_scale(
    velocity: Vec3Input,
    *,
    intensity: float = 0.25,
    max_stretch: float = 1.45,
    preserve_volume: bool = True,
) -> Vec3Array:
    """Compute volume-preserving squash-and-stretch scale multipliers from velocity (Principle 1).

    Stretches along the dominant axis of motion and compresses perpendicular axes by 1/sqrt(s)
    so the product sx * sy * sz == 1.0 when `preserve_volume=True`.
    """
    v = as_vec3(velocity)
    speed = float(np.linalg.norm(v))
    if speed < 1e-6 or intensity <= 0.0:
        return np.ones(3, dtype=np.float64)

    stretch = min(max_stretch, 1.0 + intensity * speed * 0.2)
    if stretch <= 1.0 + 1e-6:
        return np.ones(3, dtype=np.float64)

    inv_sqrt = (1.0 / math.sqrt(stretch)) if preserve_volume else 1.0
    # Weight deformation along principal local axes proportionally to velocity direction squared
    dir_sq = (v / speed) ** 2
    scale = np.array(
        [
            stretch * dir_sq[0] + inv_sqrt * (1.0 - dir_sq[0]),
            stretch * dir_sq[1] + inv_sqrt * (1.0 - dir_sq[1]),
            stretch * dir_sq[2] + inv_sqrt * (1.0 - dir_sq[2]),
        ],
        dtype=np.float64,
    )
    if preserve_volume:
        vol = float(scale[0] * scale[1] * scale[2])
        if vol > 1e-9:
            scale = scale / (vol ** (1.0 / 3.0))
    return scale


def evaluate_oscillation(
    t: float,
    *,
    axis: Vec3Input = (0.0, 1.0, 0.0),
    amplitude: float = 0.15,
    frequency: float = 2.0,
    phase: float = 0.0,
    damping: float = 0.0,
) -> Vec3Array:
    """Deterministic sinusoidal/damped secondary oscillation (Principle 8: Secondary Action)."""
    dir_v = as_vec3(axis)
    decay = math.exp(-max(0.0, damping) * max(0.0, t)) if damping > 0.0 else 1.0
    wave = amplitude * decay * math.sin(2.0 * math.pi * frequency * t + phase)
    return dir_v * wave


def posterize_time(t: float, *, hold_frames: int = 2, fps: int = 30) -> float:
    """Quantize timestamp `t` to step every `hold_frames` frames (Principle 9: Timing on 2s)."""
    if hold_frames <= 1 or fps <= 0:
        return t
    step_sec = float(hold_frames) / float(fps)
    return math.floor(t / step_sec + 1e-9) * step_sec


def exaggerate_value(value: Vec3Array, rest: Vec3Array, factor: float = 1.0) -> Vec3Array:
    """Amplify displacement away from rest pose (Principle 10: Exaggeration)."""
    return rest + (value - rest) * factor
