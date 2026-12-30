"""Sample OpenTelemetry-compatible OTLP/HTTP trace generator for NexRoot."""
import argparse
import time
import uuid
import httpx


def send_sample_trace(endpoint: str, token: str) -> None:
    now_ns = time.time_ns()
    ms = 1_000_000
    trace_id = f"tr{uuid.uuid4().hex[:16]}"
    payload = {
        "resourceSpans": [
            {
                "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "order-service"}}]},
                "scopeSpans": [
                    {
                        "spans": [
                            {
                                "traceId": trace_id,
                                "spanId": f"{trace_id}-ord",
                                "name": "POST /api/orders",
                                "startTimeUnixNano": now_ns,
                                "endTimeUnixNano": now_ns + 250 * ms,
                                "status": {"code": 1},
                            }
                        ]
                    }
                ],
            },
            {
                "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "payment-service"}}]},
                "scopeSpans": [
                    {
                        "spans": [
                            {
                                "traceId": trace_id,
                                "spanId": f"{trace_id}-pay",
                                "parentSpanId": f"{trace_id}-ord",
                                "name": "ChargeCard",
                                "startTimeUnixNano": now_ns + 25 * ms,
                                "endTimeUnixNano": now_ns + 220 * ms,
                                "status": {"code": 1},
                            }
                        ]
                    }
                ],
            },
            {
                "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "database-service"}}]},
                "scopeSpans": [
                    {
                        "spans": [
                            {
                                "traceId": trace_id,
                                "spanId": f"{trace_id}-db",
                                "parentSpanId": f"{trace_id}-pay",
                                "name": "INSERT payments",
                                "startTimeUnixNano": now_ns + 50 * ms,
                                "endTimeUnixNano": now_ns + 200 * ms,
                                "status": {"code": 1},
                            }
                        ]
                    }
                ],
            },
        ]
    }
    resp = httpx.post(
        endpoint,
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
        timeout=10.0,
    )
    print(f"Status: {resp.status_code} | Body: {resp.text}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Send authenticated OTLP/HTTP trace to NexRoot")
    parser.add_argument("--endpoint", default="http://127.0.0.1:8000/v1/traces")
    parser.add_argument("--token", required=True, help="NexRoot ingestion token (nr_live_...)")
    args = parser.parse_args()
    send_sample_trace(args.endpoint, args.token)
