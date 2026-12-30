import threading
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from fastapi import Depends, Header, HTTPException

from app.core.config import settings
from app.core.firebase import get_firestore, record_firestore_op, verify_firebase_id_token
from app.schemas.auth import RoleType


@dataclass
class AuthContext:
    uid: str
    email: str
    full_name: str
    email_verified: bool


@dataclass
class OrgContext:
    user: AuthContext
    organization_id: str
    organization_name: str
    role: RoleType
    assigned_service_ids: List[str]
    subscription_status: str = "active"
    is_demo_org: bool = False


ROLE_PERMISSIONS = {
    "admin": {
        "org:manage",
        "team:manage",
        "team:view",
        "integrations:manage",
        "integrations:view",
        "tokens:manage",
        "services:view_all",
        "traces:view_all",
        "incidents:manage",
        "incidents:view",
        "root_cause:view",
        "simulations:run",
        "audit_logs:view",
        "subscription:manage",
    },
    "engineer": {
        "integrations:manage",
        "integrations:view",
        "tokens:manage",
        "services:view_all",
        "traces:view_all",
        "incidents:manage",
        "incidents:view",
        "root_cause:view",
        "simulations:run",
        "team:view",
    },
    "developer": {
        "services:view_assigned",
        "traces:view_assigned",
        "incidents:view",
        "root_cause:view_assigned",
    },
    "viewer": {
        "services:view_summary",
        "incidents:view",
    },
}


def get_current_user(authorization: Optional[str] = Header(default=None)) -> AuthContext:
    """Verify Firebase ID token from Authorization: Bearer <token> header."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer authentication token.")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Empty authentication token.")
    try:
        decoded = verify_firebase_id_token(token)
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"Invalid or expired authentication token: {exc}") from exc

    return AuthContext(
        uid=decoded["uid"],
        email=str(decoded.get("email") or "").lower(),
        full_name=str(decoded.get("name") or decoded.get("email") or "User"),
        email_verified=bool(decoded.get("email_verified", False)),
    )


_ORG_CTX_CACHE_TTL_SEC = 30.0
_org_ctx_cache_lock = threading.Lock()
_org_ctx_cache: Dict[Tuple[str, str], Tuple[float, OrgContext]] = {}


def invalidate_org_context_cache(uid: Optional[str] = None, organization_id: Optional[str] = None) -> None:
    """Invalidate cached OrgContext entries on membership, role, or subscription changes."""
    with _org_ctx_cache_lock:
        if uid is None and organization_id is None:
            _org_ctx_cache.clear()
            return
        keys = [
            k
            for k in _org_ctx_cache
            if (uid is None or k[0] == uid) and (organization_id is None or k[1] == organization_id)
        ]
        for k in keys:
            _org_ctx_cache.pop(k, None)


def get_org_context(
    x_organization_id: Optional[str] = Header(default=None, alias="X-Organization-Id"),
    user: AuthContext = Depends(get_current_user),
) -> OrgContext:
    """Validate that the authenticated user is an active member of X-Organization-Id."""
    if not x_organization_id:
        raise HTTPException(status_code=400, detail="Missing X-Organization-Id header.")

    cache_key = (user.uid, x_organization_id)
    now = time.monotonic()
    with _org_ctx_cache_lock:
        cached = _org_ctx_cache.get(cache_key)
        if cached and cached[0] > now:
            cached_ctx = cached[1]
            return OrgContext(
                user=user,
                organization_id=cached_ctx.organization_id,
                organization_name=cached_ctx.organization_name,
                role=cached_ctx.role,
                assigned_service_ids=list(cached_ctx.assigned_service_ids),
                subscription_status=cached_ctx.subscription_status,
                is_demo_org=cached_ctx.is_demo_org,
            )

    db = get_firestore()
    member_ref = (
        db.collection("organizations")
        .document(x_organization_id)
        .collection("members")
        .document(user.uid)
    )
    member_snap = member_ref.get()
    record_firestore_op("reads", 1)

    if not member_snap.exists:
        raise HTTPException(
            status_code=403,
            detail="Access denied: you are not a member of this organization.",
        )

    member_data = member_snap.to_dict() or {}
    if member_data.get("status") != "active":
        raise HTTPException(
            status_code=403,
            detail="Access denied: your membership in this organization is not active.",
        )

    org_snap = db.collection("organizations").document(x_organization_id).get()
    record_firestore_op("reads", 1)
    org_data = org_snap.to_dict() or {}

    sub_status = "active" if settings.mode == "demo" else str(org_data.get("subscriptionStatus") or "active")
    is_demo = (
        settings.mode == "demo"
        or bool(org_data.get("isHackathonDemo", False))
        or x_organization_id in {"ORG-1001", "ORG-1002", "ORG-1003"}
    )
    ctx = OrgContext(
        user=user,
        organization_id=x_organization_id,
        organization_name=str(org_data.get("organizationName") or x_organization_id),
        role=member_data.get("role", "viewer"),
        assigned_service_ids=list(member_data.get("assignedServiceIds") or []),
        subscription_status=sub_status,
        is_demo_org=is_demo,
    )
    with _org_ctx_cache_lock:
        _org_ctx_cache[cache_key] = (now + _ORG_CTX_CACHE_TTL_SEC, ctx)
    return ctx


def require_active_subscription(ctx: OrgContext = Depends(get_org_context)) -> OrgContext:
    """In Demo Mode always allow; in Live Mode allow read-only overview/features."""
    return ctx


def require_permission(permission: str):
    """FastAPI dependency enforcing RBAC permission on the active organization."""
    def _checker(ctx: OrgContext = Depends(get_org_context)) -> OrgContext:
        allowed = ROLE_PERMISSIONS.get(ctx.role, set())
        if permission not in allowed:
            raise HTTPException(
                status_code=403,
                detail=f"Permission '{permission}' required; current role '{ctx.role}' is not authorized.",
            )
        return ctx

    return _checker
