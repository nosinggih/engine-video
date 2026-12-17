# Technology Decisions & Trade-Off Analysis

**Status:** Proposed (Phase 0 Deliverable)  
**Date:** 2026-12-17  

---

## 1. Local Windows Environment & Hardware Audit

An empirical inspection of the local development workstation (`e:\APLIKASI\engine`) established the following baseline constraints:

| Category | Verified Observation | Architectural Implication |
| :--- | :--- | :--- |
| **Operating System** | Windows 11 (`10.0.26300`, AMD64) | First-class DirectX 12 and Vulkan support |
| **CPU** | 16 logical processors (AMD64) | Ample CPU headroom for Python/NumPy scene evaluation, procedural meshes, and FFmpeg encoding |
| **Primary Local GPU** | **Intel(R) UHD Graphics 730** (Integrated GPU, `vendorID 0x8086`, `deviceID 0x4682`, Driver `101.5768`) | **Avoid legacy Windows OpenGL quirks** on Intel iGPU; favor **DirectX 12** or **Vulkan 1.3** |
| **Secondary Target GPU** | **AMD Radeon** (separate Windows unit, per project requirements) | Must be strictly cross-vendor (no CUDA/OptiX/NV-only extensions); DX12 and Vulkan are first-class on Radeon |
| **Graphics APIs Present** | **Vulkan 1.3.286** (Loader `1.3.301`, Conformance `1.3.6.3`), **DirectX 12** (`d3d12.dll`), **OpenGL** (`opengl32.dll`) | Both DX12 and Vulkan are natively available without extra SDK installs |
| **Python Runtimes** | **Python 3.13.15** and **Python 3.14.7** installed | Use **Python 3.13.15** in `.venv` for rock-solid prebuilt binary wheel coverage across all graphics/2D libraries |
| **Video Encoder** | **FFmpeg 9.1** (`Gyan.FFmpeg` full build) + `ffprobe` on `PATH` | Zero-friction MP4 export via subprocess stdin pipe |
| **Version Control** | Git `2.52.0` on `PATH` | Ready for repository initialization |
| **Native Compilers** | `cl` (MSVC), `g++`, `clang`, `cmake`, `rustc`, `cargo` — **NOT installed** | Choosing C++ or Rust for Phase 1–5 would impose heavy multi-GB toolchain setup on every machine and slow AI-driven iteration |

---

## 2. Candidate Architecture Comparison

Per `PROJECT_SPEC.md` Section 6 and Section 11, three viable architectures were evaluated against the nine official technology selection rules. Browser-based Three.js, external 3D apps (Blender/Unreal/Godot headless), and NVIDIA-only engines (Falcor/OptiX) were excluded upfront as explicit specification violations.

### Alternative A (Recommended): Python 3.13+ Core + `wgpu-py` (`wgpu-native` DX12/Vulkan) + WGSL + `pycairo` + FFmpeg
- **Core Language:** Python 3.13+ (`mypy --strict`, `pydantic` v2, `numpy`)
- **Graphics Abstraction:** `wgpu-py` wrapping precompiled `wgpu-native` (Rust) targeting **DirectX 12** (primary on Windows) and **Vulkan 1.3** (fallback/override)
- **Shading Language:** WGSL (validated by Naga before GPU submission)
- **2D Vector / Composition:** World-space 2D via `wgpu` quads/ribbons + screen-space vector/overlays via `pycairo` (statically linked Windows wheels)
- **Video Export:** `Pillow` (PNG sequences & contact sheets) + `FFmpeg` (MP4)

### Alternative B: Python 3.13+ Core + `ModernGL` (OpenGL 3.3+/4.3) + GLSL + `pycairo` + FFmpeg
- **Core Language:** Python 3.13+
- **Graphics Abstraction:** `ModernGL` (`standalone=True` headless OpenGL context)
- **Shading Language:** GLSL
- **2D Vector / Composition:** `pycairo` + OpenGL textured quad composition
- **Video Export:** `Pillow` + `FFmpeg`

### Alternative C: Native C++20 Core + `bgfx` / `wgpu-native` (or Google Filament) + Python CLI/SDK (`nanobind`)
- **Core Language:** C++20 core + Python wrapper for AI scripting/CLI
- **Graphics Abstraction:** `wgpu-native` C API, `bgfx`, or Google Filament
- **2D Vector / Composition:** Skia C++ or Cairo C++ + custom GPU compositor
- **Video Export:** `stb_image_write` + `FFmpeg`

---

### Evaluation Matrix (Section 6 Selection Criteria)

| Criterion | Alt A: Python + `wgpu-py` (Recommended) | Alt B: Python + `ModernGL` | Alt C: C++20 + `bgfx`/Filament + Python |
| :--- | :--- | :--- | :--- |
| **Rendering Capability** | **High** — Modern programmable pipeline, MSAA, MRT (for outlines/G-buffer), compute shaders, stylized toon/line-art + future PBR/bloom | **Medium** — Good rasterization, but compute shaders & modern features vary across OpenGL drivers | **Very High** — Full native control; Filament favors photoreal PBR over stylized/2D hybrid |
| **Windows Compatibility** | **Excellent** — Native DX12 & Vulkan via precompiled wheels; zero compiler needed | **Good** — Works on Windows, but relies on legacy OpenGL ICD drivers | **Medium** — Requires MSVC Build Tools, CMake, vcpkg across every dev machine |
| **Headless Execution** | **Excellent** — First-class offscreen textures with zero window/HWND hack | **Good** — Standalone context works, often uses hidden dummy WGL context internally | **Excellent** — True offscreen rendering, but higher platform boilerplate |
| **Cross-Vendor GPU (Intel + Radeon)** | **Excellent** — DX12 & Vulkan are primary driver paths for both Intel UHD 730 and AMD Radeon; explicit adapter selection | **Fair** — Intel integrated GPU Windows OpenGL drivers are historically quirk-prone; weak multi-GPU adapter selection | **Excellent** — Native DX12/Vulkan support (Filament Windows D3D12 support is less mature than Vulkan) |
| **Performance (<5 min / 5s scene)** | **Excellent** — GPU-bound rendering + C-speed NumPy/FFmpeg; 150–300 frames at 1080p easily renders in ~10–60s | **Good** — Fast for simple scenes, higher driver overhead on complex multi-pass shaders | **Maximum** — Fastest CPU path, though overkill for stylized scenes with tens–thousands of objects |
| **Development Complexity** | **Low–Medium** — Clean WebGPU resource model; zero C++ build/link cycle | **Low** — Simplest initial shader boilerplate | **High** — Dual-language ABI, build system maintenance, shader toolchains (`matc`/`shaderc`) |
| **Ecosystem Maturity** | **High** — Backed by Firefox/Rust `wgpu` ecosystem and active scientific Python graphics stack | **High** — Mature, though OpenGL itself is effectively frozen/legacy | **High** — Mature C++ libraries, high integration cost |
| **Long-Term Maintainability** | **High** — Single language core + standard WGSL shaders; optional native hot-path acceleration later | **Medium** — Tied to legacy OpenGL driver maintenance | **Medium** — High maintenance burden for a solo/AI-driven project |
| **AI Agent Workflow Integration** | **Excellent** — Native Python API, Pydantic JSON Schema, Typer CLI, fast edit-test loop | **Excellent** — Same Python workflow | **Medium** — Compile/link cycles and C++ template errors slow autonomous AI iteration |

---

## 3. Why Alternative A Wins

1. **Matches the actual hardware & zero-toolchain reality:** Runs immediately on **Python 3.13.15** on the **Intel UHD 730** unit and on the **AMD Radeon** unit using prebuilt binary wheels—no 8 GB Visual Studio C++ install required.
2. **Eliminates Intel Windows OpenGL risk:** Intel UHD Graphics 730 has a verified **Vulkan 1.3.286** driver and first-class **DirectX 12** support. Routing through `wgpu-native` (DX12 primary, Vulkan secondary) bypasses Intel's legacy OpenGL ICD stack completely.
3. **Preserves true engine independence:** Unlike adopting `pygfx`, Panda3D, or Godot, HCE uses `wgpu` strictly as a **low-level Graphics Abstraction Layer** (buffers, textures, shaders, render passes). HCE owns its own scene graph, stylized shaders, line-art pipeline, 12-principle animation runtime, and hybrid 2D/3D compositor.
4. **Future-proof for both Stylized and Sci-Fi/PBR styles:** WGSL render and compute pipelines cleanly support Phase 1–5 stylized toon/flat/outline/Grease-Pencil visuals while remaining 100% ready for future HDR bloom, PBR, GPU instancing, and post-processing styles.
5. **Clean upgrade path:** If CPU-side procedural geometry ever becomes a bottleneck in later versions, isolated hot functions can be moved to C++/Rust extensions without changing a single scene schema, CLI command, or public API.

---

## 4. Rejected Technologies (Explicit Rationale)

- **Three.js / WebGL / Headless Chromium:** Explicitly disallowed by specification (`PROJECT_SPEC.md` Section 6); introduces browser runtime overhead and breaks native standalone engine ownership.
- **Blender / Unreal Engine / Godot Headless:** Explicitly disallowed; HCE must be an independent engine rather than a wrapper around an existing 3D application.
- **Google Filament (C++):** Optimized primarily for photorealistic PBR, requires external `matc` material compilation and C++ build infrastructure, and is a poor ergonomic fit for custom stylized toon/line-art + 2D vector hybrid pipelines.
- **PyGFX / Panda3D / Open3D:** Higher-level scene frameworks that impose their own scene graph and material semantics, undermining HCE's requirement to own its runtime and animation architecture.
- **NVIDIA Falcor / CUDA / OptiX:** Fails the mandatory cross-vendor **Intel + AMD Radeon** requirement.
- **Rust Core (for MVP):** Technically strong, but not installed on the target machine, unfamiliar to the project owner, and slows Phase 1–5 iteration compared to Python + `wgpu-native` (which already gives us Rust's `wgpu` core via precompiled wheels!).

---

## 5. Selected Subsystem Libraries

All dependencies are intentionally minimal, mature, and ship official Windows x64 wheels for Python 3.13:

| Subsystem | Selected Library | Role & Justification |
| :--- | :--- | :--- |
| **Graphics Abstraction** | `wgpu` (`wgpu-py` + `wgpu-native`) | Low-level cross-vendor DX12/Vulkan GPU execution & offscreen rendering |
| **Math & Geometry Arrays** | `numpy` | C-speed vectorized 4×4 transforms, quaternions, mesh buffers, Bezier/spline evaluation |
| **Scene Schema & Validation** | `pydantic` v2 + `pyyaml` | Strongly typed versioned scene specs (JSON/YAML) + auto-generated JSON Schema for AI Agents |
| **CLI Framework** | `typer` | Clean subcommand hierarchy, typed flags, help generation, structured JSON responses |
| **2D Vector & Line Art** | `pycairo` | True 2D vector paths, strokes, caps/joins, gradients, typography, statically linked Windows wheels |
| **Image I/O & Contact Sheets** | `pillow` | PNG frame export, fast preview resizing, labeled contact-sheet grid assembly |
| **Video Encoding** | `FFmpeg` (external CLI, v9.1 verified) | Industry-standard H.264/MP4 encoding via raw-frame `stdin` pipe (no encoder from scratch) |
| **Testing & Quality** | `pytest`, `mypy`, `ruff` | Automated unit/integration/render verification, strict typing, linting |
