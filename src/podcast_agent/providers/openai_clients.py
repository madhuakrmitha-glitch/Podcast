from pathlib import Path
from typing import TypeVar

from openai import AsyncOpenAI
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class OpenAITextProvider:
    """Vendor-neutral client for an OpenAI-compatible chat API."""

    def __init__(self, *, base_url: str, api_key: str, model: str):
        self.client = AsyncOpenAI(base_url=base_url, api_key=api_key or "not-configured")
        self.model = model

    async def generate(self, system: str, prompt: str, schema: type[T]) -> T:
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
        )
        return schema.model_validate_json(response.choices[0].message.content or "{}")


class OpenAISpeechProvider:
    """Vendor-neutral client for an OpenAI-compatible speech endpoint."""

    def __init__(self, *, base_url: str, api_key: str, model: str):
        self.client = AsyncOpenAI(base_url=base_url, api_key=api_key or "not-configured")
        self.model = model

    async def synthesize(self, text: str, voice: str, output: Path) -> Path:
        response = await self.client.audio.speech.create(model=self.model, voice=voice, input=text, response_format="wav")
        output.parent.mkdir(parents=True, exist_ok=True)
        await response.astream_to_file(output)
        return output
