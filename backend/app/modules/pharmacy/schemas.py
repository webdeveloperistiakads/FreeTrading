"""Pydantic request and response models for pharmacy.

Phase: 7
"""

from pydantic import BaseModel, ConfigDict


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
