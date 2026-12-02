from __future__ import annotations

from dataclasses import dataclass
from json import dumps, loads
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from contracts import IngestRequest, IngestResponse


@dataclass(slots=True)
class SutApiClient:
    base_url: str
    timeout: float = 5.0

    def health(self) -> dict[str, Any]:
        return self._get("/health")

    def diagnostics(self) -> dict[str, Any]:
        return self._get("/diagnostics")

    def ingest(self, request: IngestRequest) -> IngestResponse:
        payload = self._post("/ingest", request.to_dict())
        return IngestResponse.from_dict(payload)

    def flush(self) -> dict[str, Any]:
        return self._post("/flush", {})

    def _get(self, path: str) -> dict[str, Any]:
        req = Request(self.base_url + path, method="GET")
        return self._request(req)

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        req = Request(
            self.base_url + path,
            data=body,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        return self._request(req)

    def _request(self, request: Request) -> dict[str, Any]:
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
                return loads(raw) if raw else {}
        except HTTPError as exc:
            raw = exc.read().decode("utf-8") if exc.fp else ""
            message = raw or exc.reason or str(exc)
            raise RuntimeError(f"SUT API error {exc.code}: {message}") from exc
        except URLError as exc:
            raise RuntimeError(f"SUT API unavailable: {exc.reason}") from exc
