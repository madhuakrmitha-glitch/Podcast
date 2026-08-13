import json
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel

from podcast_agent.config import Settings
from podcast_agent.providers import AudioProvider, SearchProvider, SpeechProvider, TextProvider
from podcast_agent.schemas import (
    Artifact, JobState, JobStatus, LLMResearchPlan, LLMScript, Outline,
    ResearchBrief, ScriptSegment, Source, VerificationResult,
)
from podcast_agent.store import FileJobStore


class VerificationBatch(BaseModel):
    results: list[VerificationResult]


class Notes(BaseModel):
    markdown: str


class PodcastWorkflow:
    """Explicit, checkpointed orchestration; providers contain all external I/O."""

    STAGES = ("research_planning", "source_collection", "research_synthesis", "outline_generation",
              "script_generation", "claim_verification", "speech_planning", "segment_tts",
              "ffmpeg_rendering", "show_notes", "duration_correction")

    def __init__(self, *, llm: TextProvider, search: SearchProvider, tts: SpeechProvider,
                 audio: AudioProvider, store: FileJobStore, settings: Settings):
        self.llm, self.search, self.tts, self.audio = llm, search, tts, audio
        self.store, self.settings = store, settings

    async def _stage(self, job: JobState, name: str) -> None:
        job.stage = name
        job.updated_at = datetime.now(timezone.utc)
        await self.store.save(job)

    async def run(self, job: JobState) -> JobState:
        job.status = JobStatus.running
        directory = self.store.directory(job.id)
        try:
            await self._stage(job, "research_planning")
            plan = await self.llm.generate("Return focused research queries as JSON.", job.request.model_dump_json(), LLMResearchPlan)
            await self._stage(job, "source_collection")
            sources = await self.search.search(plan.queries, job.request.max_sources)
            if not sources:
                raise ValueError("research returned no sources")
            await self._stage(job, "research_synthesis")
            brief = await self.llm.generate("Synthesize only supplied sources. Every claim must cite source_ids.", self._source_prompt(sources), ResearchBrief)
            self._validate_claim_sources(brief, sources)
            await self._stage(job, "outline_generation")
            outline = await self.llm.generate("Create a concise podcast outline as JSON.", brief.model_dump_json(), Outline)
            await self._stage(job, "script_generation")
            script = await self.llm.generate("Write structured segments. Factual segments must retain source_ids.", outline.model_dump_json() + brief.model_dump_json(), LLMScript)
            await self._stage(job, "claim_verification")
            verification = await self.llm.generate("Verify every factual segment against sources; revise unsupported claims or mark unsupported.", script.model_dump_json() + self._source_prompt(sources), VerificationBatch)
            job.segments = self._verified(script.segments, verification, sources)
            if not job.segments:
                raise ValueError("no supported script segments remain")
            await self._stage(job, "speech_planning")
            for segment in job.segments:
                segment.estimated_seconds = len(segment.text.split()) / 2.5
            await self.store.save(job)
            await self._stage(job, "segment_tts")
            wavs = await self._synthesize(job, directory)
            await self._stage(job, "ffmpeg_rendering")
            episode = await self.audio.render(wavs, directory / "episode.mp3", self.settings.pause_ms)
            await self._stage(job, "show_notes")
            notes = await self.llm.generate("Write Markdown show notes with source links.", script.model_dump_json() + self._source_prompt(sources), Notes)
            (directory / "show_notes.md").write_text(notes.markdown, encoding="utf-8")
            self._write_json(directory / "script.json", [s.model_dump(mode="json") for s in job.segments])
            self._write_json(directory / "sources.json", [s.model_dump(mode="json") for s in sources])
            await self._stage(job, "duration_correction")
            await self._correct_duration(job, wavs, episode)
            job.artifacts = [
                Artifact(name="episode.mp3", media_type="audio/mpeg", path=str(episode)),
                Artifact(name="script.json", media_type="application/json", path=str(directory / "script.json")),
                Artifact(name="show_notes.md", media_type="text/markdown", path=str(directory / "show_notes.md")),
                Artifact(name="sources.json", media_type="application/json", path=str(directory / "sources.json")),
            ]
            job.status, job.stage = JobStatus.completed, "completed"
        except Exception as exc:
            job.status, job.stage, job.error = JobStatus.failed, "failed", f"{type(exc).__name__}: {exc}"
        await self.store.save(job)
        return job

    async def regenerate_segment(self, job: JobState, segment_id: str, text: str | None = None) -> Path:
        segment = next((s for s in job.segments if s.id == segment_id), None)
        if not segment:
            raise KeyError(segment_id)
        if text is not None:
            segment.text = text
        path = self.store.directory(job.id) / "segments" / f"{segment.id}.wav"
        await self.tts.synthesize(segment.text, job.request.voice, path)
        await self.store.save(job)
        return path

    async def _synthesize(self, job: JobState, directory: Path) -> list[Path]:
        paths = []
        for segment in job.segments:
            path = directory / "segments" / f"{segment.id}.wav"
            paths.append(await self.tts.synthesize(segment.text, job.request.voice, path))
        return paths

    async def _correct_duration(self, job: JobState, wavs: list[Path], episode: Path) -> None:
        target = job.request.target_minutes * 60
        attempts = 0
        duration = await self.audio.duration(episode)
        while attempts < self.settings.max_duration_corrections and abs(duration - target) / target > 0.15:
            attempts += 1
            # Rendering pauses is deterministic; script revision is deliberately not hidden here.
            pause = max(0, round(self.settings.pause_ms * min(2, target / max(duration, 1))))
            await self.audio.render(wavs, episode, pause)
            duration = await self.audio.duration(episode)
        job.metadata.update(duration_seconds=duration, duration_corrections=attempts)

    @staticmethod
    def _verified(segments: list[ScriptSegment], batch: VerificationBatch, sources: list[Source]) -> list[ScriptSegment]:
        valid_ids = {s.id for s in sources}
        results = {r.segment_id: r for r in batch.results}
        accepted = []
        for segment in segments:
            if not segment.factual:
                accepted.append(segment)
                continue
            result = results.get(segment.id)
            if not result or not result.supported or not set(result.source_ids or segment.source_ids) <= valid_ids:
                if result and result.revised_text and result.source_ids and set(result.source_ids) <= valid_ids:
                    segment.text, segment.source_ids = result.revised_text, result.source_ids
                    accepted.append(segment)
                continue
            segment.source_ids = result.source_ids or segment.source_ids
            accepted.append(segment)
        return accepted

    @staticmethod
    def _validate_claim_sources(brief: ResearchBrief, sources: list[Source]) -> None:
        valid = {s.id for s in sources}
        if any(not set(c.source_ids) <= valid for c in brief.claims):
            raise ValueError("research brief references unknown sources")

    @staticmethod
    def _source_prompt(sources: list[Source]) -> str:
        return json.dumps([s.model_dump(mode="json") for s in sources])

    @staticmethod
    def _write_json(path: Path, value: object) -> None:
        path.write_text(json.dumps(value, indent=2), encoding="utf-8")
