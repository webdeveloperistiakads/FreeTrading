"""HTTP endpoints only for users: read request, call service, return schema.

Phase: 2
"""

from fastapi import APIRouter

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.
# No database code here.
