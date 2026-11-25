"""Pydantic request and response models for content.

Phase: 3
"""

from pydantic import BaseModel, ConfigDict


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
