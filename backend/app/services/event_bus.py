"""Persistent + real-time Server-Sent Events (SSE) bus for assignment pipelines."""

from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from typing import Any, AsyncIterator

from app.db.repository import JobRepository

TERMINAL_EVENTS = {"phase_a_complete", "phase_b_complete", "error"}


class JobEventBus:
    """Broadcasts live LangGraph node updates with SQLite replay for late subscribers."""

    def __init__(self, repository: JobRepository) -> None:
        self.repository = repository
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)

    async def emit(
        self,
        job_id: str,
        event_type: str,
        message: str,
        stage: str = "",
        progress: int = 0,
        data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "stage": stage or event_type,
            "message": message,
            "progress": max(0, min(100, progress)),
            "data": data or {},
        }
        event = await self.repository.append_event(job_id, event_type, payload)
        for queue in list(self._subscribers.get(job_id, ())):
            await queue.put(event)
        return event

    async def stream(self, job_id: str, after_id: int = 0) -> AsyncIterator[dict[str, str]]:
        """Yield SSE dicts formatted for sse-starlette EventSourceResponse."""
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._subscribers[job_id].add(queue)
        last_sent_id = after_id
        try:
            job_snapshot = await self.repository.get_job(job_id)
            history = await self.repository.get_events(job_id, after_id=last_sent_id)
            if after_id == 0 and job_snapshot and job_snapshot.status in {"generating", "completed"}:
                # Skip Phase A history when a fresh Step 4 client subscribes without after_id
                phase_a_indices = [
                    i for i, e in enumerate(history) if e["event_type"] == "phase_a_complete"
                ]
                if phase_a_indices:
                    last_pa_idx = phase_a_indices[-1]
                    last_sent_id = max(last_sent_id, int(history[last_pa_idx]["id"]))
                    history = history[last_pa_idx + 1 :]

            for evt in history:
                last_sent_id = max(last_sent_id, int(evt["id"]))
                yield self._format_sse(evt)
                if evt["event_type"] in TERMINAL_EVENTS:
                    job = await self.repository.get_job(job_id)
                    if job and job.status in {"awaiting_review", "completed", "failed"}:
                        return

            while True:
                try:
                    evt = await asyncio.wait_for(queue.get(), timeout=15.0)
                    evt_id = int(evt["id"])
                    if evt_id <= last_sent_id:
                        continue
                    last_sent_id = evt_id
                    yield self._format_sse(evt)
                    if evt["event_type"] in TERMINAL_EVENTS:
                        return
                except asyncio.TimeoutError:
                    job = await self.repository.get_job(job_id)
                    if job and job.status in {"completed", "failed"} and after_id == 0:
                        # Emit synthetic status ping or terminate if terminal event was missed
                        events_now = await self.repository.get_events(job_id, after_id=last_sent_id)
                        if events_now:
                            for evt in events_now:
                                last_sent_id = max(last_sent_id, int(evt["id"]))
                                yield self._format_sse(evt)
                                if evt["event_type"] in TERMINAL_EVENTS:
                                    return
                    yield {
                        "event": "ping",
                        "data": json.dumps({"status": job.status if job else "unknown"}),
                    }
        finally:
            self._subscribers[job_id].discard(queue)
            if not self._subscribers[job_id]:
                self._subscribers.pop(job_id, None)

    @staticmethod
    def _format_sse(evt: dict[str, Any]) -> dict[str, str]:
        return {
            "id": str(evt["id"]),
            "event": str(evt["event_type"]),
            "data": json.dumps(
                {
                    "id": evt["id"],
                    "job_id": evt["job_id"],
                    "event_type": evt["event_type"],
                    "created_at": evt["created_at"],
                    **evt["payload"],
                }
            ),
        }
