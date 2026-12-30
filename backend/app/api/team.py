import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from firebase_admin import firestore as fb_firestore
from pydantic import BaseModel, EmailStr, Field

from app.core.auth import (
    AuthContext,
    OrgContext,
    get_current_user,
    get_org_context,
    invalidate_org_context_cache,
    require_permission,
)
from app.core.firebase import get_firestore, record_firestore_op
from app.schemas.auth import RoleType

router = APIRouter(tags=["Team, RBAC, Audit & Subscription"])


def _hash_invite_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _ts_str(v) -> Optional[str]:
    if v is None:
        return None
    return v.isoformat() if hasattr(v, "isoformat") else str(v)


class InviteCreateRequest(BaseModel):
    email: EmailStr
    role: RoleType = "developer"
    assigned_service_ids: List[str] = Field(default_factory=list)


class InviteOut(BaseModel):
    invite_id: str
    email: str
    role: str
    assigned_service_ids: List[str] = Field(default_factory=list)
    status: str
    expires_at: str
    created_at: Optional[str] = None
    invite_url: Optional[str] = None


class MemberOut(BaseModel):
    uid: str
    email: str
    full_name: str
    role: RoleType
    assigned_service_ids: List[str] = Field(default_factory=list)
    status: str
    joined_at: Optional[str] = None
    updated_at: Optional[str] = None


class MemberUpdateRequest(BaseModel):
    role: Optional[RoleType] = None
    assigned_service_ids: Optional[List[str]] = None


class AcceptInviteRequest(BaseModel):
    organization_id: str
    token: str


class AuditLogOut(BaseModel):
    log_id: str
    actor_uid: str
    actor_email: Optional[str] = None
    action: str
    resource_type: str
    resource_id: str
    timestamp: Optional[str] = None
    result: str


def _write_audit(db, org_id: str, ctx: OrgContext, action: str, res_type: str, res_id: str, result: str = "success"):
    db.collection("organizations").document(org_id).collection("auditLogs").add(
        {
            "actorUid": ctx.user.uid,
            "actorEmail": ctx.user.email,
            "action": action,
            "resourceType": res_type,
            "resourceId": res_id,
            "timestamp": fb_firestore.SERVER_TIMESTAMP,
            "result": result,
        }
    )
    record_firestore_op("writes", 1)


@router.get("/team/members", response_model=List[MemberOut])
def list_members(ctx: OrgContext = Depends(require_permission("team:view"))) -> List[MemberOut]:
    db = get_firestore()
    docs = (
        db.collection("organizations")
        .document(ctx.organization_id)
        .collection("members")
        .limit(100)
        .stream()
    )
    out: List[MemberOut] = []
    for doc in docs:
        record_firestore_op("reads", 1)
        d = doc.to_dict() or {}
        out.append(
            MemberOut(
                uid=d.get("uid", doc.id),
                email=d.get("email", ""),
                full_name=d.get("fullName", ""),
                role=d.get("role", "viewer"),
                assigned_service_ids=list(d.get("assignedServiceIds") or []),
                status=d.get("status", "active"),
                joined_at=_ts_str(d.get("joinedAt")),
                updated_at=_ts_str(d.get("updatedAt")),
            )
        )
    return out


@router.get("/team/invitations", response_model=List[InviteOut])
def list_invitations(ctx: OrgContext = Depends(require_permission("team:manage"))) -> List[InviteOut]:
    db = get_firestore()
    docs = (
        db.collection("organizations")
        .document(ctx.organization_id)
        .collection("invitations")
        .limit(100)
        .stream()
    )
    now = datetime.now(timezone.utc)
    out: List[InviteOut] = []
    for doc in docs:
        record_firestore_op("reads", 1)
        d = doc.to_dict() or {}
        status = d.get("status", "pending")
        exp = d.get("expiresAt", "")
        if status == "pending" and exp:
            try:
                if datetime.fromisoformat(exp) < now:
                    status = "expired"
            except Exception:
                pass
        out.append(
            InviteOut(
                invite_id=doc.id,
                email=d.get("email", ""),
                role=d.get("role", "developer"),
                assigned_service_ids=list(d.get("assignedServiceIds") or []),
                status=status,
                expires_at=exp,
                created_at=_ts_str(d.get("createdAt")),
            )
        )
    return out


@router.post("/team/invitations", response_model=InviteOut)
def create_invitation(
    payload: InviteCreateRequest,
    request: Request,
    ctx: OrgContext = Depends(require_permission("team:manage")),
) -> InviteOut:
    """Create a 48-hour one-time invitation storing only SHA-256 tokenHash in Firestore."""
    db = get_firestore()
    raw_token = secrets.token_urlsafe(24)
    token_hash = _hash_invite_token(raw_token)
    invite_id = f"INV-{uuid.uuid4().hex[:8].upper()}"
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=48)).isoformat()

    db.collection("organizations").document(ctx.organization_id).collection("invitations").document(invite_id).set(
        {
            "email": payload.email.lower(),
            "role": payload.role,
            "assignedServiceIds": payload.assigned_service_ids,
            "tokenHash": token_hash,
            "expiresAt": expires_at,
            "status": "pending",
            "createdBy": ctx.user.uid,
            "createdAt": fb_firestore.SERVER_TIMESTAMP,
            "acceptedAt": None,
        }
    )
    record_firestore_op("writes", 1)
    _write_audit(db, ctx.organization_id, ctx, "member.invited", "invitation", invite_id)

    origin = request.headers.get("origin") or "http://localhost:5173"
    invite_url = f"{origin.rstrip('/')}/accept-invite?org={ctx.organization_id}&token={raw_token}"

    return InviteOut(
        invite_id=invite_id,
        email=payload.email.lower(),
        role=payload.role,
        assigned_service_ids=payload.assigned_service_ids,
        status="pending",
        expires_at=expires_at,
        invite_url=invite_url,
    )


@router.post("/team/invitations/{invite_id}/revoke")
def revoke_invitation(
    invite_id: str,
    ctx: OrgContext = Depends(require_permission("team:manage")),
) -> dict:
    db = get_firestore()
    ref = db.collection("organizations").document(ctx.organization_id).collection("invitations").document(invite_id)
    snap = ref.get()
    record_firestore_op("reads", 1)
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Invitation not found.")
    ref.update({"status": "revoked"})
    record_firestore_op("writes", 1)
    _write_audit(db, ctx.organization_id, ctx, "invitation.revoked", "invitation", invite_id)
    return {"status": "revoked", "invite_id": invite_id}


@router.post("/team/accept-invite")
def accept_invitation(
    payload: AcceptInviteRequest,
    user: AuthContext = Depends(get_current_user),
) -> dict:
    """Verify invited email matches authenticated user and atomically consume invitation."""
    db = get_firestore()
    token_hash = _hash_invite_token(payload.token)
    inv_col = db.collection("organizations").document(payload.organization_id).collection("invitations")
    matches = list(inv_col.where("tokenHash", "==", token_hash).limit(1).stream())
    record_firestore_op("reads", 1)
    if not matches:
        raise HTTPException(status_code=404, detail="Invalid invitation token.")

    inv_doc = matches[0]
    inv = inv_doc.to_dict() or {}
    if inv.get("status") != "pending":
        raise HTTPException(status_code=400, detail=f"Invitation is already {inv.get('status')}.")

    exp = inv.get("expiresAt", "")
    if exp and datetime.fromisoformat(exp) < datetime.now(timezone.utc):
        inv_doc.reference.update({"status": "expired"})
        record_firestore_op("writes", 1)
        raise HTTPException(status_code=400, detail="Invitation has expired.")

    if inv.get("email", "").lower() != user.email.lower():
        raise HTTPException(
            status_code=403,
            detail="Invitation email does not match your authenticated email address.",
        )

    org_ref = db.collection("organizations").document(payload.organization_id)
    batch = db.batch()
    batch.set(
        org_ref.collection("members").document(user.uid),
        {
            "uid": user.uid,
            "email": user.email,
            "fullName": user.full_name,
            "role": inv.get("role", "developer"),
            "assignedServiceIds": list(inv.get("assignedServiceIds") or []),
            "status": "active",
            "joinedAt": fb_firestore.SERVER_TIMESTAMP,
            "invitedBy": inv.get("createdBy"),
            "updatedAt": fb_firestore.SERVER_TIMESTAMP,
        },
    )
    batch.update(
        inv_doc.reference,
        {"status": "accepted", "acceptedAt": fb_firestore.SERVER_TIMESTAMP},
    )
    batch.set(
        db.collection("users").document(user.uid),
        {
            "preferredOrganizationId": payload.organization_id,
            "organizationIds": fb_firestore.ArrayUnion([payload.organization_id]),
        },
        merge=True,
    )
    batch.set(
        org_ref.collection("auditLogs").document(),
        {
            "actorUid": user.uid,
            "actorEmail": user.email,
            "action": "invitation.accepted",
            "resourceType": "member",
            "resourceId": user.uid,
            "timestamp": fb_firestore.SERVER_TIMESTAMP,
            "result": "success",
        },
    )
    batch.commit()
    record_firestore_op("writes", 4)
    return {"status": "accepted", "organization_id": payload.organization_id, "role": inv.get("role")}


@router.patch("/team/members/{target_uid}", response_model=MemberOut)
def update_member(
    target_uid: str,
    payload: MemberUpdateRequest,
    ctx: OrgContext = Depends(require_permission("team:manage")),
) -> MemberOut:
    """Update member role or assigned services. Prevents self-promotion and last-admin demotion."""
    if target_uid == ctx.user.uid and payload.role is not None and payload.role != ctx.role:
        raise HTTPException(status_code=403, detail="Self-promotion or self-role modification is prohibited.")

    db = get_firestore()
    members_col = db.collection("organizations").document(ctx.organization_id).collection("members")
    target_ref = members_col.document(target_uid)
    target_snap = target_ref.get()
    record_firestore_op("reads", 1)
    if not target_snap.exists:
        raise HTTPException(status_code=404, detail="Member not found.")

    current_data = target_snap.to_dict() or {}
    if current_data.get("role") == "admin" and payload.role and payload.role != "admin":
        admins = list(members_col.where("role", "==", "admin").where("status", "==", "active").limit(5).stream())
        record_firestore_op("reads", len(admins))
        if len(admins) <= 1:
            raise HTTPException(status_code=400, detail="Cannot demote the last organization admin.")

    updates: dict = {"updatedAt": fb_firestore.SERVER_TIMESTAMP}
    if payload.role is not None:
        updates["role"] = payload.role
    if payload.assigned_service_ids is not None:
        updates["assignedServiceIds"] = payload.assigned_service_ids

    target_ref.update(updates)
    record_firestore_op("writes", 1)
    _write_audit(db, ctx.organization_id, ctx, "member.updated", "member", target_uid)

    invalidate_org_context_cache(target_uid, ctx.organization_id)
    updated = (target_ref.get().to_dict() or {})
    record_firestore_op("reads", 1)
    return MemberOut(
        uid=target_uid,
        email=updated.get("email", ""),
        full_name=updated.get("fullName", ""),
        role=updated.get("role", "viewer"),
        assigned_service_ids=list(updated.get("assignedServiceIds") or []),
        status=updated.get("status", "active"),
        joined_at=_ts_str(updated.get("joinedAt")),
        updated_at=_ts_str(updated.get("updatedAt")),
    )


@router.delete("/team/members/{target_uid}")
def remove_member(
    target_uid: str,
    ctx: OrgContext = Depends(require_permission("team:manage")),
) -> dict:
    """Remove a member from the organization while protecting the last admin."""
    db = get_firestore()
    members_col = db.collection("organizations").document(ctx.organization_id).collection("members")
    target_ref = members_col.document(target_uid)
    target_snap = target_ref.get()
    record_firestore_op("reads", 1)
    if not target_snap.exists:
        raise HTTPException(status_code=404, detail="Member not found.")

    if (target_snap.to_dict() or {}).get("role") == "admin":
        admins = list(members_col.where("role", "==", "admin").where("status", "==", "active").limit(5).stream())
        record_firestore_op("reads", len(admins))
        if len(admins) <= 1:
            raise HTTPException(status_code=400, detail="Cannot remove the last organization admin.")

    target_ref.delete()
    record_firestore_op("deletes", 1)
    invalidate_org_context_cache(target_uid, ctx.organization_id)
    _write_audit(db, ctx.organization_id, ctx, "member.removed", "member", target_uid)
    return {"status": "removed", "uid": target_uid}


@router.get("/audit-logs", response_model=List[AuditLogOut])
def get_audit_logs(
    limit: int = 50,
    ctx: OrgContext = Depends(require_permission("audit_logs:view")),
) -> List[AuditLogOut]:
    db = get_firestore()
    docs = (
        db.collection("organizations")
        .document(ctx.organization_id)
        .collection("auditLogs")
        .order_by("timestamp", direction=fb_firestore.Query.DESCENDING)
        .limit(min(limit, 100))
        .stream()
    )
    out: List[AuditLogOut] = []
    for doc in docs:
        record_firestore_op("reads", 1)
        d = doc.to_dict() or {}
        out.append(
            AuditLogOut(
                log_id=doc.id,
                actor_uid=d.get("actorUid", ""),
                actor_email=d.get("actorEmail"),
                action=d.get("action", ""),
                resource_type=d.get("resourceType", ""),
                resource_id=d.get("resourceId", ""),
                timestamp=_ts_str(d.get("timestamp")),
                result=d.get("result", "success"),
            )
        )
    return out


@router.get("/subscription")
def get_subscription(ctx: OrgContext = Depends(require_permission("subscription:manage"))) -> dict:
    db = get_firestore()
    org_snap = db.collection("organizations").document(ctx.organization_id).get()
    record_firestore_op("reads", 1)
    org = org_snap.to_dict() or {}
    member_count = len(
        list(db.collection("organizations").document(ctx.organization_id).collection("members").limit(100).stream())
    )
    return {
        "organization_id": ctx.organization_id,
        "current_plan": org.get("plan"),
        "subscription_status": org.get("subscriptionStatus", "active"),
        "active_members": member_count,
        "simulated_in_demo": True,
        "plans": [
            {"name": "Starter", "price": "₹2,999/month", "services": "Up to 10 services", "retention": "24h local"},
            {"name": "Professional", "price": "₹9,999/month", "services": "Up to 50 services", "retention": "7d local"},
            {"name": "Enterprise", "price": "₹29,999+/month", "services": "Unlimited services", "retention": "30d + RBAC"},
        ],
    }


class CheckoutRequest(BaseModel):
    plan: Literal["Starter", "Professional", "Enterprise"]
    payment_method: Literal["upi", "card", "netbanking"] = "upi"
    payer_name: str = Field(..., min_length=2, max_length=100)
    payment_reference: str = Field(..., min_length=3, max_length=100)


@router.post("/subscription/checkout")
def checkout_subscription_plan(
    payload: CheckoutRequest,
    ctx: OrgContext = Depends(require_permission("subscription:manage")),
) -> dict:
    """Process sandbox/UPI payment checkout and activate the selected organization plan."""
    price_map = {"Starter": 2999, "Professional": 9999, "Enterprise": 29999}
    tier_rank = {"Starter": 1, "Professional": 2, "Enterprise": 3}
    db = get_firestore()

    org_ref = db.collection("organizations").document(ctx.organization_id)
    org_snap = org_ref.get()
    record_firestore_op("reads", 1)
    org_data = org_snap.to_dict() or {}
    current_plan = org_data.get("plan")
    sub_status = org_data.get("subscriptionStatus")

    if sub_status == "active" and current_plan in tier_rank:
        if tier_rank[payload.plan] <= tier_rank[current_plan]:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot downgrade from {current_plan} to {payload.plan}. Only upgrades to higher plans are allowed.",
            )

    amount = price_map[payload.plan]
    txn_id = f"PAY-{uuid.uuid4().hex[:10].upper()}"
    org_ref.collection("payments").document(txn_id).set(
        {
            "transactionId": txn_id,
            "plan": payload.plan,
            "amountInr": amount,
            "paymentMethod": payload.payment_method,
            "payerName": payload.payer_name,
            "paymentReference": payload.payment_reference[-6:],
            "status": "paid_sandbox",
            "paidByUid": ctx.user.uid,
            "createdAt": fb_firestore.SERVER_TIMESTAMP,
        }
    )
    org_ref.update(
        {
            "plan": payload.plan,
            "subscriptionStatus": "active",
            "updatedAt": fb_firestore.SERVER_TIMESTAMP,
        }
    )
    record_firestore_op("writes", 2)
    _write_audit(db, ctx.organization_id, ctx, "subscription.paid", "payment", txn_id)
    return {
        "status": "paid",
        "transaction_id": txn_id,
        "plan": payload.plan,
        "amount_inr": amount,
        "subscription_status": "active",
    }


@router.post("/subscription/plan")
def update_subscription_plan(
    plan: Literal["Starter", "Professional", "Enterprise"],
    ctx: OrgContext = Depends(require_permission("subscription:manage")),
) -> dict:
    db = get_firestore()
    db.collection("organizations").document(ctx.organization_id).update(
        {
            "plan": plan,
            "subscriptionStatus": "active",
            "updatedAt": fb_firestore.SERVER_TIMESTAMP,
        }
    )
    record_firestore_op("writes", 1)
    _write_audit(db, ctx.organization_id, ctx, "subscription.purchased", "organization", ctx.organization_id)
    return {"status": "updated", "plan": plan, "subscription_status": "active", "simulated_in_demo": True}
