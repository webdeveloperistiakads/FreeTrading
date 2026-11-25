"""Pydantic request and response models for support.

Phase: 7
"""

from pydantic import BaseModel, ConfigDict


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
