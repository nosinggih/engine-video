"""Deterministic JSON and YAML serialization for HCE scenes and JSON Schema export."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import ValidationError

from hce.core.errors import SceneSerializationError, SceneValidationError
from hce.scene.graph import Scene
from hce.scene.schema import SceneSpec

SerializationFormat = Literal["auto", "json", "yaml"]


def _resolve_format(path: Path, fmt: SerializationFormat) -> Literal["json", "yaml"]:
    if fmt != "auto":
        return fmt
    suffix = path.suffix.lower()
    if suffix in {".yaml", ".yml"}:
        return "yaml"
    if suffix == ".json":
        return "json"
    raise SceneSerializationError(
        f"Cannot infer serialization format from extension '{suffix}'; use .json, .yaml, or .yml",
        details={"path": str(path)},
    )


def save_scene(
    scene: Scene | SceneSpec,
    path: str | Path,
    *,
    fmt: SerializationFormat = "auto",
) -> Path:
    """Serialize a Scene or SceneSpec deterministically to JSON or YAML."""
    target = Path(path)
    resolved_fmt = _resolve_format(target, fmt)
    spec = scene.to_spec() if isinstance(scene, Scene) else scene
    payload = spec.model_dump(mode="json")

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if resolved_fmt == "json":
            text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        else:
            text = yaml.safe_dump(
                payload,
                sort_keys=False,
                allow_unicode=True,
                default_flow_style=False,
            )
        target.write_text(text, encoding="utf-8")
    except OSError as exc:
        raise SceneSerializationError(
            f"Failed to write scene file '{target}': {exc}",
            details={"path": str(target)},
        ) from exc

    return target


def load_scene(path: str | Path, *, fmt: SerializationFormat = "auto") -> Scene:
    """Load and strictly validate a Scene from a JSON or YAML file."""
    source = Path(path)
    if not source.exists():
        raise SceneSerializationError(
            f"Scene file not found: '{source}'",
            details={"path": str(source)},
        )
    resolved_fmt = _resolve_format(source, fmt)

    try:
        raw_text = source.read_text(encoding="utf-8")
        data: Any = json.loads(raw_text) if resolved_fmt == "json" else yaml.safe_load(raw_text)
    except (OSError, json.JSONDecodeError, yaml.YAMLError) as exc:
        raise SceneSerializationError(
            f"Failed to parse {resolved_fmt.upper()} scene file '{source}': {exc}",
            details={"path": str(source), "format": resolved_fmt},
        ) from exc

    if not isinstance(data, dict):
        raise SceneValidationError(
            f"Scene file '{source}' must contain a top-level object/mapping",
            details={"path": str(source)},
        )

    try:
        spec = SceneSpec.model_validate(data)
    except ValidationError as exc:
        raise SceneValidationError(
            f"Scene validation failed for '{source}': {exc.error_count()} error(s)",
            details={"path": str(source), "validation_errors": exc.errors()},
        ) from exc

    return Scene(spec)


def export_scene_json_schema() -> dict[str, Any]:
    """Export the JSON Schema for SceneSpec so AI Agents can validate scenes statically."""
    return SceneSpec.model_json_schema()


def save_scene_json_schema(path: str | Path) -> Path:
    """Write SceneSpec JSON Schema to disk."""
    target = Path(path)
    schema = export_scene_json_schema()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target
