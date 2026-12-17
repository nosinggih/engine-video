# ADR-0008: Provider-Agnostic Scene Intelligence, Visual Validation, and Regression Suite

- **Status:** Accepted
- **Date:** 2026-12-17
- **Decision Makers:** Lead Architect & Project Owner

## Context

In the Phases 0–5 MVP, AI agents can build scenes via `SceneBuilder` or CLI, inspect framing diagnostics (`analyze_framing`), and view labeled multi-keyframe contact sheets (`hce preview --contact-sheet`). However, the audit in `docs/revisi/` highlighted a recurring failure mode when AI agents generate scenes directly from prompts without intermediate structure:
- Agents jump straight into building geometry without explicit scale, palette, or lighting plans.
- Rendered issues (flat lighting, muddy contrast, unreadable silhouettes, floating/penetrating objects, robotic linear motion) are only caught manually rather than surfaced automatically as structured, machine-actionable feedback.
- Future renderer upgrades (fog, normal maps, spot lights) risk silently regressing existing visual styles without automated visual regression tests.

## Decision

Introduce a local, deterministic, **LLM-provider-agnostic** intelligence and validation layer (`hce.intelligence`, targeted for Phase 8 / Stage C) with four components:

1. **Versioned `ScenePlan` Contract (`hce.intelligence.plan`):**
   - A structured YAML/JSON pre-build plan declaring brief, target benchmark style, real-world `scale_reference`, color palette targets, per-object construction strategy (`asset | procedural | ai_assisted`), lighting/fog mood, and camera staging.
   - Decoupled from any specific LLM vendor: any AI agent or human script produces/consumes the same validated schema via CLI or Python API.

2. **5-Pass Progressive Construction Workflow:**
   - Codify an explicit progression: **Pass 1 Blocking** → **Pass 2 Silhouette** → **Pass 3 Detail & Hybrid Assets** → **Pass 4 Lighting & Atmosphere** → **Pass 5 Validation**, ensuring cheap structural/motion mistakes are caught before high-resolution rendering.

3. **Three-Gate Validation Model:**
   - **Gate A (Structural):** Verifies `ScenePlan` conformance, asset resolution, scale ratios, ground-contact AABB bounds, and frustum coverage.
   - **Gate B (Automated Visual Metrics):** Pure local NumPy + Pillow analysis (`< 200 ms/frame`) computing exposure/luminance percentiles, clipping, color/palette distance against a benchmark, Sobel silhouette/edge contrast, hero framing coverage, and foreground/background separation—emitting structured JSON with `status`, `overall_score`, `metrics`, `issues[]`, and `recommended_actions[]`.
   - **Gate C (Human / Vision-Agent Review):** Pairs the Gate B JSON report with labeled contact-sheet PNGs for fast qualitative sign-off.

4. **Animation Validator, Benchmark Library, and Visual Regression Suite:**
   - Add `hce animate validate` to flag ground penetration, velocity/acceleration discontinuities, and robotic un-eased linear tracks.
   - Maintain a local `assets/benchmarks/<style-id>/` library (`benchmark.json` + reference specs) and an automated cross-vendor visual regression suite (`tests/test_visual_regression.py`) tolerant of minor Intel vs. AMD Radeon floating-point rasterization deltas.

## Alternatives Considered

1. **Embed a Cloud Vision/LLM API Client Directly Inside HCE:**
   - *Pros:* Could provide natural-language critique directly from CLI commands.
   - *Cons:* Introduces API keys, network dependency, non-determinism, vendor lock-in, and latency; breaks HCE's offline local-first and reproducible test philosophy. The calling AI agent already has vision/reasoning capabilities when Gate C is needed.
2. **Rely Solely on Manual Human Inspection of Contact Sheets:**
   - *Pros:* Zero validation code to maintain.
   - *Cons:* Slows autonomous agent iteration loops and allows silent visual regressions during renderer refactors.
3. **Pixel-Exact Hash Matching for Visual Regression Tests:**
   - *Pros:* Trivial to implement.
   - *Cons:* Brittle across GPU vendors and driver updates (Intel UHD 730 vs. AMD Radeon DX12/Vulkan produce slight sub-pixel MSAA and shading rounding differences).

## Consequences

- **Positive:** Gives every AI agent deterministic, fast, structured visual and motion feedback loops offline; establishes measurable quality gates before final MP4 export; protects rendering stability across Phase 7+ visual upgrades and Intel/AMD hardware.
- **Negative:** Heuristic image metrics (luminance, contrast, Sobel edge density) cannot replace true artistic judgment on their own.
- **Mitigation:** Position Gate B metrics as objective guardrails and structured advisories paired with Gate C contact-sheet review, with explicit per-benchmark configurable thresholds so stylized dark or minimalist scenes do not trigger false failures.
