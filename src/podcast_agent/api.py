import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import FileResponse

from podcast_agent.config import Settings
from podcast_agent.providers.audio import FFmpegAudioProvider
from podcast_agent.providers.openai_clients import OpenAISpeechProvider, OpenAITextProvider
from podcast_agent.providers.search import SearXNGSearchProvider, TavilySearchProvider
from podcast_agent.schemas import JobState, PodcastRequest, SegmentRegeneration
from podcast_agent.store import FileJobStore
from podcast_agent.workflow import PodcastWorkflow


def build_workflow(settings: Settings) -> PodcastWorkflow:
    search = (TavilySearchProvider(settings.tavily_api_key) if settings.search_backend == "tavily"
              else SearXNGSearchProvider(settings.searxng_url))
    return PodcastWorkflow(
        llm=OpenAITextProvider(base_url=settings.llm_base_url, api_key=settings.llm_api_key, model=settings.llm_model),
        search=search,
        tts=OpenAISpeechProvider(base_url=settings.tts_base_url, api_key=settings.tts_api_key, model=settings.tts_model),
        audio=FFmpegAudioProvider(settings.ffmpeg), store=FileJobStore(settings.data_dir), settings=settings,
    )


def create_app(settings: Settings | None = None, workflow: PodcastWorkflow | None = None) -> FastAPI:
    settings = settings or Settings()
    workflow = workflow or build_workflow(settings)
    tasks: set[asyncio.Task] = set()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        yield

    app = FastAPI(title="Podcast Agent", version="0.1.0", lifespan=lifespan)
    app.state.workflow, app.state.tasks = workflow, tasks

    @app.post("/jobs", response_model=JobState, status_code=status.HTTP_202_ACCEPTED)
    async def create_job(request: PodcastRequest) -> JobState:
        job = await workflow.store.create(JobState(request=request))
        task = asyncio.create_task(workflow.run(job), name=f"podcast-{job.id}")
        tasks.add(task)
        task.add_done_callback(tasks.discard)
        return job

    @app.get("/jobs/{job_id}", response_model=JobState)
    async def get_job(job_id: str) -> JobState:
        job = await workflow.store.load(job_id)
        if not job:
            raise HTTPException(404, "job not found")
        return job

    @app.post("/jobs/{job_id}/resume", response_model=JobState, status_code=202)
    async def resume_job(job_id: str) -> JobState:
        job = await workflow.store.load(job_id)
        if not job:
            raise HTTPException(404, "job not found")
        if job.status.value == "running":
            raise HTTPException(409, "job is already running")
        job.error = None
        task = asyncio.create_task(workflow.run(job), name=f"podcast-{job.id}-resume")
        tasks.add(task)
        task.add_done_callback(tasks.discard)
        return job

    @app.get("/jobs/{job_id}/artifacts/{name}")
    async def get_artifact(job_id: str, name: str) -> FileResponse:
        job = await workflow.store.load(job_id)
        artifact = next((a for a in job.artifacts if a.name == name), None) if job else None
        if not artifact or not Path(artifact.path).is_file():
            raise HTTPException(404, "artifact not found")
        return FileResponse(artifact.path, media_type=artifact.media_type, filename=artifact.name)

    @app.post("/jobs/{job_id}/segments/{segment_id}/regenerate", status_code=202)
    async def regenerate(job_id: str, segment_id: str, request: SegmentRegeneration) -> dict[str, str]:
        job = await workflow.store.load(job_id)
        if not job:
            raise HTTPException(404, "job not found")
        try:
            path = await workflow.regenerate_segment(job, segment_id, request.text)
        except KeyError:
            raise HTTPException(404, "segment not found") from None
        return {"segment_id": segment_id, "path": str(path)}

    return app


app = create_app()
