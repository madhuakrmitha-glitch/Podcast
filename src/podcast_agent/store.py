import asyncio
import json
from pathlib import Path

from podcast_agent.schemas import JobState


class FileJobStore:
    """Small durable JSON store; atomic replacement prevents partial state files."""

    def __init__(self, root: Path):
        self.root = root
        self._lock = asyncio.Lock()

    def directory(self, job_id: str) -> Path:
        return self.root / job_id

    async def save(self, job: JobState) -> None:
        async with self._lock:
            directory = self.directory(job.id)
            directory.mkdir(parents=True, exist_ok=True)
            target, temporary = directory / "job.json", directory / "job.json.tmp"
            temporary.write_text(job.model_dump_json(indent=2), encoding="utf-8")
            temporary.replace(target)

    async def load(self, job_id: str) -> JobState | None:
        path = self.directory(job_id) / "job.json"
        if not path.exists():
            return None
        return JobState.model_validate_json(path.read_text(encoding="utf-8"))

    async def create(self, job: JobState) -> JobState:
        await self.save(job)
        return job
