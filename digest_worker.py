"""Runnable WSGI endpoint and schedule registration command."""

from __future__ import annotations

import json
import os
from typing import Any
from wsgiref.simple_server import make_server

from infrai_client import InfraiClient
from logistics_digest import DigestRequest, ProofOfDelivery, ShipmentEvent, ShipmentException, deliver_digest, register_weekday_digest


def digest_request(payload: dict[str, Any]) -> DigestRequest:
    return DigestRequest(
        subscriber=str(payload["subscriber"]),
        events=[ShipmentEvent(**item) for item in payload.get("events", [])],
        proofs=[ProofOfDelivery(**item) for item in payload.get("proofs", [])],
        exceptions=[ShipmentException(**item) for item in payload.get("exceptions", [])],
    )


def application(environ: dict[str, Any], start_response: Any) -> list[bytes]:
    if environ["REQUEST_METHOD"] != "POST" or environ["PATH_INFO"] != "/digest/run":
        start_response("404 Not Found", [("Content-Type", "application/json")])
        return [b'{"detail":"not found"}']
    length = int(environ.get("CONTENT_LENGTH") or 0)
    payload = json.loads(environ["wsgi.input"].read(length) or b"{}")
    message_id = deliver_digest(digest_request(payload), InfraiClient())
    response = json.dumps({"message_id": message_id}).encode()
    start_response("200 OK", [("Content-Type", "application/json"), ("Content-Length", str(len(response)))])
    return [response]


if __name__ == "__main__":
    client = InfraiClient()
    worker_url = os.environ.get("DIGEST_WORKER_URL")
    if worker_url:
        print(f"scheduled job: {register_weekday_digest(client, worker_url)}")
    else:
        with make_server("127.0.0.1", 8080, application) as server:
            print("digest worker listening at http://127.0.0.1:8080/digest/run")
            server.serve_forever()
