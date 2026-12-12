from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
import urllib.parse
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Appointment:
    customer_id: str
    appointment_id: str


@dataclass(frozen=True)
class UsageRecord:
    customer_id: str
    units: int
    reference: str


@dataclass(frozen=True)
class OperationalNotification:
    customer_id: str
    message: str


def meter_appointment(appointment: Appointment) -> tuple[UsageRecord, OperationalNotification]:
    if not appointment.customer_id or not appointment.appointment_id:
        raise ValueError("customer_id and appointment_id are required")
    usage = UsageRecord(appointment.customer_id, 1, appointment.appointment_id)
    notice = OperationalNotification(
        appointment.customer_id,
        f"Appointment {appointment.appointment_id} is ready for {appointment.customer_id}",
    )
    return usage, notice


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status


class InfraiAccount:
    def __init__(self, api_key: str | None = None, opener: Any = urllib.request.urlopen):
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.opener = opener

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        body = None if payload is None else json.dumps(payload).encode()
        headers = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        for attempt in range(4):
            request = urllib.request.Request(
                f"https://api.infrai.cc{path}", data=body, headers=headers, method=method
            )
            try:
                response = self.opener(request)
                status = response.status
                raw = response.read()
            except urllib.error.HTTPError as error:
                status = error.code
                raw = error.read()
            envelope = json.loads(raw)
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            if status >= 500:
                raise InfraiError("UPSTREAM_RESPONSE", envelope, status)
            if status == 429 and attempt < 3:
                time.sleep(float(response.headers.get("Retry-After", 2 ** attempt)))
                continue
            return envelope
        raise InfraiError("RATE_LIMITED", {"path": path}, 429)

    def usage_timeseries(self, customer_id: str) -> dict[str, Any]:
        # Canonical capability: account.usage.timeseries.
        query = urllib.parse.urlencode({"customer_id": customer_id})
        return self._request("GET", f"/v1/account/usage/timeseries?{query}")

    def set_budget(self, hard_cap_usd: float, period: str, alert_threshold_usd: float | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"hard_cap_usd": hard_cap_usd, "period": period}
        if alert_threshold_usd is not None:
            payload["alert_threshold_usd"] = alert_threshold_usd
        return self._request("PUT", "/v1/account/budget/set", payload)

    def create_key(self, name: str, project_id: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"name": name, "idempotency_key": f"create-{name}"}
        if project_id is not None:
            payload["project_id"] = project_id
        return self._request("POST", "/v1/account/keys/create", payload)


if __name__ == "__main__":
    record, notification = meter_appointment(Appointment("clinic-17", "appt-204"))
    print(json.dumps({"usage": record.__dict__, "notification": notification.__dict__}))
