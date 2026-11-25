"""HTTP endpoints only for engagement: read request, call service, return schema.

Phase: 7
"""

from fastapi import APIRouter

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.
# No database code here.
