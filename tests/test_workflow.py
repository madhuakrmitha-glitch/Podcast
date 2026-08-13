import json

import pytest

from podcast_agent.schemas import JobState, JobStatus, PodcastRequest


@pytest.mark.asyncio
async def test_workflow_creates_contract_artifacts_and_filters_unsupported_claim(components):
    workflow, tts, _, _ = components
    job = JobState(request=PodcastRequest(topic="A sufficiently detailed topic", target_minutes=1))
    await workflow.store.create(job)
    result = await workflow.run(job)

    assert result.status == JobStatus.completed
    assert {a.name for a in result.artifacts} == {"episode.mp3", "script.json", "show_notes.md", "sources.json"}
    assert [s.id for s in result.segments] == ["supported", "intro"]
    assert "invented" not in " ".join(tts.texts)
    script = json.loads((workflow.store.directory(job.id) / "script.json").read_text())
    assert script[0]["source_ids"] == ["src_one"]


@pytest.mark.asyncio
async def test_duration_correction_is_bounded(components):
    workflow, _, audio, _ = components
    job = JobState(request=PodcastRequest(topic="Duration correction bounds", target_minutes=10))
    await workflow.store.create(job)
    result = await workflow.run(job)
    assert result.metadata["duration_corrections"] == 2
    assert audio.renders == 3  # initial render plus at most two corrections
