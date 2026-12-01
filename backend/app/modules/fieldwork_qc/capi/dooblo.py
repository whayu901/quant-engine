"""SurveyToGo / Dooblo API client.

*** UNVERIFIED until Kadence grants API access. ***
Nothing here has been run against the real service. The client *shape* (auth, list
surveys, fetch interviews since a date with paging, flatten, map through the
``surveytogo`` profile) is implemented against an injectable transport so it is fully
testable offline. Every URL, query-parameter and JSON key below is an assumption to
confirm with Dooblo's API documentation / Kadence IT; adjust the constants in one place.

Assumed contract
----------------
auth       ``POST {base}/auth/token`` {"username","password"} -> {"token"}; or a static
           ``api_token`` sent as ``Authorization: Bearer``.
surveys    ``GET {base}/surveys`` -> {"Items": [{"Id","Name"}], "HasMore": bool}
interviews ``GET {base}/surveys/{id}/interviews?fromDate=ISO&pageIndex=n&pageSize=500``
           -> {"Items": [...], "HasMore": bool}; each item carries the same system fields
           as an export (SbjNum, Srvyr, VStart, VEnd, Duration, Latitude, Longitude,
           Audio, Upload) plus ``Answers``: ``[{"Name","Value"}]`` or ``{name: value}``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional, Protocol

DEFAULT_BASE_URL = "https://api.dooblo.net/newapi"
PAGE_SIZE = 500
MAX_PAGES = 200            # hard stop against a runaway HasMore
ITEMS_KEY, MORE_KEY, ANSWERS_KEY = "Items", "HasMore", "Answers"


class Transport(Protocol):
    def request(self, method: str, url: str, *, headers: dict, params: Optional[dict] = None,
                json: Optional[dict] = None) -> tuple[int, Any]:
        """Return ``(http_status, parsed_json_body)``."""


class HttpxTransport:
    """Real network transport (never constructed in tests)."""

    def __init__(self, timeout: float = 30.0):
        self.timeout = timeout

    def request(self, method, url, *, headers, params=None, json=None):
        import httpx
        r = httpx.request(method, url, headers=headers, params=params, json=json,
                          timeout=self.timeout)
        try:
            body = r.json()
        except ValueError:
            body = None
        return r.status_code, body


# Tests replace this to inject a fake transport.
make_transport = HttpxTransport


class DoobloError(RuntimeError):
    pass


class DoobloClient:
    def __init__(self, transport: Transport, base_url: Optional[str] = None,
                 api_token: Optional[str] = None, username: Optional[str] = None,
                 password: Optional[str] = None):
        self.transport = transport
        self.base = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self._token = (api_token or "").strip() or None
        self._username, self._password = username, password

    # -- plumbing -----------------------------------------------------------------
    def _headers(self) -> dict:
        h = {"Accept": "application/json"}
        if self._token:
            h["Authorization"] = f"Bearer {self._token}"
        return h

    def _get(self, path: str, params: Optional[dict] = None) -> Any:
        status, body = self.transport.request("GET", f"{self.base}{path}",
                                              headers=self._headers(), params=params)
        if status in (401, 403):
            raise ValueError(f"SurveyToGo authentication failed (HTTP {status}); check the credentials")
        if status >= 400:
            raise DoobloError(f"SurveyToGo API error: HTTP {status}")
        return body

    # -- API ----------------------------------------------------------------------
    def authenticate(self) -> str:
        """Exchange username/password for a token (no-op when a token was supplied)."""
        if self._token:
            return self._token
        if not (self._username and self._password):
            raise ValueError("configure SurveyToGo credentials (api_token or username + password)")
        status, body = self.transport.request(
            "POST", f"{self.base}/auth/token", headers={"Accept": "application/json"},
            json={"username": self._username, "password": self._password})
        if status >= 400 or not isinstance(body, dict) or not body.get("token"):
            raise ValueError(f"SurveyToGo authentication failed (HTTP {status})")
        self._token = body["token"]
        return self._token

    def list_surveys(self) -> list[dict]:
        self.authenticate()
        out: list[dict] = []
        for page in range(MAX_PAGES):
            body = self._get("/surveys", {"pageIndex": page, "pageSize": PAGE_SIZE}) or {}
            out.extend({"id": str(s.get("Id")), "name": s.get("Name")} for s in body.get(ITEMS_KEY, []))
            if not body.get(MORE_KEY):
                break
        return out

    def fetch_interviews(self, survey_id: str, since: Optional[datetime] = None) -> list[dict]:
        """All interviews of a survey (optionally since a date) as flat export-style rows."""
        self.authenticate()
        rows: list[dict] = []
        for page in range(MAX_PAGES):
            params: dict[str, Any] = {"pageIndex": page, "pageSize": PAGE_SIZE}
            if since:
                params["fromDate"] = since.isoformat()
            body = self._get(f"/surveys/{survey_id}/interviews", params) or {}
            rows.extend(flatten_interview(i) for i in body.get(ITEMS_KEY, []))
            if not body.get(MORE_KEY):
                break
        return rows


def flatten_interview(item: dict) -> dict:
    """System fields + answers -> one flat dict shaped like an export row."""
    row = {k: v for k, v in item.items() if k != ANSWERS_KEY}
    answers = item.get(ANSWERS_KEY) or {}
    if isinstance(answers, dict):
        row.update(answers)
    else:
        for a in answers:
            if isinstance(a, dict) and a.get("Name") is not None:
                row[str(a["Name"])] = a.get("Value")
    return row
