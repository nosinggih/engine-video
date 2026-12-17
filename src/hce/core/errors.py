"""Typed exception hierarchy for Hybrid Cinematic Engine."""

from __future__ import annotations

from typing import Any


class HCEError(Exception):
    """Base error for all Hybrid Cinematic Engine failures."""

    code: str = "HCE_ERROR"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        self.details: dict[str, Any] = details or {}

    def to_dict(self) -> dict[str, Any]:
        """Return a machine-readable representation suitable for CLI JSON responses."""
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }


class ConfigurationError(HCEError):
    """Invalid runtime or project configuration."""

    code = "CONFIGURATION_ERROR"


class SceneError(HCEError):
    """Base error for scene graph operations."""

    code = "SCENE_ERROR"


class ObjectNotFoundError(SceneError):
    """Requested scene object ID does not exist."""

    code = "OBJECT_NOT_FOUND"


class DuplicateObjectError(SceneError):
    """Attempted to add a scene object with an ID that already exists."""

    code = "DUPLICATE_OBJECT"


class CyclicHierarchyError(SceneError):
    """Parent-child hierarchy contains a cycle."""

    code = "CYCLIC_HIERARCHY"


class SceneValidationError(SceneError):
    """Scene specification failed schema or semantic validation."""

    code = "SCENE_VALIDATION_ERROR"


class SceneSerializationError(SceneError):
    """Failed to read or write a serialized scene specification."""

    code = "SCENE_SERIALIZATION_ERROR"


class GeometryError(HCEError):
    """Invalid geometry parameters or malformed mesh data."""

    code = "GEOMETRY_ERROR"


class GraphicsError(HCEError):
    """GPU adapter, device, shader, or offscreen resource failure."""

    code = "GRAPHICS_ERROR"


class RenderError(HCEError):
    """Scene rendering or preview generation failure."""

    code = "RENDER_ERROR"


class ExportError(HCEError):
    """Image sequence or video export pipeline failure."""

    code = "EXPORT_ERROR"


class AssetError(HCEError):
    """Base error for asset pipeline operations."""

    code = "ASSET_ERROR"


class AssetNotFoundError(AssetError):
    """Requested asset ID or file path could not be resolved."""

    code = "ASSET_NOT_FOUND"


class AssetValidationError(AssetError):
    """Asset metadata or payload failed structural or visual quality validation."""

    code = "ASSET_VALIDATION_ERROR"


class AssetImportError(AssetError):
    """Failed to parse or normalize an external 3D mesh or 2D sprite asset."""

    code = "ASSET_IMPORT_ERROR"
