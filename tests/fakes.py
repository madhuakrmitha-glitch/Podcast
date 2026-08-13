import json
from pathlib import Path

from podcast_agent.schemas import Source


class FakeLLM:
    async def generate(self, system, prompt, schema):
        name = schema.__name__
        values = {
            "LLMResearchPlan": {"queries": ["test query"]},
            "ResearchBrief": {"summary": "A sourced summary.", "claims": [{"text": "The fact is true.", "source_ids": ["src_one"]}]},
            "Outline": {"title": "Episode", "items": [{"title": "Fact", "purpose": "Explain", "claim_ids": [0]}]},
            "LLMScript": {"segments": [
                {"id": "supported", "text": "The sourced fact is true.", "source_ids": ["src_one"]},
                {"id": "bad", "text": "An invented statistic.", "source_ids": ["src_missing"]},
                {"id": "intro", "text": "Welcome to the show.", "factual": False},
            ]},
            "VerificationBatch": {"results": [
                {"segment_id": "supported", "supported": True, "source_ids": ["src_one"]},
                {"segment_id": "bad", "supported": False, "reason": "No evidence"},
            ]},
            "Notes": {"markdown": "# Episode\n\n[Source](https://example.com)"},
        }
        return schema.model_validate(values[name])


class FakeSearch:
    async def search(self, queries, limit):
        return [Source(id="src_one", title="Source", url="https://example.com", content="The fact is true.")]

    async def extract(self, url):
        return "The fact is true."


class FakeTTS:
    def __init__(self):
        self.texts = []

    async def synthesize(self, text, voice, output):
        self.texts.append(text)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"RIFF-fake")
        return output


class FakeAudio:
    def __init__(self, durations=None):
        self.durations = iter(durations or [60])
        self.renders = 0

    async def duration(self, path):
        return next(self.durations, 60)

    async def render(self, segments, output, pause_ms):
        self.renders += 1
        output.write_bytes(b"fake-mp3")
        return output
