"""HCE Asset Pipeline: versioned metadata, registry, 3D mesh import, sprite cutout & validation."""

from hce.assets.cutout import CutoutOptions, CutoutResult, process_sprite_cutout
from hce.assets.importer import (
    ImportedMeshInfo,
    import_mesh_asset,
    load_mesh_file,
    normalize_mesh,
    write_glb_mesh,
    write_obj_mesh,
)
from hce.assets.registry import (
    ASSET_METADATA_FILENAME,
    CATALOG_RELATIVE_PATH,
    DEFAULT_ASSET_SUBDIRS,
    AssetRegistry,
    init_asset_workspace,
    load_asset_metadata,
    save_asset_metadata,
)
from hce.assets.schema import (
    ASSET_SCHEMA_VERSION,
    AssetAlphaMode,
    AssetCatalog,
    AssetCatalogEntry,
    AssetIssue,
    AssetKind,
    AssetMetadata,
    AssetPivot,
    AssetSource,
    AssetValidationReport,
)
from hce.assets.validator import validate_asset

__all__ = [
    "ASSET_METADATA_FILENAME",
    "ASSET_SCHEMA_VERSION",
    "CATALOG_RELATIVE_PATH",
    "DEFAULT_ASSET_SUBDIRS",
    "AssetAlphaMode",
    "AssetCatalog",
    "AssetCatalogEntry",
    "AssetIssue",
    "AssetKind",
    "AssetMetadata",
    "AssetPivot",
    "AssetRegistry",
    "AssetSource",
    "AssetValidationReport",
    "CutoutOptions",
    "CutoutResult",
    "ImportedMeshInfo",
    "import_mesh_asset",
    "init_asset_workspace",
    "load_asset_metadata",
    "load_mesh_file",
    "normalize_mesh",
    "process_sprite_cutout",
    "save_asset_metadata",
    "validate_asset",
    "write_glb_mesh",
    "write_obj_mesh",
]
