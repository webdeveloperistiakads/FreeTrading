"""Pydantic request and response models for locations.

Phase: 1
"""

import uuid

from pydantic import BaseModel, ConfigDict


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DivisionOut(ModuleSchema):
    id: uuid.UUID
    name_en: str
    name_bn: str


class DistrictOut(ModuleSchema):
    id: uuid.UUID
    division_id: uuid.UUID
    name_en: str
    name_bn: str
    is_inside_dhaka: bool


class UpazilaOut(ModuleSchema):
    id: uuid.UUID
    district_id: uuid.UUID
    name_en: str
    name_bn: str
    is_inside_dhaka: bool


class AreaOut(ModuleSchema):
    id: uuid.UUID
    upazila_id: uuid.UUID
    name: str
    slug: str
    is_inside_dhaka: bool
    sort_order: int


class ImportSummary(ModuleSchema):
    divisions: int
    districts: int
    upazilas: int
    inside_dhaka_districts: int
    inside_dhaka_upazilas: int
    areas: int = 0
