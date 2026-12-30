"""Idempotent demo seed script for NexRoot (Firebase Emulators ONLY)."""
import os
import secrets
import sys
import time
import uuid
from pathlib import Path

# Ensure backend/ is on sys.path
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from firebase_admin import auth as fb_auth
from firebase_admin import firestore as fb_firestore

from app.anomaly.detector import update_historical_baselines
from app.core.config import settings
from app.core.firebase import get_firestore, init_firebase_admin
from app.database.db import db_session
from app.database.init_db import init_db
from app.schemas.trace import SpanIn
from app.telemetry.otlp import hash_token
from app.telemetry.processor import ingest_spans
from app.telemetry.synthetic import seed_synthetic_traces


DEMO_ORGS = [
    {
        "organizationId": "ORG-1001",
        "organizationName": "ShopSphere",
        "workspaceSlug": "shopsphere",
        "industry": "E-commerce",
        "plan": "Enterprise",
        "companySize": "200+",
        "country": "India",
        "services": [
            "api-gateway",
            "auth-service",
            "order-service",
            "payment-service",
            "inventory-service",
            "notification-service",
            "database-service",
        ],
        "users": [
            ("ShopSphere Admin", "admin@shopsphere.test", "ShopAdmin@26", "admin", []),
            ("ShopSphere Engineer", "devops@shopsphere.test", "ShopDevOps@26", "engineer", []),
            ("ShopSphere Developer", "developer@shopsphere.test", "ShopDev@26", "developer", ["order-service", "payment-service"]),
            ("ShopSphere Viewer", "viewer@shopsphere.test", "ShopView@26", "viewer", []),
        ],
    },
    {
        "organizationId": "ORG-1002",
        "organizationName": "FinStack",
        "workspaceSlug": "finstack",
        "industry": "FinTech",
        "plan": "Professional",
        "companySize": "51-200",
        "country": "India",
        "services": [
            "banking-gateway",
            "transaction-service",
            "fraud-detection-service",
            "account-service",
            "ledger-service",
            "notification-service",
        ],
        "users": [
            ("FinStack Admin", "admin@finstack.test", "FinAdmin@26", "admin", []),
            ("FinStack Engineer", "devops@finstack.test", "FinDevOps@26", "engineer", []),
            ("FinStack Developer", "developer@finstack.test", "FinDev@26", "developer", ["transaction-service"]),
            ("FinStack Viewer", "viewer@finstack.test", "FinView@26", "viewer", []),
        ],
    },
    {
        "organizationId": "ORG-1003",
        "organizationName": "CloudCart",
        "workspaceSlug": "cloudcart",
        "industry": "Cloud Retail",
        "plan": "Starter",
        "companySize": "11-50",
        "country": "India",
        "services": [
            "storefront-service",
            "catalog-service",
            "checkout-service",
            "delivery-service",
        ],
        "users": [
            ("CloudCart Admin", "admin@cloudcart.test", "CartAdmin@26", "admin", []),
            ("CloudCart Engineer", "engineer@cloudcart.test", "CartEng@26", "engineer", []),
        ],
    },
]


def _guard_emulator_only() -> None:
    if settings.mode != "demo" or settings.firebase_project_id != "demo-nexroot":
        raise RuntimeError(
            "REFUSED: seed_demo.py only runs when NEXROOT_MODE=demo and NEXROOT_FIREBASE_PROJECT_ID=demo-nexroot."
        )
    if not settings.firebase_auth_emulator_host or not settings.firestore_emulator_host:
        raise RuntimeError(
            "REFUSED: Firebase Auth and Firestore emulator hosts must be configured."
        )


def seed_demo() -> None:
    _guard_emulator_only()
    init_firebase_admin()
    init_db()
    db = get_firestore()

    for org in DEMO_ORGS:
        org_id = org["organizationId"]
        owner_uid = None

        # Create/get emulator users
        user_records = []
        for idx, (full_name, email, password, role, assigned) in enumerate(org["users"]):
            try:
                user_rec = fb_auth.get_user_by_email(email)
            except fb_auth.UserNotFoundError:
                user_rec = fb_auth.create_user(
                    email=email,
                    password=password,
                    display_name=full_name,
                    email_verified=True,
                )
            if idx == 0:
                owner_uid = user_rec.uid
            user_records.append((user_rec, full_name, email, role, assigned))

            db.collection("users").document(user_rec.uid).set(
                {
                    "uid": user_rec.uid,
                    "fullName": full_name,
                    "email": email,
                    "preferredOrganizationId": org_id,
                    "organizationIds": fb_firestore.ArrayUnion([org_id]),
                    "createdAt": fb_firestore.SERVER_TIMESTAMP,
                    "lastLoginAt": fb_firestore.SERVER_TIMESTAMP,
                },
                merge=True,
            )

        org_ref = db.collection("organizations").document(org_id)
        org_ref.set(
            {
                "organizationId": org_id,
                "organizationName": org["organizationName"],
                "workspaceName": f"{org['organizationName']} Workspace",
                "workspaceSlug": org["workspaceSlug"],
                "industry": org["industry"],
                "companySize": org["companySize"],
                "country": org["country"],
                "ownerUid": owner_uid,
                "plan": org["plan"],
                "subscriptionStatus": "active",
                "status": "active",
                "onboardingCompleted": True,
                "createdAt": fb_firestore.SERVER_TIMESTAMP,
                "updatedAt": fb_firestore.SERVER_TIMESTAMP,
            },
            merge=True,
        )

        for user_rec, full_name, email, role, assigned in user_records:
            org_ref.collection("members").document(user_rec.uid).set(
                {
                    "uid": user_rec.uid,
                    "email": email,
                    "fullName": full_name,
                    "role": role,
                    "assignedServiceIds": assigned,
                    "status": "active",
                    "joinedAt": fb_firestore.SERVER_TIMESTAMP,
                    "invitedBy": owner_uid,
                    "updatedAt": fb_firestore.SERVER_TIMESTAMP,
                },
                merge=True,
            )

        for svc in org["services"]:
            org_ref.collection("services").document(svc).set(
                {
                    "serviceId": svc,
                    "serviceName": svc,
                    "environment": "production",
                    "description": f"{org['organizationName']} {svc}",
                    "createdAt": fb_firestore.SERVER_TIMESTAMP,
                },
                merge=True,
            )

        # Create dynamic local integration credentials if not present
        conn_id = f"conn-{org_id.lower()}"
        with db_session() as conn:
            existing = conn.execute(
                "SELECT 1 FROM connections WHERE connection_id = ?", (conn_id,)
            ).fetchone()
            if not existing:
                raw_token = f"nr_live_{secrets.token_urlsafe(24)}"
                conn.execute(
                    """
                    INSERT INTO connections (
                        connection_id, organization_id, connection_name, environment,
                        connection_method, language, framework, token_hash, token_prefix, status
                    ) VALUES (?, ?, ?, 'production', 'collector', 'python', 'fastapi', ?, ?, 'waiting_for_telemetry')
                    """,
                    (
                        conn_id,
                        org_id,
                        f"{org['organizationName']} OTel Collector",
                        hash_token(raw_token),
                        raw_token[:12] + "...",
                    ),
                )

        # Seed baseline demonstration traces & services if none exist for this org
        with db_session() as conn:
            svc_cnt = conn.execute(
                "SELECT COUNT(*) AS c FROM services WHERE organization_id = ?", (org_id,)
            ).fetchone()["c"]
        if svc_cnt == 0:
            if org_id == "ORG-1001":
                seed_synthetic_traces(count=12, include_error_trace=False, organization_id=org_id)
            else:
                _seed_org_custom_traces(org_id, org["services"], count=12)
            update_historical_baselines(organization_id=org_id)

    print("Demo organizations and verified emulator accounts seeded successfully.")


def _seed_org_custom_traces(org_id: str, services: list[str], count: int = 12) -> None:
    """Seed realistic connected traces across an organization's specific service list."""
    ms = 1_000_000
    now_ns = time.time_ns()
    spans: list[SpanIn] = []
    for i in range(count):
        t0 = now_ns - (count - i) * 1000 * ms
        tr_id = f"tr-{org_id.lower()}-{uuid.uuid4().hex[:8]}"
        root_id = f"sp-{uuid.uuid4().hex[:8]}"
        root_svc = services[0]
        total_ms = 90 + (i % 4) * 10
        spans.append(
            SpanIn(
                trace_id=tr_id,
                span_id=root_id,
                parent_span_id=None,
                service_name=root_svc,
                operation_name=f"GET /{root_svc}/health",
                start_time_ns=t0,
                end_time_ns=t0 + total_ms * ms,
                status="ok",
            )
        )
        parent_id = root_id
        offset = 10
        for idx, svc in enumerate(services[1:], start=1):
            sp_id = f"sp-{uuid.uuid4().hex[:8]}"
            dur = 25 + (idx * 5)
            spans.append(
                SpanIn(
                    trace_id=tr_id,
                    span_id=sp_id,
                    parent_span_id=parent_id if idx <= 2 else root_id,
                    service_name=svc,
                    operation_name=f"Process/{svc}",
                    start_time_ns=t0 + offset * ms,
                    end_time_ns=t0 + (offset + dur) * ms,
                    status="ok",
                )
            )
            if idx == 1:
                parent_id = sp_id
            offset += 12
    ingest_spans(spans, telemetry_source="synthetic", organization_id=org_id)


if __name__ == "__main__":
    seed_demo()
