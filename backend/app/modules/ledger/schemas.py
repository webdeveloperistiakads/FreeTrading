"""Pydantic request and response models for ledger.

Phase: 6
"""

from pydantic import BaseModel, ConfigDict


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
