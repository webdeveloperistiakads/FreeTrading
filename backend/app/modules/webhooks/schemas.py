"""Pydantic request and response models for webhooks.

Phase: 5
"""

from pydantic import BaseModel, ConfigDict


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
