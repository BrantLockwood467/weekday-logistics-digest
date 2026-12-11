"""Small Infrai REST client shared by the scheduler and digest worker."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BASE_URL = os.environ.get("INFRAI_BASE_URL", "https://api.infrai.cc")


class InfraiError(RuntimeError):
    def __init__(self, code: str, details: dict[str, Any], status: int) -> None:
        super().__init__(f"{code} (HTTP {status})")
        self.code = code
        self.details = details
        self.status = status


@dataclass
class CronAPI:
    client: "InfraiClient"

    def create(self, *, cron_expr: str, task: str) -> dict[str, Any]:
        return self.client.request("POST", "/v1/cron/create", {"cron_expr": cron_expr, "task": task})


@dataclass
class EmailBatchAPI:
    client: "InfraiClient"

    def send(self, *, messages: list[dict[str, str]], idempotency_key: str) -> dict[str, Any]:
        return self.client.request(
            "POST",
            "/v1/email/batch/send",
            {"messages": messages, "idempotency_key": idempotency_key},
        )


class EmailAPI:
    def __init__(self, client: "InfraiClient") -> None:
        self.batch = EmailBatchAPI(client)


class InfraiClient:
    def __init__(self, api_key: str | None = None, base_url: str = BASE_URL) -> None:
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")
        self.cron = CronAPI(self)
        self.email = EmailAPI(self)

    def request(self, method: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        request = Request(
            f"{self.base_url}{path}",
            data=body,
            method=method,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        for attempt in range(3):
            try:
                with urlopen(request, timeout=20) as response:
                    raw, status, retry_after = response.read(), response.status, response.headers.get("Retry-After")
            except HTTPError as error:
                raw, status, retry_after = error.read(), error.code, error.headers.get("Retry-After")
            except URLError as error:
                raise RuntimeError(f"transport error: {error.reason}") from error

            envelope = json.loads(raw.decode("utf-8"))
            if status == 429 and attempt < 2:
                delay = float(retry_after) if retry_after else 2**attempt
                time.sleep(delay)
                continue
            if not envelope.get("ok"):
                issue = envelope.get("error") or {}
                raise InfraiError(str(issue.get("code", "REQUEST_REJECTED")), issue, status)
            if status >= 500:
                raise RuntimeError(f"transport status {status}")
            return envelope.get("data") or {}
        raise RuntimeError("rate limit retry budget exhausted")


infrai = InfraiClient
