"""Local deterministic asset workspace scaffolding, catalog indexing, and AI discovery."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from hce.assets.schema import (
    AssetCatalog,
    AssetCatalogEntry,
    AssetKind,
    AssetMetadata,
    AssetSource,
)
from hce.core.errors import AssetError, AssetNotFoundError, AssetValidationError

ASSET_METADATA_FILENAME = "asset.json"
CATALOG_RELATIVE_PATH = Path("manifests") / "catalog.json"

DEFAULT_ASSET_SUBDIRS: tuple[str, ...] = (
    "library/vehicles",
    "library/characters",
    "library/props",
    "library/foliage",
    "library/environments",
    "library/backdrops",
    "library/textures",
    "library/sprites",
    "generated",
    "benchmarks",
    "manifests",
)


def init_asset_workspace(root_dir: str | Path) -> Path:
    """Scaffold the canonical ``assets/`` directory taxonomy and empty catalog manifest."""
    root = Path(root_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    for rel in DEFAULT_ASSET_SUBDIRS:
        (root / rel).mkdir(parents=True, exist_ok=True)

    catalog_path = root / CATALOG_RELATIVE_PATH
    if not catalog_path.exists():
        empty = AssetCatalog(asset_count=0, entries=[])
        catalog_path.write_text(
            json.dumps(empty.model_dump(mode="json"), indent=2) + "\n",
            encoding="utf-8",
        )
    return root


def load_asset_metadata(asset_dir_or_file: str | Path) -> tuple[AssetMetadata, Path]:
    """Load and validate an ``asset.json`` file, returning ``(metadata, asset_dir)``."""
    target = Path(asset_dir_or_file)
    meta_path = target / ASSET_METADATA_FILENAME if target.is_dir() else target
    if not meta_path.exists():
        raise AssetNotFoundError(f"Asset metadata file not found: {meta_path}")
    try:
        raw = json.loads(meta_path.read_text(encoding="utf-8"))
        meta = AssetMetadata.model_validate(raw)
    except Exception as exc:
        raise AssetValidationError(f"Invalid asset metadata at '{meta_path}': {exc}") from exc
    return meta, meta_path.parent.resolve()


def save_asset_metadata(asset_dir: str | Path, metadata: AssetMetadata) -> Path:
    """Write validated ``asset.json`` deterministically into ``asset_dir``."""
    directory = Path(asset_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    meta_path = directory / ASSET_METADATA_FILENAME
    meta_path.write_text(
        json.dumps(metadata.model_dump(mode="json"), indent=2) + "\n",
        encoding="utf-8",
    )
    return meta_path


class AssetRegistry:
    """Deterministic local asset index and multi-criteria search engine."""

    def __init__(self, root_dir: str | Path = "assets") -> None:
        self.root_dir = Path(root_dir).resolve()

    @property
    def catalog_path(self) -> Path:
        return self.root_dir / CATALOG_RELATIVE_PATH

    def scan(
        self,
        *,
        include_generated: bool = True,
        write_catalog: bool = True,
    ) -> AssetCatalog:
        """Walk ``library/`` (and optionally ``generated/``) to rebuild the catalog."""
        entries: list[AssetCatalogEntry] = []
        seen_ids: dict[str, Path] = {}

        tiers: list[tuple[Literal["library", "generated"], Path]] = [
            ("library", self.root_dir / "library")
        ]
        if include_generated:
            tiers.append(("generated", self.root_dir / "generated"))

        for tier, tier_root in tiers:
            if not tier_root.exists():
                continue
            for meta_path in sorted(tier_root.rglob(ASSET_METADATA_FILENAME)):
                meta, asset_dir = load_asset_metadata(meta_path)
                if meta.id in seen_ids:
                    raise AssetValidationError(
                        f"Duplicate asset id '{meta.id}' in '{asset_dir}' and '{seen_ids[meta.id]}'"
                    )
                seen_ids[meta.id] = asset_dir
                rel_dir = asset_dir.relative_to(self.root_dir).as_posix()
                rel_file = (asset_dir / meta.file).relative_to(self.root_dir).as_posix()
                entries.append(
                    AssetCatalogEntry(
                        id=meta.id,
                        name=meta.name or meta.id,
                        kind=meta.kind,
                        category=meta.category,
                        style=meta.style,
                        source=meta.source,
                        tier=tier,
                        asset_dir=rel_dir,
                        file_path=rel_file,
                        tags=list(meta.tags),
                        dimensions=meta.dimensions,
                        triangle_count=meta.triangle_count,
                        alpha_mode=meta.alpha_mode,
                    )
                )

        entries.sort(key=lambda e: (0 if e.tier == "library" else 1, e.category, e.id))
        catalog = AssetCatalog(asset_count=len(entries), entries=entries)

        if write_catalog:
            self.catalog_path.parent.mkdir(parents=True, exist_ok=True)
            self.catalog_path.write_text(
                json.dumps(catalog.model_dump(mode="json"), indent=2) + "\n",
                encoding="utf-8",
            )
        return catalog

    def load_or_scan(self, *, include_generated: bool = True) -> AssetCatalog:
        """Load cached catalog if present; otherwise scan disk."""
        if self.catalog_path.exists():
            try:
                raw = json.loads(self.catalog_path.read_text(encoding="utf-8"))
                catalog = AssetCatalog.model_validate(raw)
                if not include_generated:
                    filtered = [e for e in catalog.entries if e.tier == "library"]
                    return AssetCatalog(asset_count=len(filtered), entries=filtered)
                return catalog
            except Exception:
                pass
        return self.scan(include_generated=include_generated, write_catalog=False)

    def register(
        self,
        asset_dir: str | Path,
        metadata: AssetMetadata,
        *,
        rebuild_catalog: bool = True,
    ) -> Path:
        """Write ``asset.json`` inside ``root_dir`` and refresh the catalog."""
        target_dir = Path(asset_dir).resolve()
        try:
            target_dir.relative_to(self.root_dir)
        except ValueError as exc:
            raise AssetError(
                f"Asset directory '{target_dir}' must reside under registry root '{self.root_dir}'"
            ) from exc

        meta_path = save_asset_metadata(target_dir, metadata)
        if rebuild_catalog:
            self.scan(include_generated=True, write_catalog=True)
        return meta_path

    def search(
        self,
        query: str | None = None,
        *,
        category: str | None = None,
        style: str | None = None,
        kind: AssetKind | None = None,
        source: AssetSource | None = None,
        tags: Sequence[str] | None = None,
        max_triangles: int | None = None,
        include_generated: bool = True,
        rescan: bool = True,
    ) -> list[AssetCatalogEntry]:
        """Search registered assets with deterministic multi-criteria filtering & ranking."""
        catalog = (
            self.scan(include_generated=include_generated, write_catalog=False)
            if rescan
            else self.load_or_scan(include_generated=include_generated)
        )

        req_tags = {t.strip().lower() for t in (tags or []) if t.strip()}
        tokens = [t.lower() for t in (query or "").split() if t.strip()]

        scored: list[tuple[int, str, AssetCatalogEntry]] = []
        for entry in catalog.entries:
            if category is not None and entry.category.lower() != category.lower():
                continue
            if style is not None and entry.style.lower() != style.lower():
                continue
            if kind is not None and entry.kind != kind:
                continue
            if source is not None and entry.source != source:
                continue
            if max_triangles is not None and (
                entry.triangle_count is not None and entry.triangle_count > max_triangles
            ):
                continue
            if req_tags and not req_tags.issubset(set(entry.tags)):
                continue

            score = 0
            if tokens:
                hay_id = entry.id.lower()
                hay_name = entry.name.lower()
                hay_cat = entry.category.lower()
                hay_style = entry.style.lower()
                hay_tags = set(entry.tags)
                matched_any = False
                for tok in tokens:
                    if tok == hay_id:
                        score += 10
                        matched_any = True
                    elif tok in hay_id or tok in hay_name:
                        score += 6
                        matched_any = True
                    if tok in hay_tags:
                        score += 5
                        matched_any = True
                    elif any(tok in t for t in hay_tags):
                        score += 3
                        matched_any = True
                    if tok in hay_cat or tok in hay_style:
                        score += 2
                        matched_any = True
                if not matched_any:
                    continue
            # Prefer curated library tier over generated staging tier on ties
            if entry.tier == "library":
                score += 1
            scored.append((score, entry.id, entry))

        scored.sort(key=lambda item: (-item[0], item[1]))
        return [item[2] for item in scored]

    def resolve_entry(self, asset_id: str) -> AssetCatalogEntry:
        """Resolve an ``asset_id`` to its ``AssetCatalogEntry`` or raise ``AssetNotFoundError``."""
        catalog = self.scan(include_generated=True, write_catalog=False)
        for entry in catalog.entries:
            if entry.id == asset_id:
                return entry
        raise AssetNotFoundError(
            f"Asset '{asset_id}' not found in asset registry '{self.root_dir}'"
        )

    def resolve(self, asset_id: str) -> tuple[AssetMetadata, Path]:
        """Resolve an ``asset_id`` to ``(AssetMetadata, absolute_primary_file_path)``."""
        entry = self.resolve_entry(asset_id)
        asset_dir = (self.root_dir / entry.asset_dir).resolve()
        meta, _ = load_asset_metadata(asset_dir)
        file_path = (asset_dir / meta.file).resolve()
        if not file_path.exists():
            raise AssetNotFoundError(
                f"Asset '{asset_id}' primary file does not exist: {file_path}"
            )
        return meta, file_path
