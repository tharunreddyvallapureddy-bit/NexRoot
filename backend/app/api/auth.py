import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from firebase_admin import firestore as fb_firestore

from app.core.auth import AuthContext, OrgContext, get_current_user, get_org_context
from app.core.config import settings
from app.core.firebase import get_firestore, record_firestore_op
from app.schemas.auth import (
    OrganizationOut,
    OrganizationRegisterRequest,
    SessionResponse,
    WorkspaceSummary,
)

router = APIRouter(tags=["Auth & Organizations"])


def _ts_to_str(val) -> str | None:
    if val is None:
        return None
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val)


@router.post("/auth/session", response_model=SessionResponse)
def sync_auth_session(user: AuthContext = Depends(get_current_user)) -> SessionResponse:
    """Verify Firebase ID token, upsert user profile, and return authorized workspaces."""
    db = get_firestore()
    user_ref = db.collection("users").document(user.uid)
    user_snap = user_ref.get()
    record_firestore_op("reads", 1)

    preferred_org_id = None
    full_name = user.full_name
    if user_snap.exists:
        u_data = user_snap.to_dict() or {}
        preferred_org_id = u_data.get("preferredOrganizationId")
        full_name = u_data.get("fullName") or full_name
        user_ref.update({"lastLoginAt": fb_firestore.SERVER_TIMESTAMP})
        record_firestore_op("writes", 1)
    else:
        user_ref.set(
            {
                "uid": user.uid,
                "fullName": full_name,
                "email": user.email,
                "createdAt": fb_firestore.SERVER_TIMESTAMP,
                "lastLoginAt": fb_firestore.SERVER_TIMESTAMP,
                "preferredOrganizationId": None,
            }
        )
        record_firestore_op("writes", 1)

    # Read authorized organization IDs from user profile (index-free), with collection_group fallback
    org_ids: List[str] = []
    if user_snap.exists:
        u_data = user_snap.to_dict() or {}
        org_ids = list(u_data.get("organizationIds") or [])
        if preferred_org_id and preferred_org_id not in org_ids:
            org_ids.append(preferred_org_id)

    workspaces: List[WorkspaceSummary] = []
    seen_orgs = set()

    for oid in org_ids[:25]:
        org_ref = db.collection("organizations").document(oid)
        m_snap = org_ref.collection("members").document(user.uid).get()
        record_firestore_op("reads", 1)
        if not m_snap.exists:
            continue
        m_data = m_snap.to_dict() or {}
        if m_data.get("status") != "active":
            continue
        org_snap = org_ref.get()
        record_firestore_op("reads", 1)
        if not org_snap.exists:
            continue
        o_data = org_snap.to_dict() or {}
        seen_orgs.add(oid)
        workspaces.append(
            WorkspaceSummary(
                organization_id=o_data.get("organizationId", oid),
                organization_name=o_data.get("organizationName", oid),
                workspace_slug=o_data.get("workspaceSlug", oid.lower()),
                industry=o_data.get("industry", "Technology"),
                plan=o_data.get("plan"),
                subscription_status=o_data.get("subscriptionStatus", "active"),
                is_demo_org=(
                    settings.mode == "demo"
                    or bool(o_data.get("isHackathonDemo", False))
                    or oid in {"ORG-1001", "ORG-1002", "ORG-1003"}
                ),
                role=m_data.get("role", "viewer"),
                assigned_service_ids=list(m_data.get("assignedServiceIds") or []),
                status=o_data.get("status", "active"),
            )
        )

    if not workspaces:
        # Index-free fallback 1: organizations owned by this user (single-field index, always enabled)
        discovered_org_ids: List[str] = []
        try:
            owned_docs = (
                db.collection("organizations")
                .where("ownerUid", "==", user.uid)
                .limit(25)
                .stream()
            )
            for org_doc in owned_docs:
                record_firestore_op("reads", 1)
                oid = org_doc.id
                if oid in seen_orgs:
                    continue
                o_data = org_doc.to_dict() or {}
                m_snap = org_doc.reference.collection("members").document(user.uid).get()
                record_firestore_op("reads", 1)
                if m_snap.exists:
                    m_data = m_snap.to_dict() or {}
                    if m_data.get("status") != "active":
                        continue
                    role = m_data.get("role", "admin")
                    assigned = list(m_data.get("assignedServiceIds") or [])
                else:
                    # Owner exists on org document; ensure active admin membership
                    role = "admin"
                    assigned = []
                    org_doc.reference.collection("members").document(user.uid).set(
                        {
                            "uid": user.uid,
                            "email": user.email,
                            "fullName": full_name,
                            "role": "admin",
                            "assignedServiceIds": [],
                            "status": "active",
                            "joinedAt": fb_firestore.SERVER_TIMESTAMP,
                            "invitedBy": user.uid,
                            "updatedAt": fb_firestore.SERVER_TIMESTAMP,
                        }
                    )
                    record_firestore_op("writes", 1)
                seen_orgs.add(oid)
                discovered_org_ids.append(oid)
                workspaces.append(
                    WorkspaceSummary(
                        organization_id=o_data.get("organizationId", oid),
                        organization_name=o_data.get("organizationName", oid),
                        workspace_slug=o_data.get("workspaceSlug", oid.lower()),
                        industry=o_data.get("industry", "Technology"),
                        plan=o_data.get("plan"),
                        subscription_status=o_data.get("subscriptionStatus", "active"),
                        is_demo_org=(
                            settings.mode == "demo"
                            or bool(o_data.get("isHackathonDemo", False))
                            or oid in {"ORG-1001", "ORG-1002", "ORG-1003"}
                        ),
                        role=role,
                        assigned_service_ids=assigned,
                        status=o_data.get("status", "active"),
                    )
                )
        except Exception:
            pass

        # Index-free fallback 2: scan organizations for invited member doc (no composite index needed)
        if not workspaces:
            try:
                for org_doc in db.collection("organizations").limit(50).stream():
                    record_firestore_op("reads", 1)
                    oid = org_doc.id
                    if oid in seen_orgs:
                        continue
                    m_snap = org_doc.reference.collection("members").document(user.uid).get()
                    record_firestore_op("reads", 1)
                    if not m_snap.exists:
                        continue
                    m_data = m_snap.to_dict() or {}
                    if m_data.get("status") != "active":
                        continue
                    o_data = org_doc.to_dict() or {}
                    seen_orgs.add(oid)
                    discovered_org_ids.append(oid)
                    workspaces.append(
                        WorkspaceSummary(
                            organization_id=o_data.get("organizationId", oid),
                            organization_name=o_data.get("organizationName", oid),
                            workspace_slug=o_data.get("workspaceSlug", oid.lower()),
                            industry=o_data.get("industry", "Technology"),
                            plan=o_data.get("plan"),
                            subscription_status=o_data.get("subscriptionStatus", "active"),
                            is_demo_org=(
                                settings.mode == "demo"
                                or bool(o_data.get("isHackathonDemo", False))
                                or oid in {"ORG-1001", "ORG-1002", "ORG-1003"}
                            ),
                            role=m_data.get("role", "viewer"),
                            assigned_service_ids=list(m_data.get("assignedServiceIds") or []),
                            status=o_data.get("status", "active"),
                        )
                    )
            except Exception:
                pass

        # Backfill organizationIds onto user profile so future logins are instant
        if discovered_org_ids:
            try:
                user_ref.set(
                    {
                        "organizationIds": fb_firestore.ArrayUnion(discovered_org_ids),
                        "preferredOrganizationId": preferred_org_id or discovered_org_ids[0],
                    },
                    merge=True,
                )
                record_firestore_op("writes", 1)
                if not preferred_org_id:
                    preferred_org_id = discovered_org_ids[0]
            except Exception:
                pass

    return SessionResponse(
        uid=user.uid,
        email=user.email,
        full_name=full_name,
        email_verified=user.email_verified,
        mode=settings.mode,
        preferred_organization_id=preferred_org_id,
        workspaces=workspaces,
    )


@router.post("/organizations/register", response_model=OrganizationOut)
def register_organization(
    payload: OrganizationRegisterRequest,
    user: AuthContext = Depends(get_current_user),
) -> OrganizationOut:
    """Create a new organization workspace and assign the registering user as Admin."""
    if not payload.accepted_terms:
        raise HTTPException(status_code=400, detail="You must accept the terms to create a workspace.")

    if settings.mode == "live" and not user.email_verified:
        raise HTTPException(
            status_code=403,
            detail="Email verification is required in live mode before activating organization ownership.",
        )

    db = get_firestore()

    # Check unique workspace slug (prevents duplicates on retry)
    existing_slug = list(
        db.collection("organizations")
        .where("workspaceSlug", "==", payload.workspace_slug)
        .limit(1)
        .stream()
    )
    record_firestore_op("reads", 1)
    if existing_slug:
        existing_data = existing_slug[0].to_dict() or {}
        if existing_data.get("ownerUid") == user.uid:
            # Idempotent retry by same owner
            return OrganizationOut(
                organization_id=existing_data["organizationId"],
                organization_name=existing_data["organizationName"],
                workspace_slug=existing_data["workspaceSlug"],
                industry=existing_data["industry"],
                company_size=existing_data["companySize"],
                country=existing_data["country"],
                owner_uid=existing_data["ownerUid"],
                plan=existing_data["plan"],
                status=existing_data["status"],
                onboarding_completed=bool(existing_data.get("onboardingCompleted", False)),
            )
        raise HTTPException(
            status_code=409,
            detail=f"Workspace slug '{payload.workspace_slug}' is already taken.",
        )

    org_id = f"ORG-{uuid.uuid4().hex[:6].upper()}"
    now_iso = datetime.now(timezone.utc).isoformat()

    batch = db.batch()
    org_ref = db.collection("organizations").document(org_id)
    batch.set(
        org_ref,
        {
            "organizationId": org_id,
            "organizationName": payload.organization_name,
            "workspaceName": payload.workspace_name,
            "workspaceSlug": payload.workspace_slug,
            "industry": payload.industry,
            "companySize": payload.company_size,
            "country": payload.country,
            "estimatedMicroservices": payload.estimated_microservices,
            "ownerUid": user.uid,
            "plan": None,
            "subscriptionStatus": "pending_plan",
            "status": "active",
            "onboardingCompleted": False,
            "createdAt": fb_firestore.SERVER_TIMESTAMP,
            "updatedAt": fb_firestore.SERVER_TIMESTAMP,
        },
    )

    member_ref = org_ref.collection("members").document(user.uid)
    batch.set(
        member_ref,
        {
            "uid": user.uid,
            "email": user.email,
            "fullName": payload.full_name,
            "jobTitle": payload.job_title,
            "role": "admin",
            "assignedServiceIds": [],
            "status": "active",
            "joinedAt": fb_firestore.SERVER_TIMESTAMP,
            "invitedBy": user.uid,
            "updatedAt": fb_firestore.SERVER_TIMESTAMP,
        },
    )

    user_ref = db.collection("users").document(user.uid)
    batch.set(
        user_ref,
        {
            "uid": user.uid,
            "fullName": payload.full_name,
            "email": user.email,
            "preferredOrganizationId": org_id,
            "organizationIds": fb_firestore.ArrayUnion([org_id]),
            "lastLoginAt": fb_firestore.SERVER_TIMESTAMP,
        },
        merge=True,
    )

    audit_ref = org_ref.collection("auditLogs").document()
    batch.set(
        audit_ref,
        {
            "actorUid": user.uid,
            "actorEmail": user.email,
            "action": "organization.created",
            "resourceType": "organization",
            "resourceId": org_id,
            "timestamp": fb_firestore.SERVER_TIMESTAMP,
            "result": "success",
        },
    )
    batch.commit()
    record_firestore_op("writes", 4)

    return OrganizationOut(
        organization_id=org_id,
        organization_name=payload.organization_name,
        workspace_slug=payload.workspace_slug,
        industry=payload.industry,
        company_size=payload.company_size,
        country=payload.country,
        owner_uid=user.uid,
        plan="None",
        status="active",
        onboarding_completed=False,
        created_at=now_iso,
        updated_at=now_iso,
    )


@router.get("/organizations/current", response_model=OrganizationOut)
def get_current_organization(ctx: OrgContext = Depends(get_org_context)) -> OrganizationOut:
    """Return active organization metadata after validating user membership."""
    db = get_firestore()
    snap = db.collection("organizations").document(ctx.organization_id).get()
    record_firestore_op("reads", 1)
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Organization not found.")
    d = snap.to_dict() or {}
    return OrganizationOut(
        organization_id=d["organizationId"],
        organization_name=d["organizationName"],
        workspace_slug=d["workspaceSlug"],
        industry=d.get("industry", ""),
        company_size=d.get("companySize", ""),
        country=d.get("country", ""),
        owner_uid=d["ownerUid"],
        plan=d.get("plan", "Starter"),
        status=d.get("status", "active"),
        onboarding_completed=bool(d.get("onboardingCompleted", False)),
        created_at=_ts_to_str(d.get("createdAt")),
        updated_at=_ts_to_str(d.get("updatedAt")),
    )


@router.post("/organizations/onboarding/complete")
def complete_onboarding(ctx: OrgContext = Depends(get_org_context)) -> dict:
    db = get_firestore()
    db.collection("organizations").document(ctx.organization_id).update(
        {"onboardingCompleted": True, "updatedAt": fb_firestore.SERVER_TIMESTAMP}
    )
    record_firestore_op("writes", 1)
    return {"status": "completed", "organization_id": ctx.organization_id}
