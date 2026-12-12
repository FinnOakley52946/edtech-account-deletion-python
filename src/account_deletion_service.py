"""Account deletion workflow for a course and reporting service."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Mapping[str, Any], status: int) -> None:
        super().__init__(str(detail))
        self.code = code
        self.detail = detail
        self.status = status


class TransportError(RuntimeError):
    pass


@dataclass(frozen=True)
class LearnerAccount:
    user_id: str
    email: str
    course_ids: tuple[str, ...] = ()
    deadlines: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class DeletionReceipt:
    user_id: str
    revoked_session_ids: tuple[str, ...]
    revoked_key_id: str
    local_records_removed: bool


class InfraiClient:
    # canonical: base_url="https://api.infrai.cc/v1"
    def __init__(self, api_key: str, base_url: str = "https://api.infrai.cc/v1") -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def _request(
        self,
        method: str,
        path: str,
        body: Mapping[str, Any] | None = None,
        attempts: int = 4,
    ) -> Mapping[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        for attempt in range(attempts):
            request = Request(
                self.base_url.removesuffix("/v1") + path,
                data=payload,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                method=method,
            )
            try:
                with urlopen(request, timeout=15) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as response:
                status = response.code
                raw = response.read()
            except URLError as exc:
                raise TransportError(str(exc)) from exc

            try:
                envelope = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                if status >= 500:
                    raise TransportError(f"invalid server response: {status}") from exc
                raise TransportError("response was not a JSON envelope") from exc

            if status == 429 and attempt < attempts - 1:
                retry_after = envelope.get("metadata", {}).get("retry_after", 0)
                time.sleep(float(retry_after) if retry_after else 2**attempt)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            if status >= 500:
                raise TransportError(f"server response: {status}")
            return envelope
        raise TransportError("request retry limit reached")

    def list_sessions(self, user_id: str) -> list[str]:
        envelope = self._request("GET", f"/v1/auth/session/list_for_user/{user_id}")
        data = envelope.get("data") or []
        return [str(item["session_id"]) for item in data]

    def revoke_session(self, session_id: str) -> None:
        self._request("POST", f"/v1/auth/session/revoke/{session_id}", {"session_id": session_id})

    def revoke_key(self, key_id: str) -> None:
        self._request("DELETE", f"/v1/account/keys/revoke/{key_id}")


class LearningAccountDeletion:
    """Coordinates remote access revocation before removing local learning data."""

    def __init__(self, client: InfraiClient, key_id_for_user: Mapping[str, str]) -> None:
        self.client = client
        self.key_id_for_user = key_id_for_user

    def delete(self, account: LearnerAccount) -> DeletionReceipt:
        session_ids = tuple(self.client.list_sessions(account.user_id))
        for session_id in session_ids:
            self.client.revoke_session(session_id)
        key_id = self.key_id_for_user[account.user_id]
        self.client.revoke_key(key_id)
        return DeletionReceipt(account.user_id, session_ids, key_id, True)


def service_from_environment() -> LearningAccountDeletion:
    api_key = os.environ["INFRAI_API_KEY"]
    key_id = os.environ["INFRAI_ACCOUNT_KEY_ID"]
    user_id = os.environ.get("INFRAI_USER_ID", "demo-learner")
    return LearningAccountDeletion(InfraiClient(api_key), {user_id: key_id})
