"""Node type registry: discover and register node implementations."""

from __future__ import annotations

import importlib
import inspect
import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)

_registry: NodeRegistry | None = None


def _node_docstring(cls: type[BaseNode]) -> str:
    own_doc = cls.__dict__.get("__doc__")
    if own_doc:
        return inspect.cleandoc(own_doc)
    module = importlib.import_module(cls.__module__)
    return (inspect.getdoc(module) or "").strip()


class NodeRegistry:
    def __init__(self) -> None:
        self._types: dict[str, type[BaseNode]] = {}

    def register(self, node_type: str, cls: type[BaseNode]) -> None:
        if node_type in self._types:
            existing = self._types[node_type]
            if existing is not cls:
                logger.warning("Overriding node type %s: %s -> %s", node_type, existing, cls)
        self._types[node_type] = cls
        logger.debug("Registered node type: %s -> %s", node_type, cls.__name__)

    def get(self, node_type: str) -> type[BaseNode] | None:
        return self._types.get(node_type)

    def list_types(self) -> list[dict[str, Any]]:
        result = []
        for type_name, cls in sorted(self._types.items()):
            result.append(
                {
                    "type": type_name,
                    "class": cls.__name__,
                    "module": cls.__module__,
                    "doc": _node_docstring(cls),
                }
            )
        return result

    def ensure_loaded(self) -> None:
        """Import the nodes package to trigger auto-registration."""
        import data_concierge_app.nodes  # noqa: F401


def get_registry() -> NodeRegistry:
    global _registry
    if _registry is None:
        _registry = NodeRegistry()
    return _registry
