# Phase 3 — Deterministic Animation & Motion Mathematics Reference

Phase 3 adds a pure, timestamp-indexed animation runtime (`hce.animation`), reusable 12-principles motion mathematics (`hce.motion`), multi-keyframe **Contact Sheet Previews** for AI visual inspection, and deterministic PNG image-sequence rendering (`hce.export.sequence`).

## 1. Deterministic Evaluation Model

`Scene.evaluate(time=t)` is a pure function: given the same scene specification and timestamp `t`, it returns bit-identical transforms, cameras, and bounds regardless of seeking order or GPU backend.

## 2. Supported Interpolation & Motion Modifiers

- **Interpolations:** `step`, `linear`, `bezier`, `arc` (3D parabolic trajectory with configurable `arc_height` and `arc_axis`), `catmull_rom` (smooth 3D waypoint spline), and `slerp` (quaternion spherical interpolation for artifact-free 3D rotation).
- **Easings (`hce.motion.easing`):** `linear`, `step`, `ease_{in,out,in_out}_{quad,cubic,quart,sine,expo,back}`, `ease_out_bounce`, `ease_out_elastic`, `accel_decel`, plus custom `bezier_handles=(x1, y1, x2, y2)`.
- **Motion Modifiers (`MotionModifierSpec`):**
  - `anticipation`: smooth counter-motion wind-up preceding an action.
  - `spring_follow_through`: deterministic fixed-substep (`240 Hz`) second-order spring-damper for natural overshoot and settling.
  - `squash_stretch`: analytic velocity-driven volume-preserving scale deformation ($s_x s_y s_z = 1$).
  - `overlap_delay`: phase delay shifting evaluation time for overlapping child action.
  - `oscillation`: deterministic sinusoidal/damped secondary action.
  - `posterize_time`: frame-stepping ("animating on 2s") stylized timing.

## 3. CLI Commands

```powershell
# Add a keyframed animation with arc + anticipation + spring + squash & stretch
hce animate add scene.yaml --target hero --property position ^
  --keyframes "0.35:-2,0.5,0;1.5:2,0.5,0" --interpolation arc --arc-height 2.0 ^
  --easing ease_in_out_cubic --anticipation 0.25:0.4 --spring 18:0.45 --squash-stretch 0.3 --json

# Evaluate exact transforms & cameras at any timestamp
hce eval scene.yaml --time 0.85 --json

# Fast 6-frame labeled Contact Sheet for AI Agent visual feedback
hce preview scene.yaml --out previews/sheet.png --contact-sheet 6 --cols 3 --width 360 --height 202 --json

# Deterministic PNG image sequence export
hce render scene.yaml --out-dir renders/seq --fps 30 --width 1280 --height 720 --json
```
