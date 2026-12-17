"""Deterministic easing curves, cubic Bezier timing, and acceleration profiles."""

from __future__ import annotations

import math
from collections.abc import Callable

from hce.core.errors import SceneValidationError


def _clamp01(t: float) -> float:
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    return float(t)


def ease_linear(t: float) -> float:
    return _clamp01(t)


def ease_step(t: float) -> float:
    return 0.0 if t < 1.0 else 1.0


def ease_in_quad(t: float) -> float:
    u = _clamp01(t)
    return u * u


def ease_out_quad(t: float) -> float:
    u = _clamp01(t)
    return 1.0 - (1.0 - u) * (1.0 - u)


def ease_in_out_quad(t: float) -> float:
    u = _clamp01(t)
    return 2.0 * u * u if u < 0.5 else 1.0 - ((-2.0 * u + 2.0) ** 2) * 0.5


def ease_in_cubic(t: float) -> float:
    u = _clamp01(t)
    return u * u * u


def ease_out_cubic(t: float) -> float:
    u = _clamp01(t)
    return 1.0 - (1.0 - u) ** 3


def ease_in_out_cubic(t: float) -> float:
    u = _clamp01(t)
    return 4.0 * u * u * u if u < 0.5 else 1.0 - ((-2.0 * u + 2.0) ** 3) * 0.5


def ease_in_quart(t: float) -> float:
    u = _clamp01(t)
    return u**4


def ease_out_quart(t: float) -> float:
    u = _clamp01(t)
    return 1.0 - (1.0 - u) ** 4


def ease_in_out_quart(t: float) -> float:
    u = _clamp01(t)
    return 8.0 * (u**4) if u < 0.5 else 1.0 - ((-2.0 * u + 2.0) ** 4) * 0.5


def ease_in_sine(t: float) -> float:
    u = _clamp01(t)
    return 1.0 - math.cos((u * math.pi) * 0.5)


def ease_out_sine(t: float) -> float:
    u = _clamp01(t)
    return math.sin((u * math.pi) * 0.5)


def ease_in_out_sine(t: float) -> float:
    u = _clamp01(t)
    return -(math.cos(math.pi * u) - 1.0) * 0.5


def ease_in_expo(t: float) -> float:
    u = _clamp01(t)
    return 0.0 if u == 0.0 else float(2.0 ** (10.0 * u - 10.0))


def ease_out_expo(t: float) -> float:
    u = _clamp01(t)
    return 1.0 if u == 1.0 else float(1.0 - 2.0 ** (-10.0 * u))


def ease_in_out_expo(t: float) -> float:
    u = _clamp01(t)
    if u == 0.0 or u == 1.0:
        return u
    if u < 0.5:
        return float((2.0 ** (20.0 * u - 10.0)) * 0.5)
    return float((2.0 - 2.0 ** (-20.0 * u + 10.0)) * 0.5)


def ease_in_back(t: float, overshoot: float = 1.70158) -> float:
    """Pulls back before accelerating forward (built-in anticipation curve)."""
    u = _clamp01(t)
    c3 = overshoot + 1.0
    return c3 * u * u * u - overshoot * u * u


def ease_out_back(t: float, overshoot: float = 1.70158) -> float:
    """Overshoots the target slightly before settling back (built-in follow-through)."""
    u = _clamp01(t)
    c3 = overshoot + 1.0
    return 1.0 + c3 * ((u - 1.0) ** 3) + overshoot * ((u - 1.0) ** 2)


def ease_in_out_back(t: float, overshoot: float = 1.70158) -> float:
    u = _clamp01(t)
    c2 = overshoot * 1.525
    if u < 0.5:
        return (((2.0 * u) ** 2) * ((c2 + 1.0) * 2.0 * u - c2)) * 0.5
    return (((2.0 * u - 2.0) ** 2) * ((c2 + 1.0) * (u * 2.0 - 2.0) + c2) + 2.0) * 0.5


def ease_out_bounce(t: float) -> float:
    u = _clamp01(t)
    n1 = 7.5625
    d1 = 2.75
    if u < 1.0 / d1:
        return n1 * u * u
    if u < 2.0 / d1:
        u -= 1.5 / d1
        return n1 * u * u + 0.75
    if u < 2.5 / d1:
        u -= 2.25 / d1
        return n1 * u * u + 0.9375
    u -= 2.625 / d1
    return n1 * u * u + 0.984375


def ease_out_elastic(t: float) -> float:
    u = _clamp01(t)
    if u == 0.0 or u == 1.0:
        return u
    c4 = (2.0 * math.pi) / 3.0
    return float((2.0 ** (-10.0 * u)) * math.sin((u * 10.0 - 0.75) * c4) + 1.0)


def cubic_bezier(t: float, x1: float, y1: float, x2: float, y2: float) -> float:
    """Evaluate a 1D CSS/animation cubic-bezier timing curve B(u) with P0=(0,0), P3=(1,1)."""
    target_x = _clamp01(t)
    if target_x <= 0.0:
        return 0.0
    if target_x >= 1.0:
        return 1.0

    def sample_x(u: float) -> float:
        return ((3.0 * (1.0 - u) * (1.0 - u) * u) * x1) + ((3.0 * (1.0 - u) * u * u) * x2) + u**3

    def sample_dx(u: float) -> float:
        return (
            3.0 * (1.0 - u) * (1.0 - u) * x1
            + 6.0 * (1.0 - u) * u * (x2 - x1)
            + 3.0 * u * u * (1.0 - x2)
        )

    def sample_y(u: float) -> float:
        return ((3.0 * (1.0 - u) * (1.0 - u) * u) * y1) + ((3.0 * (1.0 - u) * u * u) * y2) + u**3

    # Newton-Raphson with bracketed bisection fallback for guaranteed convergence
    u = target_x
    for _ in range(8):
        err = sample_x(u) - target_x
        if abs(err) < 1e-7:
            return sample_y(u)
        dx = sample_dx(u)
        if abs(dx) < 1e-6:
            break
        u = max(0.0, min(1.0, u - err / dx))

    lo, hi = 0.0, 1.0
    u = target_x
    for _ in range(24):
        mid_x = sample_x(u)
        if abs(mid_x - target_x) < 1e-7:
            break
        if mid_x < target_x:
            lo = u
        else:
            hi = u
        u = 0.5 * (lo + hi)
    return sample_y(u)


def accel_decel_profile(
    t: float,
    *,
    accel_ratio: float = 0.25,
    decel_ratio: float = 0.25,
) -> float:
    """Trapezoidal velocity profile (constant accel -> cruise -> constant decel) in [0, 1]."""
    u = _clamp01(t)
    a = max(0.0, min(0.5, accel_ratio))
    d = max(0.0, min(0.5, decel_ratio))
    cruise = max(0.0, 1.0 - a - d)
    # Peak velocity such that area under trapezoid == 1.0
    v_max = 1.0 / (0.5 * a + cruise + 0.5 * d)

    if a > 0.0 and u < a:
        return 0.5 * (v_max / a) * u * u
    if u <= 1.0 - d:
        return 0.5 * v_max * a + v_max * (u - a)
    rem = 1.0 - u
    return 1.0 - (0.5 * (v_max / d) * rem * rem if d > 0.0 else 0.0)


EASING_FUNCTIONS: dict[str, Callable[[float], float]] = {
    "linear": ease_linear,
    "step": ease_step,
    "ease_in_quad": ease_in_quad,
    "ease_out_quad": ease_out_quad,
    "ease_in_out_quad": ease_in_out_quad,
    "ease_in_cubic": ease_in_cubic,
    "ease_out_cubic": ease_out_cubic,
    "ease_in_out_cubic": ease_in_out_cubic,
    "ease_in_quart": ease_in_quart,
    "ease_out_quart": ease_out_quart,
    "ease_in_out_quart": ease_in_out_quart,
    "ease_in_sine": ease_in_sine,
    "ease_out_sine": ease_out_sine,
    "ease_in_out_sine": ease_in_out_sine,
    "ease_in_expo": ease_in_expo,
    "ease_out_expo": ease_out_expo,
    "ease_in_out_expo": ease_in_out_expo,
    "ease_in_back": ease_in_back,
    "ease_out_back": ease_out_back,
    "ease_in_out_back": ease_in_out_back,
    "ease_out_bounce": ease_out_bounce,
    "ease_out_elastic": ease_out_elastic,
    "accel_decel": accel_decel_profile,
}


def apply_easing(
    t: float,
    easing: str = "linear",
    bezier_handles: tuple[float, float, float, float] | None = None,
) -> float:
    """Evaluate a named easing curve or explicit cubic Bezier handles."""
    if bezier_handles is not None:
        return cubic_bezier(t, *bezier_handles)
    fn = EASING_FUNCTIONS.get(easing)
    if fn is None:
        raise SceneValidationError(
            f"Unknown easing curve '{easing}'",
            details={"easing": easing, "available": sorted(EASING_FUNCTIONS.keys())},
        )
    return fn(t)
