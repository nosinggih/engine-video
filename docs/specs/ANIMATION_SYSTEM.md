# Animation System Specification
## Physics-Informed and Principle-Based Deterministic Animation

*Harmonized from `docs/revisi/ANIMATION_SYSTEM.md` · Core Runtime Verified (Phase 3) · Validation & Dynamics Extensions: **Phase 8***

## 1. Philosophy & Core Invariants

HCE prioritizes **believable, expressive motion** (weight, momentum, intention, timing, impact, secondary follow-through) over mechanically linear interpolation—while keeping **100% deterministic timestamp evaluation** (`evaluate(scene, t) -> EvaluatedScene`) independent of frame request order or renderer state.

## 2. Implemented Capabilities (Verified in Phase 3)

- **12 Traditional Animation Principles in `hce.motion`:**
  - *Squash & Stretch:* analytic velocity-driven volume-preserving scale deformation ($s_x s_y s_z = 1$).
  - *Anticipation:* C¹ counter-motion wind-up modifier (`AnticipationModifierSpec`).
  - *Staging:* camera framing helpers (`compute_framing_camera`) + frustum coverage diagnostics.
  - *Pose-to-Pose & Straight Ahead:* `step`/keyframe blocking + procedural motion modifiers.
  - *Follow-Through & Overlapping Action:* analytic closed-form & fixed-substep (`240 Hz`) second-order **Spring-Damper** (`SpringFollowThroughModifierSpec`) + hierarchical phase delay (`OverlapDelayModifierSpec`).
  - *Slow In & Slow Out:* 22 named easing curves, exact `cubic_bezier`, `accel_decel_profile`.
  - *Arcs:* 3D parabolic `arc` trajectories, `catmull_rom` splines, circular orbits, and quaternion `slerp`.
  - *Secondary Action:* deterministic damped sinusoidal oscillations (`OscillationModifierSpec`) & additive clips.
  - *Timing & Exaggeration:* clip `time_scale`, looping, `posterize_time` ("on 2s"), and amplitude multipliers.
- **Timeline & Evaluation (`hce.animation`):** Clips, multi-property tracks (`position`, `rotation`, `scale`, camera `position`/`target`/`fov_deg`/`ortho_size`), `override`/`additive` blending, and multi-shot `ShotSpec` sequencing.

## 3. Planned V2 Additions (Phase 8)

- **Additional Motion Behaviors:** Explicit `pendulum_swing`, `impact_bounce` (contact squash + rebound), and deterministic 1D/3D force-impulse trajectory helpers.
- **Automated Animation Validator (`hce animate validate`):**
  - Detects invalid clip/keyframe ranges, extreme transform discontinuities (teleport spikes), static zero-motion tracks, unexpected severe AABB intersections where flagged, and verifies random-seek vs sequential determinism automatically.

## 4. Explicit Future Scope (Post-V2)

Skeletal character rigging, inverse kinematics (IK), facial animation, lip synchronization, and motion capture remain deferred until after V2 completion.
