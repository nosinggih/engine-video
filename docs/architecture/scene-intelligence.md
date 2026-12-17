# Scene Intelligence & Visual Validation Architecture (V2)

**Status:** Design Specification (Targeted for Phase 8 / Stage C)  
**Companion Specifications:** [docs/specs/SCENE_INTELLIGENCE.md](../specs/SCENE_INTELLIGENCE.md) · [docs/specs/VISUAL_DIRECTION.md](../specs/VISUAL_DIRECTION.md) · [docs/specs/ANIMATION_SYSTEM.md](../specs/ANIMATION_SYSTEM.md)  
**Related ADR:** [ADR-0008](../adr/0008-scene-intelligence-and-visual-validation.md)

---

## 1. Purpose & Design Drivers

Phases 0–5 gave AI agents low-level deterministic primitives (`SceneBuilder`, `hce preview --contact-sheet`, framing diagnostics) to author and render scenes. However, consistent high-craft visual output requires structured reasoning **before** building geometry and objective automated quality verification **after** rendering—without coupling HCE to any single LLM vendor or external cloud API.

This document specifies `hce.intelligence`, a local, deterministic, provider-agnostic architecture for:
1. **Structured Pre-Build Planning (`ScenePlan`)** — Decomposing a creative brief or visual benchmark into scale hierarchy, asset vs. procedural strategy, lighting mood, and camera staging.
2. **5-Pass Progressive Construction** — Enforcing incremental blocking, silhouette, detail, lighting, and validation checkpoints.
3. **Automated Visual & Animation Validation (Gates A, B, C)** — Fast CPU/NumPy + Pillow image analysis and trajectory checks emitting structured JSON issues and actionable fix recommendations.
4. **Visual Benchmark Library & Visual Regression Suite** — Style reference packs and deterministic golden-frame / metric-band regression tests.

---

## 2. Package Layout

```text
src/hce/intelligence/
├── __init__.py          # Public exports
├── plan.py              # Versioned ScenePlan Pydantic schema, serializer & structural checker
├── benchmark.py         # Visual Benchmark Library loader (assets/benchmarks/<style-id>/)
├── validator.py         # Gate A (structural) + Gate B (visual image metrics) + structured report
├── anim_validator.py    # Animation plausibility checker (ground penetration, velocity/accel spikes, timing)
└── regression.py        # Visual regression runner (pixel PSNR/MAE + metric-band tolerance checks)
```

---

## 3. `ScenePlan` Schema (`hce.intelligence.plan`)

A `ScenePlan` (`schema_version: "1.0"`, YAML or JSON) is the contract between an AI agent's creative reasoning and HCE's scene builder. Any agent (Claude, Gemini, GPT, local LLM, or human script) can author, validate, and execute it:

```yaml
schema_version: "1.0"
plan_id: "sunny_morning_tricycle_01"
brief: "A red stylized tricycle rides down a bumpy country meadow path on a bright morning."
benchmark_style: "stylized_morning_meadow"
target_duration_s: 5.0
fps: 30
resolution: [1280, 720]

scale_reference:
  unit: "meters"
  hero_id: "tricycle_rig"
  hero_height_m: 0.75

palette:
  sky_horizon: [0.95, 0.90, 0.72]
  sky_zenith: [0.35, 0.65, 0.95]
  key_light_tint: [1.0, 0.94, 0.80]
  hero_accent: [0.85, 0.16, 0.14]
  foliage_mid: [0.28, 0.52, 0.20]

objects:
  - id: "tricycle_rig"
    role: "hero"
    strategy: "procedural"       # asset | procedural | ai_assisted
    target_height_m: 0.75
    notes: "Rigged rear-wheel chase hero with independent wheel spin and suspension roll"
  - id: "morning_backdrop"
    role: "background"
    strategy: "ai_assisted"
    asset_id: "sunny_morning_backdrop_v1"
  - id: "meadow_foliage"
    role: "midground_dressing"
    strategy: "asset"
    asset_id: "meadow_foliage_clump_v1"
    instance_count: 32

lighting:
  mood: "warm_morning_backlit"
  key_elevation_deg: 28.0
  fog_enabled: true
  fog_color: [0.92, 0.90, 0.80]
  fog_start_m: 12.0
  fog_end_m: 45.0

camera:
  shot_type: "rear_chase"
  fov_deg: 46.0
  expected_hero_coverage: [0.06, 0.35]

passes_completed:
  - "blocking"
```

### Gate A — Pre-Build Plan & Scene Structural Validation
Before rendering a full sequence, `validate_scene_structure(scene_spec, plan=None)` verifies:
- Every object referenced in `ScenePlan` exists in `SceneSpec` (when a plan is provided).
- No hero or grounded prop floats unreasonably above ground or clips severely below ground (AABB vs. ground plane check).
- Hero bounding box falls inside the active camera frustum at start, mid, and end timestamps, within `expected_hero_coverage`.
- All `asset_id` / texture / image references resolve cleanly.
- Scale ratios between hero and surrounding dressing match `scale_reference` bounds (prevents 10-meter blades of grass or 2cm vehicles).

---

## 4. 5-Pass Progressive Construction Workflow

HCE codifies the progressive construction workflow so AI agents validate cheap representations before paying full render costs:

```mermaid
flowchart LR
    P1["Pass 1: Blocking<br/>(Scale, Camera, Grounding)"] --> G1{"Gate A<br/>Structural Check"}
    G1 -->|Pass| P2["Pass 2: Silhouette<br/>(Hero Assets + Procedural Shapes)"]
    P2 --> P3["Pass 3: Detail & Hybrid<br/>(Textures, Sprites, Backdrops)"]
    P3 --> P4["Pass 4: Lighting & Atmosphere<br/>(Key/Fill/Rim, Fog, Shadows, Line Art)"]
    P4 --> P5["Pass 5: Visual & Motion Validation<br/>(Contact Sheet + Gate B + Anim Gate)"]
    P5 -->|Issues Found| P3
    P5 -->|Pass| EXP["Final Render / MP4 Export"]
```

- **Pass 1 (Blocking):** Fast low-res preview (`640×360`, flat shading, no shadows/postprocess) verifying camera framing, proportions, and motion timing.
- **Pass 2 (Silhouette):** Swap blocking stand-ins for normalized `.glb`/`.obj` assets or procedural modeling meshes (`lathe`/`extrude`/`bevel`/`loft`); inspect clean figure-ground silhouette contrast.
- **Pass 3 (Detail & Hybrid):** Attach hand-painted/AI textures, alpha-cutout billboard sprites, backdrops, and 3D strokes.
- **Pass 4 (Lighting & Atmosphere):** Configure 3-point stylized lighting, distance fog/haze blending 3D horizon into 2D backdrop, ink line-art thickness, and post-processing.
- **Pass 5 (Validation):** Render labeled contact sheet + run `hce validate visual` and `hce animate validate`.

---

## 5. Automated Visual Validation — Gate B (`hce.intelligence.validator`)

All Gate B metrics run **100% locally in pure NumPy + Pillow** in `< 200 ms` per frame (no ML model downloads, no GPU contention, deterministic across machines):

| Metric Group | Algorithm (NumPy / Pillow) | What It Detects |
| :--- | :--- | :--- |
| **Exposure & Contrast** | Rec.709 luminance histogram (`p05`, `p50`, `p95`, dynamic range, clipped black/white pixel %) | Underexposed muddy frames, blown-out highlights, flat gray washed-out renders |
| **Color & Palette Harmony** | Downsampled RGB/HSV saturation mean, dominant color clusters vs. `ScenePlan.palette` or `BenchmarkStyle` | Desaturated clay renders, clashing neon artifacts, missing atmospheric warmth |
| **Silhouette & Edge Density** | 3×3 Sobel gradient magnitude on luminance + alpha/depth edge ratio inside hero projected bounding box vs. background | Blurry unreadable silhouettes, overly noisy/cluttered busy frames, missing line-art contrast |
| **Framing & Composition** | Projected world-space AABB of hero/secondary objects through `PerspectiveCamera` (extending existing `analyze_framing`) | Clipped hero limbs, hero too tiny (`< 3%` frame area), hero off-center without intent, empty dead space |
| **Horizon & Depth Separation** | Luminance/saturation gradient across vertical thirds (foreground / midground / background) | Flat 2D look where hero blends into backdrop without atmospheric separation |

### Structured Machine-Readable Output

```json
{
  "status": "warn",
  "overall_score": 0.78,
  "metrics": {
    "luminance_mean": 0.56,
    "luminance_p05": 0.11,
    "luminance_p95": 0.91,
    "clipped_white_pct": 0.8,
    "saturation_mean": 0.44,
    "hero_coverage_pct": 14.2,
    "hero_clipped": false,
    "hero_edge_contrast": 0.34,
    "benchmark_palette_distance": 0.14
  },
  "issues": [
    {
      "code": "LOW_BACKGROUND_SEPARATION",
      "severity": "warning",
      "message": "Midground foliage luminance is within 4% of hero silhouette luminance.",
      "object_id": "tricycle_rig"
    }
  ],
  "recommended_actions": [
    "Enable distance fog (fog_start=10m, fog_end=38m) or add warm rim light on hero.",
    "Increase line_art.edge_thickness slightly from 1.0 to 1.4 on hero."
  ]
}
```

### Gate C — Human / Vision-Agent Review Hook
When an AI agent with vision capabilities (or a human reviewer) is in the loop, `hce preview --contact-sheet` produces a single composite PNG grid alongside the Gate B JSON report so qualitative review and quantitative diagnostics happen in one turn.

---

## 6. Animation Plausibility Validator (`hce.intelligence.anim_validator`)

Validates animated scenes across sampled timestamps (`dt = 1 / fps`) before full rendering:
- **Ground Contact & Penetration Check:** Flags grounded objects whose world AABB `min_y` drops below a configurable ground surface tolerance (e.g., `-0.03 m`) or hovers unnaturally during ground-travel segments.
- **Velocity / Acceleration Continuity:** Flags single-frame teleportation spikes (discontinuous position/rotation jumps outside intentional camera cuts).
- **Motion Principle Advisories:** Detects purely linear robotic translation (`easing == "linear"` on non-looping hero moves without overshoot/spring/squash modifiers) and suggests targeted `hce.motion` improvements.
- **Secondary Motion Additions (Phase 8):** Adds deterministic `pendulum` / damped angular sway and `impact_recoil` impulse modifiers to `hce.motion.principles` alongside the existing 22 easings, anticipation, spring-damper, squash & stretch, oscillation, and overlap delay.

---

## 7. Visual Benchmark Library & Visual Regression Suite

### Benchmark Pack Format (`assets/benchmarks/<style-id>/benchmark.json`)
Stores target style reference metadata (and optional reference image(s)):
- Target luminance range (`[min, max]`), contrast ratio, saturation band, dominant hue clusters, recommended line-art settings, and fog/lighting preset defaults.
- Built-in starter benchmarks: `stylized_morning_meadow`, `scifi_tech_motion`, `flat_editorial_toon`.

### Visual Regression Suite (`hce.intelligence.regression` + `tests/test_visual_regression.py`)
- Renders deterministic reference scenes at a fixed seed and resolution (`640×360`).
- Compares against stored metric bands (and optional golden PNGs with generous cross-vendor GPU tolerance, e.g., `MAE <= 2.5 / 255` and `PSNR >= 36 dB`, accounting for minor Intel vs. AMD Radeon floating-point rasterization differences).
- Ensures renderer upgrades (Phase 7 fog, normal maps, spot lights) never silently break existing toon, flat, line-art, or hybrid 2D/3D output.

---

## 8. CLI Interface (`hce plan ...` & `hce validate ...`)

- `hce plan init <output.yaml> --brief "..." [--benchmark stylized_morning_meadow]` — scaffold a valid `ScenePlan` template.
- `hce plan validate <plan.yaml> [--scene scene.yaml] [--json]` — run Gate A schema & scene conformance checks.
- `hce validate visual <scene.yaml> [--frame 0.0 | --contact-sheet] [--plan plan.yaml] [--benchmark <id>] [--json]` — render preview and run Gate B automated visual diagnostics.
- `hce animate validate <scene.yaml> [--ground-y 0.0] [--json]` — run trajectory, ground-penetration, and timing diagnostics.
- `hce benchmark list [--json]` — list available Visual Benchmark style packs.
