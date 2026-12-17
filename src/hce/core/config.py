"""Runtime configuration for Hybrid Cinematic Engine."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]
LogFormat = Literal["text", "json"]
GpuBackend = Literal["auto", "d3d12", "vulkan"]

_VALID_LOG_LEVELS: frozenset[str] = frozenset({"DEBUG", "INFO", "WARNING", "ERROR"})
_VALID_LOG_FORMATS: frozenset[str] = frozenset({"text", "json"})
_VALID_GPU_BACKENDS: frozenset[str] = frozenset({"auto", "d3d12", "vulkan"})


@dataclass(frozen=True, slots=True)
class RuntimeConfig:
    """Immutable runtime settings loaded from environment or caller overrides."""

    log_level: LogLevel = "INFO"
    log_format: LogFormat = "text"
    gpu_backend: GpuBackend = "auto"
    ffmpeg_path: str | None = None

    @classmethod
    def from_env(cls) -> RuntimeConfig:
        """Load configuration from HCE_* environment variables with safe defaults."""
        raw_level = os.environ.get("HCE_LOG_LEVEL", "INFO").upper()
        log_level: LogLevel = raw_level if raw_level in _VALID_LOG_LEVELS else "INFO"  # type: ignore[assignment]

        raw_format = os.environ.get("HCE_LOG_FORMAT", "text").lower()
        log_format: LogFormat = raw_format if raw_format in _VALID_LOG_FORMATS else "text"  # type: ignore[assignment]

        raw_backend = os.environ.get("HCE_GPU_BACKEND", "auto").lower()
        gpu_backend: GpuBackend = (
            raw_backend if raw_backend in _VALID_GPU_BACKENDS else "auto"  # type: ignore[assignment]
        )

        ffmpeg_path = os.environ.get("HCE_FFMPEG_PATH") or None

        return cls(
            log_level=log_level,
            log_format=log_format,
            gpu_backend=gpu_backend,
            ffmpeg_path=ffmpeg_path,
        )
