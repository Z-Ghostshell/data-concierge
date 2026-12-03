"""Base class for all pipeline nodes."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

from data_concierge_app.engine.context import RunContext


class BaseNode(ABC):
    """Abstract base for pipeline processing nodes.

    Subclasses must set `node_type` as a class variable and implement `execute`.
    Registration happens automatically via __init_subclass__.
    """

    node_type: ClassVar[str]
    params: dict[str, Any] = {}

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        if hasattr(cls, "node_type") and cls.node_type:
            from data_concierge_app.engine.registry import get_registry

            get_registry().register(cls.node_type, cls)

    @abstractmethod
    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        """Execute the node.

        Args:
            ctx: Run context with pipeline params and run metadata.
            inputs: Dict of input data keyed by input port name, from upstream edges.

        Returns:
            Dict of output data keyed by output port name.
        """
        ...

    def validate_params(self, params: dict[str, Any]) -> list[str]:
        """Validate node params at pipeline save time. Returns list of errors."""
        return []
