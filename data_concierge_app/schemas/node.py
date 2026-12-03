from __future__ import annotations

from pydantic import BaseModel, Field


class NodeTypeInfo(BaseModel):
    type: str
    class_name: str = Field(alias="class", serialization_alias="class")
    module: str
    doc: str = ""

    model_config = {"populate_by_name": True}
