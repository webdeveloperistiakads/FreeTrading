"""HTTP endpoints only for ledger: read request, call service, return schema.

Phase: 6
"""

from fastapi import APIRouter

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.
# No database code here.
