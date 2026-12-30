"""One-off hackathon evaluation seeder for Cloud Firebase (nexroot-f062f).
Run cleanup_live_hackathon_demo.py later to remove these demo organizations and accounts.
"""
import os
import secrets
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

os.environ["NEXROOT_MODE"] = "live"
os.environ["NEXROOT_FIREBASE_PROJECT_ID"] = "nexroot-f062f"
os.environ["NEXROOT_FIREBASE_CREDENTIALS_PATH"] = str(BACKEND_DIR / "firebase-service-account.json")

from firebase_admin import auth as fb_auth
from firebase_admin import firestore as fb_firestore

from app.anomaly.detector import update_historical_baselines
from app.core.firebase import get_firestore, init_firebase_admin
from app.database.db import db_session
from app.database.init_db import init_db
from app.telemetry.otlp import hash_token
from app.telemetry.synthetic import seed_synthetic_traces
from scripts.seed_demo import DEMO_ORGS, _seed_org_custom_traces


def main() -> None:
    init_firebase_admin()
    init_db()
    db = get_firestore()

    for org in DEMO_ORGS:
        org_id = org["organizationId"]
        owner_uid = None
        user_records = []

        for idx, (full_name, email, password, role, assigned) in enumerate(org["users"]):
            try:
                user_rec = fb_auth.get_user_by_email(email)
                fb_auth.update_user(user_rec.uid, email_verified=True, password=password, display_name=full_name)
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
                "isHackathonDemo": True,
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

            svc_cnt = conn.execute(
                "SELECT COUNT(*) AS c FROM services WHERE organization_id = ?", (org_id,)
            ).fetchone()["c"]
        if svc_cnt == 0:
            if org_id == "ORG-1001":
                seed_synthetic_traces(count=12, include_error_trace=False, organization_id=org_id)
            else:
                _seed_org_custom_traces(org_id, org["services"], count=12)
            update_historical_baselines(organization_id=org_id)

    print("Cloud Firebase hackathon demo accounts and organizations seeded successfully.")


if __name__ == "__main__":
    main()
