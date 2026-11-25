"""HTTP endpoints only for admin: read request, call service, return schema.

Phase: 2 (ping), 6 (the rest)
"""

from fastapi import APIRouter

from app.api.deps import AdminUser

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.
# No database code here.


@router.get("/ping", summary="Check that I am an admin (more admin routes arrive in Phase 6)")
async def ping(user: AdminUser) -> dict[str, str]:
    return {"status": "ok", "role": "admin", "user_id": str(user.id)}
