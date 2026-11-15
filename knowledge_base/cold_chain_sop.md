# Illustrative Cold-Chain SOP Knowledge Base

## Vaccine and biologic temperature range
This educational example uses a 2°C to 8°C refrigerated range for many vaccine and biologic scenarios. The actual permitted range depends on the exact product label, approved storage conditions, excursion limits, and the organization's quality procedure. A temperature excursion should be documented and escalated to the qualified quality team; do not assume the product is safe or unsafe based only on this demo.

## Temperature excursion response
Record the sensor reading, timestamp, shipment identifier, location, sensor identity, and duration when available. Preserve the raw event. Place the shipment on hold according to the approved procedure and escalate to the quality unit. Do not release or discard product based solely on an automated recommendation.

## Sensor data quality
Confirm that sensor calibration is current, timestamps are timezone-aware, readings are within sensor operating limits, and missing or duplicate messages are investigated. Preserve an audit trail for corrections rather than silently overwriting source observations.

## Alerting and incident management
A critical event should create a durable alert record. Alert delivery can be retried, but downstream providers may deliver more than once. Use a provider-supported idempotency key, monitor retry counts, and route exhausted retries to a dead-letter queue for human review.

## Unknown product type
If the product category or approved handling rule is unknown, do not infer a safe threshold. Escalate for qualified review and consult the current product label and approved SOP.
