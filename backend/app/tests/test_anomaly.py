from pathlib import Path
from app.anomaly.detector import detect_anomalies, update_historical_baselines
from app.database.db import db_session
from app.database.init_db import init_db
from app.schemas.trace import SpanIn
from app.telemetry.processor import ingest_spans


def _seed_baseline_history(db_file: Path, count: int = 12) -> None:
    ms = 1_000_000
    base_ns = 1_700_000_000_000_000_000
    spans = []
    for i in range(count):
        t0 = base_ns + i * 1_000_000_000
        spans.extend(
            [
                SpanIn(
                    trace_id=f"T-base-{i}",
                    span_id=f"ord-{i}",
                    parent_span_id=None,
                    service_name="order-service",
                    operation_name="CreateOrder",
                    start_time_ns=t0,
                    end_time_ns=t0 + 140 * ms,
                ),
                SpanIn(
                    trace_id=f"T-base-{i}",
                    span_id=f"pay-{i}",
                    parent_span_id=f"ord-{i}",
                    service_name="payment-service",
                    operation_name="Charge",
                    start_time_ns=t0 + 20 * ms,
                    end_time_ns=t0 + 110 * ms,
                ),
                SpanIn(
                    trace_id=f"T-base-{i}",
                    span_id=f"db-{i}",
                    parent_span_id=f"pay-{i}",
                    service_name="database-service",
                    operation_name="SELECT",
                    start_time_ns=t0 + 40 * ms,
                    end_time_ns=t0 + 90 * ms,  # 50ms local
                ),
            ]
        )
    ingest_spans(spans, telemetry_source="synthetic", db_path=str(db_file))
    update_historical_baselines(db_path=str(db_file))


def test_baseline_calculation_and_zscore_anomaly_detection(tmp_path: Path) -> None:
    db_file = tmp_path / "phase5_test.db"
    init_db(str(db_file))
    _seed_baseline_history(db_file, count=12)

    # Normal behavior -> zero anomalies
    normal_anomalies = detect_anomalies(min_samples=10, db_path=str(db_file))
    assert len(normal_anomalies) == 0

    # Now inject a Database local processing spike (50ms -> 800ms)
    ms = 1_000_000
    t0 = 1_700_000_020_000_000_000
    spike_spans = [
        SpanIn(
            trace_id="T-spike-1",
            span_id="ord-s1",
            parent_span_id=None,
            service_name="order-service",
            operation_name="CreateOrder",
            start_time_ns=t0,
            end_time_ns=t0 + 950 * ms,
        ),
        SpanIn(
            trace_id="T-spike-1",
            span_id="pay-s1",
            parent_span_id="ord-s1",
            service_name="payment-service",
            operation_name="Charge",
            start_time_ns=t0 + 50 * ms,
            end_time_ns=t0 + 900 * ms,
        ),
        SpanIn(
            trace_id="T-spike-1",
            span_id="db-s1",
            parent_span_id="pay-s1",
            service_name="database-service",
            operation_name="SELECT",
            start_time_ns=t0 + 75 * ms,
            end_time_ns=t0 + 875 * ms,  # 800ms local
        ),
    ]
    ingest_spans(spike_spans, telemetry_source="synthetic", db_path=str(db_file))
    detected = detect_anomalies(min_samples=10, db_path=str(db_file))

    db_local_anoms = [
        a for a in detected if a.service_name == "database-service" and a.anomaly_type == "local_processing"
    ]
    assert len(db_local_anoms) == 1
    assert db_local_anoms[0].observed_value == 800.0
    assert db_local_anoms[0].z_score > 10.0

    # Payment and Order should show waiting_time anomalies, NOT local_processing anomalies
    pay_wait_anoms = [
        a for a in detected if a.service_name == "payment-service" and a.anomaly_type == "waiting_time"
    ]
    pay_local_anoms = [
        a for a in detected if a.service_name == "payment-service" and a.anomaly_type == "local_processing"
    ]
    assert len(pay_wait_anoms) == 1
    assert len(pay_local_anoms) == 0


def test_minimum_samples_prevents_premature_alerts(tmp_path: Path) -> None:
    db_file = tmp_path / "phase5_min_samples.db"
    init_db(str(db_file))
    _seed_baseline_history(db_file, count=3)

    detected = detect_anomalies(min_samples=10, db_path=str(db_file))
    assert detected == []
