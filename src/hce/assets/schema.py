"""Versioned Pydantic schemas for the HCE Asset Pipeline (hce.assets)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ASSET_SCHEMA_VERSION = "1.0"

AssetKind = Literal["mesh", "sprite", "backdrop", "texture", "material_pack"]
AssetSource = Literal["handcrafted", "procedural", "ai_generated", "imported"]
AssetPivot = Literal["bottom_center", "center", "origin"]
AssetAlphaMode = Literal["opaque", "cutout", "blend"]


class AssetMetadata(BaseModel):
    """Mandatory versioned metadata stored in each asset's ``asset.json``."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = ASSET_SCHEMA_VERSION
    id: str = Field(min_length=1)
    name: str | None = None
    kind: AssetKind = "mesh"
    category: str = Field(default="props", min_length=1)
    style: str = Field(default="stylized", min_length=1)
    source: AssetSource = "imported"
    file: str = Field(min_length=1)
    textures: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    pivot: AssetPivot = "bottom_center"
    units: Literal["meters"] = "meters"
    dimensions: tuple[float, float, float] | None = None
    scale_factor: float = Field(default=1.0, gt=0.0)
    triangle_count: int | None = Field(default=None, ge=0)
    has_uvs: bool = True
    has_normals: bool = True
    alpha_mode: AssetAlphaMode = "opaque"
    license: str = "project-internal"
    prompt_provenance: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _normalize_defaults(self) -> AssetMetadata:
        if self.name is None:
            self.name = self.id
        # Deduplicate tags deterministically in lowercase
        seen: set[str] = set()
        clean_tags: list[str] = []
        for tag in self.tags:
            t = tag.strip().lower()
            if t and t not in seen:
                seen.add(t)
                clean_tags.append(t)
        self.tags = clean_tags
        return self


class AssetIssue(BaseModel):
    """Single validation diagnostic emitted by ``validate_asset``."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1)
    severity: Literal["error", "warning"] = "error"
    message: str = Field(min_length=1)


class AssetValidationReport(BaseModel):
    """Structured machine-readable result of validating an asset directory."""

    model_config = ConfigDict(extra="forbid")

    asset_id: str
    asset_dir: str
    valid: bool
    issues: list[AssetIssue] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)


class AssetCatalogEntry(BaseModel):
    """Indexed asset summary stored in ``assets/manifests/catalog.json``."""

    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    kind: AssetKind
    category: str
    style: str
    source: AssetSource
    tier: Literal["library", "generated"]
    asset_dir: str
    file_path: str
    tags: list[str] = Field(default_factory=list)
    dimensions: tuple[float, float, float] | None = None
    triangle_count: int | None = None
    alpha_mode: AssetAlphaMode = "opaque"


class AssetCatalog(BaseModel):
    """Deterministic local asset index written to ``assets/manifests/catalog.json``."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = ASSET_SCHEMA_VERSION
    asset_count: int = 0
    entries: list[AssetCatalogEntry] = Field(default_factory=list)
