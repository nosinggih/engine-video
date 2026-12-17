# ADR-0005: Deterministic Timestamp Animation and 12-Principles Motion Math

- **Status:** Accepted
- **Date:** 2026-12-17
- **Decision Makers:** Lead Architect & Project Owner

## Context

HCE must produce believable, physics-informed stylized movement incorporating the 12 principles of traditional animation (squash & stretch, anticipation, arcs, follow-through, overlapping action, slow in/out, secondary action, timing, exaggeration) while guaranteeing **100% deterministic evaluation at arbitrary timestamps `t`** (`PROJECT_SPEC.md` Sections 3, 4.6, 4.7).

## Decision

Implement `hce.animation` and `hce.motion` as a **pure functional, timestamp-indexed evaluation pipeline** (`evaluate(scene, t) -> EvaluatedScene`):
1. **Timeline Model:** `Timeline` → `AnimationClip` (override or additive) → `PropertyTrack` → `Keyframe` (`step`, `linear`, `bezier`, `catmull_rom`, `slerp`).
2. **Composable Motion Modifiers:** Reusable math operators attached to tracks or objects in both Python API and JSON/YAML:
   - Analytic closed-form **spring-damper** for step/impulse follow-through.
   - **Deterministic fixed-substep integration (`dt = 1/240s`)** from clip start `t0` (with optional pure memoization) when a spring tracks an arbitrary animated target curve, ensuring random-access seeks match sequential exports identically.
   - Analytic velocity/acceleration-driven **volume-preserving squash & stretch** ($s$ along motion axis, $1/\sqrt{s}$ on perpendicular axes).
   - Parametric **anticipation** counter-motion, **3D arc trajectories**, **hierarchical child delay** (overlapping action), **procedural oscillations**, and **frame posterization** ("on 2s" timing).

## Alternatives Considered

1. **Stateful Real-Time Physics Engine (e.g., Bullet / PyBullet / MuJoCo):**
   - *Pros:* Realistic rigid-body collisions.
   - *Cons:* Hard to direct artistically for stylized cartoon animation, breaks O(1) arbitrary timestamp seeking unless entire simulations are baked/cached, and violates `PROJECT_SPEC.md` Section 7 ("Full physics simulation" is an explicit non-goal).
2. **Basic Keyframe-Only Linear/Ease Interpolation:**
   - *Pros:* Trivial to implement.
   - *Cons:* Produces stiff, mechanical motion; fails Section 3's core philosophy of believable traditional animation principles.

## Consequences

- **Positive:** Bit-identical deterministic frame evaluation across arbitrary seeks, previews, and final exports; artistic control with studio-quality organic movement accessible via concise declarative YAML/JSON or Python calls.
- **Negative:** Fixed-substep spring evaluation for long clips requires integrating from `t0` to `t` on a cold seek.
- **Mitigation:** Clips in typical scenes are short (1–15 seconds, i.e., 240–3,600 trivial scalar/vec3 steps taking < 0.5 ms in Python/NumPy), and a pure per-render-job memoization table eliminates redundant integration during sequential frame exports.
