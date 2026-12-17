# ADR-0003: Versioned Scene Specification, CLI, Python API, and AI Preview Loop

- **Status:** Accepted
- **Date:** 2026-12-17
- **Decision Makers:** Lead Architect & Project Owner

## Context

HCE's primary users are AI Agents (Codex, Claude Code, Antigravity, custom orchestrators) working headlessly without a GUI. Agents need both declarative scene authoring (safe, inspectable, machine-validatable) and programmatic scripting (for procedural geometry and complex motion), plus a fast way to visually verify framing and staging before committing to a full multi-second video export.

## Decision

Provide a **four-part vendor-agnostic interface**:
1. **Versioned Scene Specification (`schema_version: "1.0"`):** Defined with `pydantic` v2, supporting both **JSON** and **YAML** seamlessly, with an exportable JSON Schema (`hce schema export`).
2. **High-Level CLI (`hce`, built with `typer`):** Supports project/scene/object/material/camera/animation/preview/render/export commands, with a universal `--json` flag returning deterministic structured responses (`ok`, `data`, `warnings`, `errors`, `timings_ms`).
3. **Python Programmatic API (`hce.api`):** Mirrors the declarative schema cleanly so procedural Python scripts can build, mutate, serialize, preview, and render scenes without touching low-level GPU primitives.
4. **AI Visual Feedback Loop (`hce preview`):** Supports fast single-frame renders and multi-keyframe **contact sheets** (e.g., 2×3 timestamped grid in ~1–3s) paired with structured framing diagnostics (frustum visibility & screen-space bounding boxes).

## Alternatives Considered

1. **Declarative JSON/YAML Only (No Python API):**
   - *Pros:* Smallest interface surface.
   - *Cons:* Painful for procedural geometry generation, loops, and complex algorithmic motion requested by the user.
2. **Python Scripting Only (No Declarative Scene Spec):**
   - *Pros:* Maximum flexibility.
   - *Cons:* Harder to inspect, serialize, diff, validate statically, or manipulate cleanly via atomic CLI commands (`hce object add ...`).
3. **Custom Proprietary DSL:**
   - *Pros:* Potentially terse syntax.
   - *Cons:* Requires custom parser/tooling and forces AI Agents to learn an unfamiliar syntax instead of standard JSON/YAML + Python.

## Consequences

- **Positive:** Any coding agent can immediately author valid scenes using standard JSON/YAML or Python, inspect errors programmatically via `--json`, and visually self-correct using contact sheets.
- **Negative:** Requires keeping the declarative schema, CLI commands, and Python API synchronized.
- **Mitigation:** Make the `pydantic` domain models the single source of truth—both JSON/YAML serialization, JSON Schema generation, Python API builders, and CLI commands operate on the exact same models.
