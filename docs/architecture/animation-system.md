# Animation & Motion Mathematics Architecture

**Status:** Proposed (Phase 0 Deliverable)  
**Core Invariant:** Pure, deterministic evaluation at any arbitrary timestamp `t`

---

## 1. Philosophy: Believable Motion, Not Mechanical Interpolation

Traditional code-driven 3D animations often look robotic because objects move with linear or naive ease curves from point A to point B. Per `PROJECT_SPEC.md` Section 3, HCE treats the **12 Principles of Traditional Animation** and **physics-informed mathematics** as first-class reusable building blocks—accessible both from the Python API and from declarative JSON/YAML scene specs.

At the same time, animation must remain **artistically controllable** (no unpredictable rigid-body simulation explosions) and **100% deterministic** when evaluated at any arbitrary timestamp `t` (whether rendering frame 73 for a preview or exporting frames 0–299 sequentially).

---

## 2. Deterministic Evaluation Model

```text
evaluate(scene: Scene, time: float) -> EvaluatedScene
```

### Evaluation Contract
1. **Stateless Pure Function:** Given identical `(SceneSpec, t)`, `evaluate()` returns bit-identical transforms, camera parameters, material uniforms, and 2D layer properties regardless of previous frames evaluated or GPU hardware.
2. **Hierarchical Evaluation Order:**
   1. Evaluate base keyframe tracks (local `position`, `rotation`, `scale`, camera `fov`/target, material colors/opacity, 2D layer props) at timestamp `t`.
   2. Apply **Time Remapping** (timing curves, speed ramps, clip time-scale).
   3. Apply **Motion Modifiers** (anticipation, arc paths, spring-damper follow-through, velocity-driven squash & stretch, secondary oscillation).
   4. Resolve parent-to-child world transform matrices (`M_world = M_parent * M_local`) in topological scene-graph order, supporting **Overlapping Action** via child delay offsets (`t_child = t - delay`).
3. **Zero Wall-Clock Drift:** Frames are strictly indexed by `t = frame_index / fps` (or arbitrary floating-point seconds for previews).

---

## 3. Data Model: Timeline, Clips, Tracks, and Keyframes

```mermaid
flowchart TD
    Timeline["Timeline (duration, fps)"] --> Clip1["AnimationClip (start_time, end_time, weight, blend_mode)"]
    Clip1 --> Track1["PropertyTrack (target_id, property: position | rotation | scale | fov | color | ...)"]
    Track1 --> KF["Keyframes [(t_i, value_i, interpolation, easing_params)]"]
    Clip1 --> Mod["MotionModifiers [Anticipation, ArcPath, SpringDamper, SquashStretch, Oscillation]"]
```

- **Interpolation Modes:**
  - `step` (hold — essential for Pose-to-Pose blocking and snappy cartoon timing / "animating on twos")
  - `linear`
  - `bezier` (cubic Bezier with explicit handles `(x1, y1, x2, y2)` or named presets)
  - `catmull_rom` (smooth spatial spline passing cleanly through control waypoints for arcs)
  - `slerp` (spherical linear interpolation on quaternions for artifact-free 3D rotations)
- **Blending & Sequencing:**
  - Clips can be placed sequentially or overlapped on the timeline with `override` or `additive` blend modes (enabling **Secondary Action** layered atop primary motion).

---

## 4. Implementing the 12 Principles of Animation Mathematically

Every applicable traditional principle maps to concrete, deterministic mathematical utilities in `hce.motion`:

| # | Traditional Principle | HCE Mathematical & API Representation |
| :--- | :--- | :--- |
| 1 | **Squash and Stretch** | Volume-preserving scale deformation driven by analytic velocity/acceleration magnitude along the motion vector: stretch factor $s = 1 + k \cdot \|\mathbf{v}(t)\|$ (clamped to `[min_s, max_s]`) along the travel axis, with perpendicular axes scaled by $1 / \sqrt{s}$ so $s \cdot (1/\sqrt{s})^2 = 1$ (constant volume!). Also supports impact squash triggers at keyframe contact points. |
| 2 | **Anticipation** | Parametric pre-action wind-up modifier: before a primary move starting at $t_0$ in direction $\mathbf{d}$, applies a smooth counter-displacement $-\alpha \mathbf{d}$ over $[t_0 - \Delta t_{\text{ant}}, t_0]$ (or via `ease_in_back` with configurable overshoot amplitude). |
| 3 | **Staging** | Camera framing helpers in `hce.renderer.camera` (rule-of-thirds offsets, look-at target tracking, shot presets: wide/medium/close-up) plus AI preview diagnostics reporting screen-space bounding boxes and occlusion warnings. |
| 4 | **Straight Ahead & Pose to Pose** | **Pose to Pose:** Keyframes with `step` / `bezier` tracks and named poses. **Straight Ahead:** Procedural motion expressions and force-driven trajectory generators sampled deterministically from $t_0$. |
| 5 | **Follow Through & Overlapping Action** | **Analytic Second-Order Spring-Damper** modifier (`stiffness` $\omega_n$, `damping_ratio` $\zeta$): trails a target signal with natural overshoot and settling. **Overlapping Action:** Parent-child hierarchical lag (`phase_delay`) so appendages/secondary objects trail the root transform automatically. |
| 6 | **Slow In and Slow Out** | Full library of easing curves (`cubic_bezier`, `quad`, `cubic`, `quart`, `quint`, `sine`, `expo`) plus explicit acceleration/deceleration trapezoidal velocity profiles. |
| 7 | **Arcs** | Spatial path interpolators (`ArcMotion` with configurable bend height/normal, circular/elliptical orbit paths, quadratic/cubic Bezier 3D trajectories, and pendulum swing angles) replacing straight-line interpolation. |
| 8 | **Secondary Action** | Additive animation clips & procedural oscillators (`OscillationModifier`: sine, damped wave, deterministic Perlin/Simplex noise) layered over primary tracks without overwriting them. |
| 9 | **Timing** | Clip `time_scale`, frame-stepping / posterize-time (`hold_frames=2` for stylized "animated on 2s" feel), and non-linear time-remapping curves. |
| 10 | **Exaggeration** | Scalar `exaggeration` / `amplitude` multipliers on anticipation, squash-stretch, overshoot, and rotational tilt (`bank_into_turn`). |
| 11 | **Solid Drawing** | Perspective-consistent 3D geometry, silhouette-preserving toon/outline shading, and orthographic/focal-length camera controls. |
| 12 | **Appeal** | Stylistic presets combining crisp proportions, clean staging, intentional lighting/shadow color shifts, and expressive motion curves. |

---

## 5. Solving Determinism for Physics-Informed Motion (Spring-Damper & Forces)

Stateful frame-by-frame physics breaks random-access seeking (`evaluate(scene, 2.4)` vs sequential playback). HCE solves this cleanly with **two deterministic tiers**:

1. **Analytic Closed-Form Solutions (Default — O(1) at any `t`):**
   - For step-target or impulse spring-damper responses (underdamped $\zeta < 1$, critically damped $\zeta = 1$, overdamped $\zeta > 1$), evaluate the exact closed-form differential equation solution directly at $\Delta t = t - t_0$:
     $$x(t) = x_{\text{target}} + e^{-\zeta \omega_n \Delta t}\left(A \cos(\omega_d \Delta t) + B \sin(\omega_d \Delta t)\right), \quad \omega_d = \omega_n\sqrt{1 - \zeta^2}$$
   - Velocity $\mathbf{v}(t)$ and acceleration $\mathbf{a}(t)$ are computed analytically or via symmetric central finite differences ($\Delta \tau = 10^{-4}\text{ s}$) for squash-and-stretch and banking.

2. **Deterministic Fixed-Substep Integration (For arbitrary moving targets / force fields):**
   - When a spring follows an arbitrary animated target curve $\mathbf{p}_{\text{target}}(t)$, integrate from clip start $t_0$ to $t$ using a **fixed internal substep** (`dt = 1/240 s`, semi-implicit Euler or RK4) with an optional pure-function memoization cache keyed by `(track_hash, step_index)`.
   - Because `dt` is fixed and independent of export FPS (24/30/60), seeking directly to `t = 3.5s` produces the **exact same floating-point result** as rendering frames `0..210` sequentially.

---

## 6. Example Declarative Usage (How AI Agents Author Motion)

AI Agents do not write raw calculus; they declare high-level motion intent in JSON/YAML or Python:

```yaml
animations:
  - target: "hero_cube"
    property: "position"
    clip_start: 0.0
    clip_end: 2.0
    keyframes:
      - time: 0.0
        value: [-3.0, 0.5, 0.0]
      - time: 1.2
        value: [3.0, 0.5, 0.0]
        interpolation: "arc"
        arc_height: 2.2
        easing: "ease_in_out_cubic"
    modifiers:
      - type: "anticipation"
        duration: 0.25
        strength: 0.35
      - type: "spring_follow_through"
        stiffness: 18.0
        damping_ratio: 0.45
      - type: "squash_stretch"
        intensity: 0.3
        preserve_volume: true
```

This keeps the surface simple and readable for any AI Agent (Codex, Claude Code, Antigravity, or custom orchestrators) while delivering expressive, studio-grade stylized animation.
