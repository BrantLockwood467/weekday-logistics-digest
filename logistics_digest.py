"""The domain decision: what a subscriber should learn from today's shipments."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from html import escape

from infrai_client import InfraiClient


@dataclass(frozen=True)
class ShipmentEvent:
    shipment_id: str
    status: str
    occurred_at: str


@dataclass(frozen=True)
class ProofOfDelivery:
    shipment_id: str
    document_name: str
    signed_at: str


@dataclass(frozen=True)
class ShipmentException:
    shipment_id: str
    reason: str


@dataclass(frozen=True)
class DigestRequest:
    subscriber: str
    events: list[ShipmentEvent]
    proofs: list[ProofOfDelivery]
    exceptions: list[ShipmentException]


def compose_digest(request: DigestRequest) -> tuple[str, str]:
    delivered = {event.shipment_id for event in request.events if event.status == "delivered"}
    proof_by_shipment = {proof.shipment_id: proof for proof in request.proofs}
    urgent = [item for item in request.exceptions if item.shipment_id not in delivered]
    subject = f"Logistics digest: {len(urgent)} open exception(s)"
    lines = ["<h1>Today's logistics digest</h1>"]
    for item in urgent:
        lines.append(f"<p><b>{escape(item.shipment_id)}</b>: {escape(item.reason)}</p>")
    for shipment_id in sorted(delivered):
        proof = proof_by_shipment.get(shipment_id)
        detail = proof.document_name if proof else "proof pending"
        lines.append(f"<p>{escape(shipment_id)} delivered: {escape(detail)}</p>")
    return subject, "".join(lines)


def deliver_digest(request: DigestRequest, client: InfraiClient) -> str:
    subject, html = compose_digest(request)
    fingerprint = hashlib.sha256(f"{request.subscriber}|{subject}|{html}".encode()).hexdigest()
    result = client.email.batch.send(
        messages=[{"to": request.subscriber, "subject": subject, "html": html}],
        idempotency_key=fingerprint,
    )
    return str(result.get("message_id", "accepted"))


def register_weekday_digest(infrai: InfraiClient, worker_url: str) -> str:
    job = infrai.cron.create(cron_expr="0 7 * * 1-5", task=worker_url)
    return str(job["job_id"])
