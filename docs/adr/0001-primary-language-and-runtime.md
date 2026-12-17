# ADR-0001: Primary Programming Language and Runtime Environment

- **Status:** Accepted
- **Date:** 2026-12-17
- **Decision Makers:** Lead Architect & Project Owner

## Context

HCE must be an independent, headless, CLI/API-first 3D and hybrid 2D/3D animation engine designed primarily for AI Agents on Windows (supporting Intel UHD and AMD Radeon GPUs) with a local performance target of rendering a 5-second scene in under 5 minutes.

Local environment inspection confirmed:
- **Installed:** Python `3.13.15` and Python `3.14.7`, Git `2.52.0`, FFmpeg `9.1`.
- **Not installed:** MSVC (`cl`), GCC (`g++`), Clang, CMake, Rust (`rustc`/`cargo`), Visual Studio Build Tools.
- The project owner is comfortable with Python or C++ and prioritizes rapid, maintainable, dependency-clean progress over building every subsystem from scratch.

## Decision

Adopt **Python 3.13+** (strictly typed with `mypy --strict`, `pydantic` v2, and vectorized `numpy`) as the primary engine, CLI, and scripting language, paired with **WGSL** for GPU shaders. Pin the recommended local virtual environment to **Python 3.13** (`3.13.15`) to guarantee complete prebuilt Windows binary wheel support across native graphics/2D libraries (`wgpu`, `numpy`, `pycairo`, `pillow`).

## Alternatives Considered

1. **C++20 Core + Python Bindings (`nanobind`/`pybind11`):**
   - *Pros:* Maximum CPU throughput, single native executable option.
   - *Cons:* Requires installing multi-GB Visual Studio Build Tools + CMake on every Windows machine (Intel + Radeon), dual-language ABI maintenance, and slower AI-agent compile/edit iteration cycles. CPU scene/animation evaluation for stylized scenes takes only ~1–3 ms/frame in Python/NumPy anyway.
2. **Rust Core + CLI:**
   - *Pros:* Memory safety, strong performance, native `wgpu` integration.
   - *Cons:* Toolchain not installed locally, unfamiliar to the project owner, slower prototyping of procedural geometry/CLI/JSON schema ergonomics compared to Python.
3. **TypeScript / Node.js:**
   - *Pros:* Node `v24.18.0` is installed.
   - *Cons:* Weak native headless desktop GPU ecosystem outside browser/Three.js (which is explicitly prohibited by `PROJECT_SPEC.md`).

## Consequences

- **Positive:** Zero C++/Rust compiler required on Intel or Radeon dev machines; prebuilt native wheels deliver native GPU (`wgpu-native` in Rust), C-speed math (`numpy`), C-speed 2D vectors (`pycairo`), and C-speed encoding (`FFmpeg`). AI Agents natively excel at authoring Python scripts and inspecting typed schemas.
- **Negative:** Python GIL and interpreter overhead exist for non-vectorized per-vertex loops.
- **Mitigation:** Vectorize all mesh/transform operations in `numpy`; keep subsystem boundaries clean so any future CPU bottleneck can be accelerated in an isolated C++/Rust extension without altering HCE's API or scene schema.
