import os
import requests
import streamlit as st
import pandas as pd

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
st.set_page_config(page_title="Cold-Chain Operations", page_icon="🚚", layout="wide")
st.title("🚚 Smart Logistics & Pharma Cold-Chain AI Agent")
st.caption(
    "Operational demo dashboard · illustrative policy only · not a validated pharma quality system"
)

with st.sidebar:
    st.header("Submit a shipment event")
    shipment_id = st.text_input("Shipment ID", "RX-9921")
    temperature = st.number_input(
        "Temperature (°C)", min_value=-50.0, max_value=60.0, value=9.5, step=0.5
    )
    location = st.text_input("Location", "Warehouse A")
    product_type = st.selectbox(
        "Product type", ["vaccine", "biologic", "insulin", "unknown"]
    )
    event_key = st.text_input("Idempotency key", "dashboard-demo-001")
    submit = st.button("Process event", type="primary", use_container_width=True)

if submit:
    payload = {
        "shipment_id": shipment_id,
        "temperature": temperature,
        "location": location,
        "product_type": product_type,
    }
    try:
        response = requests.post(
            f"{API_URL}/webhook/shipment",
            json=payload,
            headers={"X-Idempotency-Key": event_key},
            timeout=10,
        )
        if response.ok:
            data = response.json()
            st.success(f"{data['status']} · decision: {data['decision']}")
            st.write(data["recommendation"])
            if data.get("retrieved_context"):
                with st.expander("Retrieved knowledge-base context"):
                    for item in data["retrieved_context"]:
                        st.write(item)
        else:
            st.error(f"API returned {response.status_code}: {response.text}")
    except requests.RequestException as exc:
        st.error(f"Cannot reach API at {API_URL}. Start the API first. Details: {exc}")

left, right = st.columns(2)
with left:
    st.subheader("Service health")
    try:
        health = requests.get(f"{API_URL}/health", timeout=3).json()
        ready = requests.get(f"{API_URL}/ready", timeout=3).json()
        st.metric("API", health.get("status", "unknown"))
        st.json(ready)
    except requests.RequestException:
        st.warning(
            "API is not reachable. Start it with `uvicorn app.main:app --reload`."
        )

with right:
    st.subheader("Monitoring")
    st.markdown(f"[Open Prometheus metrics]({API_URL}/metrics)")
    st.markdown(f"[Open interactive API docs]({API_URL}/docs)")

st.divider()
st.subheader("Recent shipment events")
try:
    response = requests.get(f"{API_URL}/shipments?limit=100", timeout=5)
    response.raise_for_status()
    rows = response.json()
    if rows:
        frame = pd.DataFrame(rows)
        preferred = [
            c
            for c in [
                "event_id",
                "shipment_id",
                "temperature",
                "product_type",
                "location",
                "decision",
                "received_at",
                "duplicate",
            ]
            if c in frame.columns
        ]
        st.dataframe(frame[preferred], use_container_width=True, hide_index=True)
        counts = (
            frame["decision"]
            .value_counts()
            .rename_axis("Decision")
            .reset_index(name="Events")
        )
        st.bar_chart(counts.set_index("Decision"))
    else:
        st.info("No events yet. Submit one from the sidebar or call the webhook.")
except requests.RequestException as exc:
    st.error(f"Could not load shipment history: {exc}")

st.subheader("Alert outbox")
alert_status = st.selectbox(
    "Filter alerts", ["pending", "sent", "dead_letter", "all"], index=3
)
try:
    response = requests.get(
        f"{API_URL}/alerts", params={"status": alert_status}, timeout=5
    )
    response.raise_for_status()
    alerts = response.json()
    if alerts:
        st.dataframe(pd.DataFrame(alerts), use_container_width=True, hide_index=True)
    else:
        st.info("No alerts in this filter.")
except requests.RequestException as exc:
    st.error(f"Could not load alerts: {exc}")

st.caption(
    "Alert delivery is simulated by a background worker writing structured log messages. No email, SMS, or WhatsApp is sent."
)
