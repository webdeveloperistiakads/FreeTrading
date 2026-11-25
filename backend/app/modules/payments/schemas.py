"""Pydantic request and response models for payments.

Phase: 4
"""

from pydantic import BaseModel, ConfigDict


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
