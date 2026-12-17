# AI Agent Quickstart Guide — Hybrid Cinematic Engine (HCE)

HCE is designed to be operated autonomously by **any** coding or multimodal AI Agent (Codex, Claude Code, Antigravity, or custom orchestration pipelines) using pure code, YAML/JSON scene specifications, and CLI commands with `--json` structured responses.

## Recommended Autonomous Production Loop

1. **Inspect Schema (Optional First Run):**
   ```powershell
   hce schema export --out scene.schema.json
   ```
2. **Author Scene (Declarative YAML/JSON or Python `SceneBuilder`):**
   - Use CLI commands (`hce init`, `hce scene create`, `hce material add`, `hce object add`, `hce camera add`, `hce light add`, `hce animate add`, `hce style line-art`, `hce layer2d add`, `hce shot add`, `hce style post-process`), **or**
   - Write a Python script using `hce.api.create_scene(...)` (see `examples/phase5_cinematic_short.py`).
3. **Validate Statically:**
   ```powershell
   hce scene validate scene.yaml --json
   hce eval scene.yaml --time 1.25 --json
   ```
4. **Visual Feedback Loop (Fast Contact Sheet Preview):**
   ```powershell
   hce preview scene.yaml --out previews/sheet.png --contact-sheet 6 --cols 3 --width 360 --height 202 --json
   ```
   Inspect `previews/sheet.png` and the JSON `warnings` / `framing` diagnostics (frustum visibility & screen coverage). Adjust camera framing, lighting, timing, or motion modifiers until staging looks sharp.
5. **Final Headless Export:**
   ```powershell
   # MP4 video directly via FFmpeg
   hce export scene.yaml --out renders/final.mp4 --fps 30 --width 1920 --height 1080 --json

   # Or PNG image sequence
   hce render scene.yaml --out-dir renders/frames --fps 30 --json
   ```

## GPU Backend Control (Windows Intel & AMD Radeon)

- Default (`--backend auto`): automatically picks the best native GPU (`D3D12` or `Vulkan`).
- Explicit override via flag (`--backend d3d12` or `--backend vulkan`) or environment variable (`HCE_GPU_BACKEND=vulkan`).
