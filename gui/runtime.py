from __future__ import annotations

from dataclasses import dataclass
from threading import Thread
from typing import Any

from sut import MarketingEventPipeline, SutApiClient, create_server


@dataclass(slots=True)
class SutRuntime:
    pipeline: MarketingEventPipeline
    server: Any
    thread: Thread
    base_url: str

    @classmethod
    def start(cls) -> SutRuntime:
        pipeline = MarketingEventPipeline()
        server = create_server("127.0.0.1", 0, pipeline)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return cls(
            pipeline=pipeline,
            server=server,
            thread=thread,
            base_url=f"http://127.0.0.1:{server.server_port}",
        )

    def client(self) -> SutApiClient:
        return SutApiClient(self.base_url)

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=1)
