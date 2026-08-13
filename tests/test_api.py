from fastapi.testclient import TestClient

from podcast_agent.api import create_app
from podcast_agent.schemas import Artifact, JobState, PodcastRequest


def test_request_validation_and_job_status(components):
    workflow, _, _, settings = components
    with TestClient(create_app(settings, workflow)) as client:
        assert client.post("/jobs", json={"topic": "x"}).status_code == 422
        response = client.post("/jobs", json={"topic": "A valid episode topic", "target_minutes": 1})
        assert response.status_code == 202
        job_id = response.json()["id"]
        assert client.get(f"/jobs/{job_id}").status_code == 200
        assert client.get("/jobs/missing").status_code == 404


def test_artifact_retrieval(components, tmp_path):
    workflow, _, _, settings = components
    episode = tmp_path / "episode.mp3"
    episode.write_bytes(b"audio")
    job = JobState(request=PodcastRequest(topic="Artifact retrieval test"), artifacts=[Artifact(name="episode.mp3", media_type="audio/mpeg", path=str(episode))])
    import asyncio
    asyncio.run(workflow.store.save(job))
    with TestClient(create_app(settings, workflow)) as client:
        response = client.get(f"/jobs/{job.id}/artifacts/episode.mp3")
        assert response.status_code == 200
        assert response.content == b"audio"
        assert client.get(f"/jobs/{job.id}/artifacts/unknown").status_code == 404
