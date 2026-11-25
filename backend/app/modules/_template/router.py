"""HTTP endpoints only for _template: read request, call service, return schema.

Phase: n/a
"""

from fastapi import APIRouter

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.
# No database code here.
