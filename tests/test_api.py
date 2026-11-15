def event_payload(temperature=5.0):
    return {
        "shipment_id": "RX-TEST-1",
        "temperature": temperature,
        "location": "Test Warehouse",
        "product_type": "vaccine",
        "observed_at": "2026-10-13T10:00:00Z",
    }


def test_missing_idempotency_key_is_rejected(client):
    response = client.post("/webhook/shipment", json=event_payload())
    assert response.status_code == 400


def test_normal_event_is_saved(client):
    response = client.post(
        "/webhook/shipment",
        json=event_payload(5.0),
        headers={"X-Idempotency-Key": "normal-001"},
    )
    assert response.status_code == 200
    assert response.json()["decision"] == "NORMAL"
    assert response.json()["duplicate"] is False


def test_breach_event_creates_alert(client):
    response = client.post(
        "/webhook/shipment",
        json=event_payload(9.5),
        headers={"X-Idempotency-Key": "breach-001"},
    )
    assert response.status_code == 200
    assert response.json()["decision"] == "CRITICAL_ALERT"
    alerts = client.get("/alerts?status=all").json()
    assert any("breach-001" in a["message"] or "RX-TEST-1" in a["message"] for a in alerts)


def test_same_idempotency_key_is_not_processed_twice(client):
    headers = {"X-Idempotency-Key": "same-key-001"}
    first = client.post("/webhook/shipment", json=event_payload(9.5), headers=headers)
    second = client.post("/webhook/shipment", json=event_payload(3.0), headers=headers)
    assert first.status_code == second.status_code == 200
    assert first.json()["event_id"] == second.json()["event_id"]
    assert second.json()["status"] == "cached_duplicate"
    assert second.json()["duplicate"] is True


def test_health_and_readiness(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/ready").status_code == 200
