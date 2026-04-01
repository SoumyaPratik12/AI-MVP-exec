"""connectors/registry.py — Maps connector names to connector classes."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from connectors.base import BaseConnector

_REGISTRY: dict[str, type] = {}


def register(cls: type) -> type:
    _REGISTRY[cls.name] = cls
    return cls


def get(name: str, config: dict) -> "BaseConnector | None":
    cls = _REGISTRY.get(name)
    return cls(config) if cls else None


def available() -> list[str]:
    return list(_REGISTRY.keys())
