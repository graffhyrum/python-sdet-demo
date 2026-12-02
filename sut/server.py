from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from json import dumps, loads
from threading import Thread
from typing import Any

from contracts import ErrorEnvelope, IngestRequest

from .pipeline import MarketingEventPipeline
from .store import InMemoryEventStore


@dataclass(slots=True)
class SutApiServer:
    pipeline: MarketingEventPipeline
    host: str = "127.0.0.1"
    port: int = 8080

    def start(self) -> ThreadingHTTPServer:
        server = create_server(self.host, self.port, self.pipeline)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        server._thread = thread  # type: ignore[attr-defined]
        return server


def create_server(
    host: str, port: int, pipeline: MarketingEventPipeline | None = None
) -> ThreadingHTTPServer:
    current_pipeline: MarketingEventPipeline = pipeline or MarketingEventPipeline(
        InMemoryEventStore()
    )

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/health":
                diagnostics = current_pipeline.diagnostics()
                payload = {
                    "service_name": diagnostics.service_name,
                    "healthy": diagnostics.healthy,
                    "database_available": diagnostics.database_available,
                    "status": "ok" if diagnostics.healthy else "degraded",
                }
                self._json(
                    payload,
                    HTTPStatus.OK
                    if diagnostics.healthy
                    else HTTPStatus.SERVICE_UNAVAILABLE,
                )
                return

            if self.path == "/diagnostics":
                self._json(current_pipeline.diagnostics().to_dict())
                return

            self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            if self.path == "/ingest":
                self._ingest()
                return
            if self.path == "/flush":
                flushed = current_pipeline.flush()
                self._json(
                    {
                        "flushed": flushed,
                        "diagnostics": current_pipeline.diagnostics().to_dict(),
                    }
                )
                return
            self.send_error(HTTPStatus.NOT_FOUND)

        def _ingest(self) -> None:
            payload = self._read_json()
            if not isinstance(payload, dict):
                self._error_response(
                    "invalid-request",
                    "request body must be a JSON object",
                    HTTPStatus.BAD_REQUEST,
                )
                return
            try:
                request = IngestRequest.from_dict(payload)
            except (KeyError, OverflowError, TypeError, ValueError) as exc:
                self._error_response(
                    "invalid-request", str(exc), HTTPStatus.BAD_REQUEST
                )
                return

            response = current_pipeline.ingest(request)
            self._json(
                response.to_dict(),
                HTTPStatus.OK if response.accepted else HTTPStatus.SERVICE_UNAVAILABLE,
            )

        def _read_json(self) -> Any:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return None
            raw = self.rfile.read(length).decode("utf-8")
            if not raw.strip():
                return None
            return loads(raw)

        def _json(
            self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK
        ) -> None:
            data = dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _error_response(self, code: str, message: str, status: HTTPStatus) -> None:
            diagnostics = current_pipeline.diagnostics()
            emitted_at = (
                diagnostics.telemetry[-1].emitted_at
                if diagnostics.telemetry
                else datetime.now(UTC)
            )
            error = ErrorEnvelope(code=code, message=message, occurred_at=emitted_at)
            self._json(error.to_dict(), status)

        def log_message(self, format: str, *args) -> None:
            return

    return ThreadingHTTPServer((host, port), Handler)


def run_server(host: str = "127.0.0.1", port: int = 8080) -> None:
    pipeline = MarketingEventPipeline(InMemoryEventStore())
    server = create_server(host, port, pipeline)
    print(f"SUT API running on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()


if __name__ == "__main__":
    run_server()
