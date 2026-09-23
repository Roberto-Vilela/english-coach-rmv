"""Admin gate for destructive endpoints (e.g. /api/shutdown).

When no admin token is configured (the local default), every request is
allowed. When `admin_token` is set, callers must send it as
`X-Admin-Token` (the frontend does this automatically via `VITE_ADMIN_TOKEN`).
"""

from fastapi import Header, HTTPException


async def require_admin(x_admin_token: str | None = Header(default=None)) -> None:
    from app.core.config import settings

    expected = (settings.admin_token or "").strip()
    if not expected:
        return
    if x_admin_token != expected:
        raise HTTPException(status_code=403, detail="Admin token required")
