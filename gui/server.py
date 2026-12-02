from __future__ import annotations

from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from json import dumps
from threading import Thread
from urllib.parse import parse_qs, urlparse

from contracts import FailureMode, ValidationSuite

from .state import DemoState


@dataclass(slots=True)
class DemoGuiServer:
    state: DemoState
    host: str = "127.0.0.1"
    port: int = 8000

    def start(self) -> ThreadingHTTPServer:
        server = create_server(self.host, self.port, self.state)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        server._thread = thread  # type: ignore[attr-defined]
        return server


def create_server(host: str, port: int, state: DemoState) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/state":
                self._json(state.summary())
                return
            self._html(_render_page(state))

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            params = parse_qs(self._read_body())
            try:
                banner = None
                if parsed.path == "/start":
                    state.start()
                    banner = "System started"
                elif parsed.path == "/stop":
                    state.stop()
                    banner = "System stopped"
                elif parsed.path == "/seed":
                    state.seed(
                        seed=int(params.get("seed", ["1"])[0]),
                        count=int(params.get("count", ["3"])[0]),
                        failure_mode=FailureMode(
                            params.get("failure_mode", [FailureMode.NONE.value])[0]
                        ),
                    )
                    banner = "Seed fixture loaded"
                elif parsed.path == "/run":
                    suite = ValidationSuite(
                        params.get("suite", [ValidationSuite.RELEASE.value])[0]
                    )
                    result = state.run_suite(
                        suite,
                        seed=int(params.get("seed", ["1"])[0]),
                        count=int(params.get("count", ["3"])[0]),
                        failure_mode=FailureMode(
                            params.get("failure_mode", [FailureMode.NONE.value])[0]
                        ),
                    )
                    banner = _run_banner(result)
                else:
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                self._html(_render_page(state, banner=banner))
            except (
                KeyError,
                OSError,
                RuntimeError,
                TypeError,
                ValueError,
            ) as exc:  # pragma: no cover - surfaced in GUI
                self._html(
                    _render_page(state, banner=f"Error: {exc}"),
                    status=HTTPStatus.BAD_REQUEST,
                )

        def _json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
            data = dumps(payload, sort_keys=True, separators=(",", ":")).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _html(self, body: str, status: HTTPStatus = HTTPStatus.OK) -> None:
            data = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_body(self) -> str:
            length = int(self.headers.get("Content-Length", "0"))
            return self.rfile.read(length).decode() if length else ""

        def log_message(self, format: str, *args) -> None:
            return

    return ThreadingHTTPServer((host, port), Handler)


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    state = DemoState()
    state.start()
    server = create_server(host, port, state)
    print(f"GUI running on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()


def _render_page(state: DemoState, banner: str | None = None) -> str:
    summary = state.summary()
    banner_text = banner or ("Ready" if state.started else "Stopped")
    return f"""<!doctype html>
<html>
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>Marketing Event Validation Platform</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 24px; background: #0f172a; color: #e2e8f0; }}
    .grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }}
    .card {{ background: #111827; border: 1px solid #334155; border-radius: 12px; padding: 16px; }}
    pre {{ white-space: pre-wrap; word-break: break-word; background: #020617; padding: 12px; border-radius: 8px; min-height: 120px; }}
    form {{ display: inline-block; margin-right: 8px; margin-bottom: 8px; vertical-align: top; }}
    input, select, button {{ padding: 8px; border-radius: 6px; border: 1px solid #475569; background: #1e293b; color: #e2e8f0; }}
    .banner {{ padding: 10px 12px; margin: 12px 0 16px; background: #1e293b; border: 1px solid #334155; border-radius: 10px; }}
    .hint {{ color: #94a3b8; font-size: 0.95rem; }}
  </style>
</head>
<body>
  <h1>Marketing Event Validation Platform</h1>
  <div class=\"banner\">
    <strong>Status:</strong> <span>{"started" if state.started else "stopped"}</span>
    <span class=\"hint\"> | actions update this page in place</span>
  </div>
  <div id=\"action-banner\" class=\"hint\">{banner_text}</div>
  <div>
    <form method=\"post\" action=\"/start\"><button type=\"submit\">Start</button></form>
    <form method=\"post\" action=\"/stop\"><button type=\"submit\">Stop</button></form>
    <form method=\"post\" action=\"/seed\">seed <input name=\"seed\" value=\"1\" size=\"4\"/> count <input name=\"count\" value=\"3\" size=\"4\"/> <select name=\"failure_mode\"><option value=\"none\">none</option><option value=\"schema_drift\">schema drift</option><option value=\"duplicate_events\">duplicates</option><option value=\"delayed_writes\">delayed writes</option></select><button type=\"submit\">Seed</button></form>
    <form method=\"post\" action=\"/run\">suite <select name=\"suite\"><option value=\"release\">release</option><option value=\"contract\">contract</option><option value=\"ingest\">ingest</option></select><input name=\"seed\" value=\"1\" size=\"4\"/> <input name=\"count\" value=\"3\" size=\"4\"/> <select name=\"failure_mode\"><option value=\"none\">none</option><option value=\"schema_drift\">schema drift</option><option value=\"duplicate_events\">duplicates</option><option value=\"delayed_writes\">delayed writes</option></select><button type=\"submit\">Run</button></form>
  </div>
  <div class=\"grid\">
    <div class=\"card\"><h2>Diagnostics</h2><pre>{_pretty(summary["diagnostics"])}</pre></div>
    <div class=\"card\"><h2>Latest Result</h2><pre>{_pretty(summary["latest_result"])}</pre></div>
    <div class=\"card\"><h2>Latest Ingest</h2><pre>{_pretty(summary["latest_ingest"])}</pre></div>
    <div class=\"card\"><h2>Latest Diff</h2><pre>{_pretty(summary["latest_diff"])}</pre></div>
    <div class=\"card\"><h2>Logs</h2><pre>{_pretty(summary["logs"])}</pre></div>
    <div class=\"card\"><h2>Metrics</h2><pre>{_pretty(summary["metrics"])}</pre></div>
  </div>
</body>
</html>"""


def _pretty(value: object) -> str:
    return dumps(value, indent=2, sort_keys=True, default=str)


def _run_banner(result: object) -> str:
    status = getattr(result, "status", None)
    if status is not None and hasattr(status, "value"):
        return f"Suite result: {status.value}"
    return "Suite completed"


if __name__ == "__main__":
    run_server()
