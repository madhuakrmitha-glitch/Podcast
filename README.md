# Podcast Agent

A source-grounded podcast generation API built with FastAPI, Pydantic, AsyncIO, and vendor-neutral OpenAI-compatible text and speech clients. Work is persisted at every stage, audio remains addressable per segment, and factual claims are verified before speech is generated.

## Architecture

`PodcastWorkflow` executes explicit stages: research planning → collection → synthesis → outline → structured script → claim verification → speech planning → segment TTS → FFmpeg rendering → show notes → bounded duration correction. Source IDs flow from `sources.json` into research claims and factual script segments. Verification removes an unsupported segment unless the verifier supplies a sourced revision.

Provider protocols isolate text, search/extraction, speech, and audio. Choose hosted Tavily, or self-hosted SearXNG with Trafilatura extraction. OpenAI-compatible LLM/TTS endpoints are configured independently, so a compatible hosted or local vendor can be used without code changes. Job checkpoints and segment WAV files live in `PODCAST_DATA_DIR/<job-id>/`.

## Local setup

Requirements: Python 3.11+, FFmpeg/ffprobe, and either Tavily access or SearXNG. Copy `.env.example` to `.env`, then:

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e '.[test]'
uvicorn podcast_agent.api:app --reload
```

For hosted research set `PODCAST_SEARCH_BACKEND=tavily` and its API key. For self-hosting set `PODCAST_SEARCH_BACKEND=searxng` and `PODCAST_SEARXNG_URL`. Set the separate `LLM_*` and `TTS_*` base URL, API key, and model values for any OpenAI-compatible services. Never commit `.env`.

## API

```bash
curl -X POST http://localhost:8000/jobs -H 'content-type: application/json' \
  -d '{"topic":"How urban forests cool cities","target_minutes":8,"voice":"alloy"}'
curl http://localhost:8000/jobs/JOB_ID
curl -X POST http://localhost:8000/jobs/JOB_ID/resume
curl -OJ http://localhost:8000/jobs/JOB_ID/artifacts/episode.mp3
curl -X POST http://localhost:8000/jobs/JOB_ID/segments/SEGMENT_ID/regenerate \
  -H 'content-type: application/json' -d '{"text":"A corrected reading."}'
```

Completed jobs expose `episode.mp3`, `script.json`, `show_notes.md`, and `sources.json`. HTTP generation returns 202 and continues in an application task; production deployments should replace this in-process runner with a durable queue while retaining the file-store/workflow boundary. A failed job records its last stage and error; its JSON, sources, scripts, and completed WAVs remain inspectable. The resume endpoint deterministically reruns a failed job (reusing its stable job directory), while the segment endpoint selectively regenerates a WAV.

## Safety and attribution

Only use stock voices or voices for which explicit, documented consent exists. Do not impersonate people, and disclose synthetic narration. The `Voice.consent_confirmed` field supports an upstream consent registry; deployments should enforce that registry before accepting custom voice IDs. Factual segments retain source IDs, unsupported claims are rejected or replaced with a cited revision before TTS, and show notes include source links. Operators remain responsible for copyright, privacy, factual review, and provider policies.

## Deployment

Build a Python 3.11 container, install FFmpeg, install this package, mount persistent storage at `PODCAST_DATA_DIR`, provide secrets through the platform secret manager, and run `uvicorn podcast_agent.api:app --host 0.0.0.0 --port 8000`. Use one API replica with the built-in runner; for horizontal scaling, connect a durable worker queue and shared object storage. Add authentication, rate limits, HTTPS, observability, retention policies, and readiness checks before exposing the service.

## Tests

`pytest` uses deterministic fakes: it requires no network, paid API, downloaded model, or FFmpeg process.
