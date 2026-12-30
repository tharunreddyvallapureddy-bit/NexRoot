import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional

import numpy as np
from sklearn.ensemble import IsolationForest

from app.core.config import settings
from app.database.db import db_session


@dataclass
class DetectedAnomaly:
    service_name: str
    anomaly_type: str  # local_processing, response_time, waiting_time, error_rate, isolation_forest
    detected_at: str
    observed_value: float
    baseline_value: float
    z_score: float
    severity: str  # warning, critical
    details: Dict


def _safe_z_score(
    observed: float,
    mean: float,
    std: float,
    rel_floor: float = 0.15,
    min_floor: float = 5.0,
) -> float:
    """Compute Z-score while safely handling zero or near-zero standard deviation."""
    effective_std = max(std, abs(mean) * rel_floor, min_floor)
    return (observed - mean) / effective_std


def update_historical_baselines(
    service_names: Optional[List[str]] = None,
    telemetry_source: Optional[str] = None,
    organization_id: str = "DEFAULT",
    window_size: int = 200,
    db_path: Optional[str] = None,
) -> Dict[str, Dict]:
    """Compute rolling average, std dev, median, p95, p99 from service_metrics and persist to historical_baselines."""
    updated: Dict[str, Dict] = {}

    with db_session(db_path) as conn:
        if service_names:
            targets = service_names
        else:
            rows = conn.execute(
                "SELECT name FROM services WHERE organization_id = ? ORDER BY name ASC",
                (organization_id,),
            ).fetchall()
            targets = [r["name"] for r in rows]

        for svc in targets:
            if telemetry_source:
                rows = conn.execute(
                    """
                    SELECT response_time_ms, local_processing_ms, waiting_time_ms, error_rate
                    FROM service_metrics
                    WHERE organization_id = ? AND service_name = ? AND telemetry_source = ?
                    ORDER BY timestamp DESC
                    LIMIT ?
                    """,
                    (organization_id, svc, telemetry_source, window_size),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT response_time_ms, local_processing_ms, waiting_time_ms, error_rate
                    FROM service_metrics
                    WHERE organization_id = ? AND service_name = ?
                    ORDER BY timestamp DESC
                    LIMIT ?
                    """,
                    (organization_id, svc, window_size),
                ).fetchall()

            if not rows:
                continue

            local_arr = np.array([float(r["local_processing_ms"]) for r in rows], dtype=float)
            resp_arr = np.array([float(r["response_time_ms"]) for r in rows], dtype=float)
            wait_arr = np.array([float(r["waiting_time_ms"]) for r in rows], dtype=float)
            err_arr = np.array([float(r["error_rate"]) for r in rows], dtype=float)

            stats = {
                "service_name": svc,
                "sample_count": len(rows),
                "mean_local_ms": round(float(np.mean(local_arr)), 3),
                "std_local_ms": round(float(np.std(local_arr)), 3),
                "median_local_ms": round(float(np.median(local_arr)), 3),
                "p95_local_ms": round(float(np.percentile(local_arr, 95)), 3),
                "p99_local_ms": round(float(np.percentile(local_arr, 99)), 3),
                "mean_response_ms": round(float(np.mean(resp_arr)), 3),
                "std_response_ms": round(float(np.std(resp_arr)), 3),
                "mean_waiting_ms": round(float(np.mean(wait_arr)), 3),
                "std_waiting_ms": round(float(np.std(wait_arr)), 3),
                "mean_error_rate": round(float(np.mean(err_arr)), 4),
                "std_error_rate": round(float(np.std(err_arr)), 4),
            }

            conn.execute(
                """
                INSERT INTO historical_baselines (
                    organization_id, service_name, sample_count, mean_local_ms, std_local_ms,
                    median_local_ms, p95_local_ms, p99_local_ms,
                    mean_response_ms, std_response_ms, mean_waiting_ms, std_waiting_ms,
                    mean_error_rate, std_error_rate, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                ON CONFLICT(organization_id, service_name) DO UPDATE SET
                    sample_count = excluded.sample_count,
                    mean_local_ms = excluded.mean_local_ms,
                    std_local_ms = excluded.std_local_ms,
                    median_local_ms = excluded.median_local_ms,
                    p95_local_ms = excluded.p95_local_ms,
                    p99_local_ms = excluded.p99_local_ms,
                    mean_response_ms = excluded.mean_response_ms,
                    std_response_ms = excluded.std_response_ms,
                    mean_waiting_ms = excluded.mean_waiting_ms,
                    std_waiting_ms = excluded.std_waiting_ms,
                    mean_error_rate = excluded.mean_error_rate,
                    std_error_rate = excluded.std_error_rate,
                    updated_at = datetime('now')
                """,
                (
                    organization_id,
                    stats["service_name"],
                    stats["sample_count"],
                    stats["mean_local_ms"],
                    stats["std_local_ms"],
                    stats["median_local_ms"],
                    stats["p95_local_ms"],
                    stats["p99_local_ms"],
                    stats["mean_response_ms"],
                    stats["std_response_ms"],
                    stats["mean_waiting_ms"],
                    stats["std_waiting_ms"],
                    stats["mean_error_rate"],
                    stats["std_error_rate"],
                ),
            )
            updated[svc] = stats

    return updated


def detect_anomalies(
    zscore_threshold: Optional[float] = None,
    min_samples: Optional[int] = None,
    telemetry_source: Optional[str] = None,
    incident_id: Optional[str] = None,
    organization_id: str = "DEFAULT",
    persist: bool = True,
    db_path: Optional[str] = None,
) -> List[DetectedAnomaly]:
    """Evaluate latest service metrics against historical baselines using Z-score & Isolation Forest."""
    threshold = zscore_threshold if zscore_threshold is not None else settings.zscore_threshold
    req_samples = min_samples if min_samples is not None else settings.min_baseline_samples
    anomalies: List[DetectedAnomaly] = []

    with db_session(db_path) as conn:
        baselines = {
            r["service_name"]: dict(r)
            for r in conn.execute(
                "SELECT * FROM historical_baselines WHERE organization_id = ?",
                (organization_id,),
            ).fetchall()
        }
        services = conn.execute(
            "SELECT * FROM services WHERE organization_id = ? ORDER BY name ASC",
            (organization_id,),
        ).fetchall()

        for svc_row in services:
            svc = svc_row["name"]
            base = baselines.get(svc)
            if not base or base["sample_count"] < req_samples:
                # Insufficient historical observations — do not fire unsupported anomaly alerts
                continue

            # Fetch most recent observations for this service
            if telemetry_source:
                recent_rows = conn.execute(
                    """
                    SELECT * FROM service_metrics
                    WHERE organization_id = ? AND service_name = ? AND telemetry_source = ?
                    ORDER BY id DESC LIMIT 20
                    """,
                    (organization_id, svc, telemetry_source),
                ).fetchall()
            else:
                recent_rows = conn.execute(
                    """
                    SELECT * FROM service_metrics
                    WHERE organization_id = ? AND service_name = ?
                    ORDER BY id DESC LIMIT 20
                    """,
                    (organization_id, svc),
                ).fetchall()

            if not recent_rows:
                continue

            latest = recent_rows[0]
            detected_at = latest["timestamp"] or datetime.now(timezone.utc).isoformat()
            svc_anomalies: List[DetectedAnomaly] = []

            # 1. Local processing latency anomaly
            z_local = _safe_z_score(
                float(latest["local_processing_ms"]),
                float(base["mean_local_ms"]),
                float(base["std_local_ms"]),
                rel_floor=0.15,
                min_floor=5.0,
            )
            if z_local >= threshold:
                sev = "critical" if z_local >= threshold * 1.6 else "warning"
                svc_anomalies.append(
                    DetectedAnomaly(
                        service_name=svc,
                        anomaly_type="local_processing",
                        detected_at=detected_at,
                        observed_value=round(float(latest["local_processing_ms"]), 3),
                        baseline_value=round(float(base["mean_local_ms"]), 3),
                        z_score=round(z_local, 3),
                        severity=sev,
                        details={"median_local_ms": base["median_local_ms"], "p95_local_ms": base["p95_local_ms"]},
                    )
                )

            # 2. Waiting time anomaly (downstream waiting propagation)
            z_wait = _safe_z_score(
                float(latest["waiting_time_ms"]),
                float(base["mean_waiting_ms"]),
                float(base["std_waiting_ms"]),
                rel_floor=0.15,
                min_floor=5.0,
            )
            if z_wait >= threshold:
                sev = "critical" if z_wait >= threshold * 1.6 else "warning"
                svc_anomalies.append(
                    DetectedAnomaly(
                        service_name=svc,
                        anomaly_type="waiting_time",
                        detected_at=detected_at,
                        observed_value=round(float(latest["waiting_time_ms"]), 3),
                        baseline_value=round(float(base["mean_waiting_ms"]), 3),
                        z_score=round(z_wait, 3),
                        severity=sev,
                        details={"mean_waiting_ms": base["mean_waiting_ms"]},
                    )
                )

            # 3. Error rate anomaly (separate from latency)
            z_err = _safe_z_score(
                float(latest["error_rate"]),
                float(base["mean_error_rate"]),
                float(base["std_error_rate"]),
                rel_floor=0.10,
                min_floor=0.02,
            )
            if z_err >= threshold and float(latest["error_rate"]) > 0.0:
                sev = "critical" if float(latest["error_rate"]) >= 0.25 or z_err >= threshold * 1.6 else "warning"
                svc_anomalies.append(
                    DetectedAnomaly(
                        service_name=svc,
                        anomaly_type="error_rate",
                        detected_at=detected_at,
                        observed_value=round(float(latest["error_rate"]), 4),
                        baseline_value=round(float(base["mean_error_rate"]), 4),
                        z_score=round(z_err, 3),
                        severity=sev,
                        details={"error_rate": float(latest["error_rate"])},
                    )
                )

            # 4. Isolation Forest multivariate check (when >= 15 samples available)
            if len(recent_rows) >= 15:
                hist_features = np.array(
                    [
                        [
                            float(r["local_processing_ms"]),
                            float(r["waiting_time_ms"]),
                            float(r["error_rate"]),
                        ]
                        for r in reversed(recent_rows[1:])
                    ],
                    dtype=float,
                )
                latest_feature = np.array(
                    [
                        [
                            float(latest["local_processing_ms"]),
                            float(latest["waiting_time_ms"]),
                            float(latest["error_rate"]),
                        ]
                    ],
                    dtype=float,
                )
                # Only run if there is variance in history
                if np.any(np.std(hist_features, axis=0) > 1e-6):
                    clf = IsolationForest(contamination=0.01, random_state=42)
                    clf.fit(hist_features)
                    pred = int(clf.predict(latest_feature)[0])
                    is_actually_elevated = (
                        float(latest["response_time_ms"]) > float(base["mean_response_ms"]) * 1.25
                        or float(latest["error_rate"]) > float(base["mean_error_rate"]) + 0.02
                    )
                    if pred == -1 and is_actually_elevated and not svc_anomalies:
                        score_val = float(-clf.decision_function(latest_feature)[0])
                        svc_anomalies.append(
                            DetectedAnomaly(
                                service_name=svc,
                                anomaly_type="isolation_forest",
                                detected_at=detected_at,
                                observed_value=round(float(latest["response_time_ms"]), 3),
                                baseline_value=round(float(base["mean_response_ms"]), 3),
                                z_score=round(max(threshold, score_val * 5.0), 3),
                                severity="warning",
                                details={"if_anomaly_score": round(score_val, 4)},
                            )
                        )

            # Update service health & anomaly status
            if svc_anomalies:
                worst = "critical" if any(a.severity == "critical" for a in svc_anomalies) else "degraded"
                anom_stat = "critical" if worst == "critical" else "warning"
            else:
                worst = "healthy"
                anom_stat = "normal"

            conn.execute(
                """
                UPDATE services
                SET health_status = ?, anomaly_status = ?, updated_at = datetime('now')
                WHERE organization_id = ? AND name = ?
                """,
                (worst, anom_stat, organization_id, svc),
            )

            if persist:
                for a in svc_anomalies:
                    conn.execute(
                        """
                        INSERT INTO anomalies (
                            organization_id, incident_id, service_name, anomaly_type, detected_at,
                            observed_value, baseline_value, z_score, severity,
                            details_json, telemetry_source
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            organization_id,
                            incident_id,
                            a.service_name,
                            a.anomaly_type,
                            a.detected_at,
                            a.observed_value,
                            a.baseline_value,
                            a.z_score,
                            a.severity,
                            json.dumps(a.details),
                            latest["telemetry_source"],
                        ),
                    )

            anomalies.extend(svc_anomalies)

    return anomalies
