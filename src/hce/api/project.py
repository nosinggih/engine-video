"""HCE project workspace initialization and manifest schema."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from hce import __version__
from hce.core.errors import ConfigurationError
from hce.scene.schema import SCHEMA_VERSION


class ProjectManifest(BaseModel):
    """Serializable project manifest stored in `hce.project.json`."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    engine_version: str = __version__
    schema_version: str = SCHEMA_VERSION
    scenes_dir: str = "scenes"
    renders_dir: str = "renders"
    previews_dir: str = "previews"


def init_project(directory: str | Path, *, name: str | None = None) -> tuple[Path, ProjectManifest]:
    """Initialize a standalone HCE project directory structure."""
    root = Path(directory).resolve()
    project_name = name or root.name or "hce_project"

    try:
        root.mkdir(parents=True, exist_ok=True)
        manifest = ProjectManifest(name=project_name)
        (root / manifest.scenes_dir).mkdir(parents=True, exist_ok=True)
        (root / manifest.renders_dir).mkdir(parents=True, exist_ok=True)
        (root / manifest.previews_dir).mkdir(parents=True, exist_ok=True)

        manifest_path = root / "hce.project.json"
        manifest_path.write_text(
            json.dumps(manifest.model_dump(mode="json"), indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        raise ConfigurationError(
            f"Failed to initialize project at '{root}': {exc}",
            details={"directory": str(root)},
        ) from exc

    return manifest_path, manifest
