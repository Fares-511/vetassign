"""Async SQLite repository for assignment jobs, checkpoints, and SSE events."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

import aiosqlite

from app.models.schemas import (
    AssignmentRequest,
    ComparisonTable,
    GeneratedSection,
    JobRecord,
    JobStatus,
    PhaseACheckpoint,
    utc_now_iso,
)


class JobRepository:
    """Lightweight async SQLite persistence for VetAssign AI jobs and events."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    async def init_db(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("PRAGMA journal_mode=WAL;")
            await db.execute("PRAGMA foreign_keys=ON;")
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    request_json TEXT NOT NULL,
                    checkpoint_json TEXT,
                    result_json TEXT,
                    docx_path TEXT,
                    pdf_path TEXT,
                    pdf_engine_used TEXT,
                    error_message TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS job_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (job_id) REFERENCES jobs(job_id) ON DELETE CASCADE
                )
                """
            )
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_job_events_job_id ON job_events(job_id, id);"
            )
            await db.commit()

    async def create_job(
        self, job_id: str, request: AssignmentRequest, status: JobStatus = "pending"
    ) -> JobRecord:
        now = utc_now_iso()
        req_json = request.model_dump_json()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO jobs (
                    job_id, status, request_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (job_id, status, req_json, now, now),
            )
            await db.commit()
        return JobRecord(
            job_id=job_id,
            status=status,
            request=request,
            created_at=now,
            updated_at=now,
        )

    async def get_job(self, job_id: str) -> Optional[JobRecord]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)) as cur:
                row = await cur.fetchone()
        if not row:
            return None
        return self._row_to_record(row)

    async def update_status(
        self, job_id: str, status: JobStatus, error_message: Optional[str] = None
    ) -> None:
        now = utc_now_iso()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE jobs
                SET status = ?, error_message = ?, updated_at = ?
                WHERE job_id = ?
                """,
                (status, error_message, now, job_id),
            )
            await db.commit()

    async def update_request(self, job_id: str, request: AssignmentRequest) -> None:
        now = utc_now_iso()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE jobs SET request_json = ?, updated_at = ? WHERE job_id = ?",
                (request.model_dump_json(), now, job_id),
            )
            await db.commit()

    async def save_checkpoint(
        self,
        job_id: str,
        checkpoint: PhaseACheckpoint,
        status: JobStatus = "awaiting_review",
    ) -> None:
        now = utc_now_iso()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE jobs
                SET checkpoint_json = ?, status = ?, error_message = NULL, updated_at = ?
                WHERE job_id = ?
                """,
                (checkpoint.model_dump_json(), status, now, job_id),
            )
            await db.commit()

    async def save_result(
        self,
        job_id: str,
        sections: list[GeneratedSection],
        tables: list[ComparisonTable],
        formatted_references: list[str],
        docx_path: Optional[str],
        pdf_path: Optional[str],
        pdf_engine_used: Optional[str],
        status: JobStatus = "completed",
        raw_sections: Optional[list[GeneratedSection]] = None,
    ) -> None:
        now = utc_now_iso()
        result_payload = {
            "sections": [s.model_dump() for s in sections],
            "raw_sections": [s.model_dump() for s in (raw_sections if raw_sections is not None else sections)],
            "tables": [t.model_dump() for t in tables],
            "formatted_references": formatted_references,
        }
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                UPDATE jobs
                SET result_json = ?,
                    docx_path = ?,
                    pdf_path = ?,
                    pdf_engine_used = ?,
                    status = ?,
                    error_message = NULL,
                    updated_at = ?
                WHERE job_id = ?
                """,
                (
                    json.dumps(result_payload),
                    docx_path,
                    pdf_path,
                    pdf_engine_used,
                    status,
                    now,
                    job_id,
                ),
            )
            await db.commit()

    async def append_event(
        self, job_id: str, event_type: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        now = utc_now_iso()
        payload_json = json.dumps(payload)
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                """
                INSERT INTO job_events (job_id, event_type, payload_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (job_id, event_type, payload_json, now),
            )
            event_id = cur.lastrowid
            await db.commit()
        return {
            "id": event_id,
            "job_id": job_id,
            "event_type": event_type,
            "payload": payload,
            "created_at": now,
        }

    async def get_events(self, job_id: str, after_id: int = 0) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT id, job_id, event_type, payload_json, created_at
                FROM job_events
                WHERE job_id = ? AND id > ?
                ORDER BY id ASC
                """,
                (job_id, after_id),
            ) as cur:
                rows = await cur.fetchall()
        return [
            {
                "id": row["id"],
                "job_id": row["job_id"],
                "event_type": row["event_type"],
                "payload": json.loads(row["payload_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    @staticmethod
    def _row_to_record(row: aiosqlite.Row) -> JobRecord:
        request = AssignmentRequest.model_validate_json(row["request_json"])
        checkpoint = (
            PhaseACheckpoint.model_validate_json(row["checkpoint_json"])
            if row["checkpoint_json"]
            else None
        )
        sections: list[GeneratedSection] = []
        raw_sections: list[GeneratedSection] = []
        tables: list[ComparisonTable] = []
        formatted_references: list[str] = []
        if row["result_json"]:
            res = json.loads(row["result_json"])
            sections = [GeneratedSection.model_validate(s) for s in res.get("sections", [])]
            raw_list = res.get("raw_sections")
            raw_sections = (
                [GeneratedSection.model_validate(s) for s in raw_list]
                if raw_list is not None
                else list(sections)
            )
            tables = [ComparisonTable.model_validate(t) for t in res.get("tables", [])]
            formatted_references = res.get("formatted_references", [])

        return JobRecord(
            job_id=row["job_id"],
            status=row["status"],
            request=request,
            checkpoint=checkpoint,
            sections=sections,
            raw_sections=raw_sections,
            tables=tables,
            formatted_references=formatted_references,
            docx_path=row["docx_path"],
            pdf_path=row["pdf_path"],
            pdf_engine_used=row["pdf_engine_used"],
            error_message=row["error_message"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
