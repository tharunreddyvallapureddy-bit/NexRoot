import json
import os
import threading
from pathlib import Path
from typing import Any, Dict, Optional

import firebase_admin
from firebase_admin import auth as fb_auth
from firebase_admin import credentials, firestore
from google.auth.credentials import AnonymousCredentials
from google.cloud import firestore as gcloud_firestore

from app.core.config import settings

_init_lock = threading.Lock()
_initialized = False
_firestore_client = None

# Estimated Firestore operation counter for Spark free-tier monitoring
_quota_lock = threading.Lock()
_quota_stats = {"reads": 0, "writes": 0, "deletes": 0}


def record_firestore_op(op_type: str, count: int = 1) -> None:
    """Track estimated Firestore operations to stay well within Spark free-tier limits."""
    with _quota_lock:
        if op_type in _quota_stats:
            _quota_stats[op_type] += count


def get_firestore_quota_stats() -> Dict[str, int]:
    with _quota_lock:
        return dict(_quota_stats)


def init_firebase_admin() -> None:
    """Initialize Firebase Admin SDK strictly according to NEXROOT_MODE (demo vs live).

    - Never silently switches between demo and live modes.
    - Fails clearly if required configuration is missing in live mode.
    """
    global _initialized, _firestore_client
    with _init_lock:
        if _initialized:
            return

        if settings.mode == "demo":
            if settings.firebase_project_id != "demo-nexroot":
                raise RuntimeError(
                    f"Demo mode requires NEXROOT_FIREBASE_PROJECT_ID='demo-nexroot', got '{settings.firebase_project_id}'."
                )
            os.environ["FIREBASE_AUTH_EMULATOR_HOST"] = settings.firebase_auth_emulator_host
            os.environ["FIRESTORE_EMULATOR_HOST"] = settings.firestore_emulator_host
            os.environ["GCLOUD_PROJECT"] = "demo-nexroot"

            if not firebase_admin._apps:
                firebase_admin.initialize_app(options={"projectId": "demo-nexroot"})
            _firestore_client = gcloud_firestore.Client(
                project="demo-nexroot",
                credentials=AnonymousCredentials(),
            )
        else:
            # Live Firebase Spark mode: clear any emulator env vars so emulator tokens are rejected
            os.environ.pop("FIREBASE_AUTH_EMULATOR_HOST", None)
            os.environ.pop("FIRESTORE_EMULATOR_HOST", None)

            if not settings.firebase_project_id or settings.firebase_project_id == "demo-nexroot":
                raise RuntimeError(
                    "Live mode requires a real NEXROOT_FIREBASE_PROJECT_ID (cannot be 'demo-nexroot')."
                )
            cred_json = os.getenv("NEXROOT_FIREBASE_CREDENTIALS_JSON", "").strip()
            cred_path = settings.firebase_credentials_path
            if cred_json:
                cred = credentials.Certificate(json.loads(cred_json))
            elif cred_path and Path(cred_path).exists():
                cred = credentials.Certificate(cred_path)
            else:
                raise RuntimeError(
                    "Live mode requires NEXROOT_FIREBASE_CREDENTIALS_JSON or NEXROOT_FIREBASE_CREDENTIALS_PATH pointing to a valid Firebase service account JSON."
                )

            if not firebase_admin._apps:
                firebase_admin.initialize_app(cred, options={"projectId": settings.firebase_project_id})
            _firestore_client = firestore.client()

        _initialized = True


def get_firestore():
    """Return initialized Firestore client."""
    if not _initialized:
        init_firebase_admin()
    return _firestore_client


def verify_firebase_id_token(id_token: str) -> Dict[str, Any]:
    """Verify a Firebase ID token via Admin SDK. Rejects emulator tokens in live mode."""
    if not _initialized:
        init_firebase_admin()

    decoded = fb_auth.verify_id_token(id_token, check_revoked=True)

    # In live mode, explicitly reject unsigned/emulator tokens or wrong project audience
    if settings.mode == "live":
        if decoded.get("aud") != settings.firebase_project_id:
            raise ValueError("Token audience does not match live Firebase project.")
        if not decoded.get("firebase", {}).get("sign_in_provider"):
            raise ValueError("Emulator or unsigned token rejected in live mode.")

    return decoded
