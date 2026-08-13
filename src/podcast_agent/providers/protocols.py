from pathlib import Path
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

from podcast_agent.schemas import Source

T = TypeVar("T", bound=BaseModel)


class TextProvider(Protocol):
    async def generate(self, system: str, prompt: str, schema: type[T]) -> T: ...


class SearchProvider(Protocol):
    async def search(self, queries: list[str], limit: int) -> list[Source]: ...
    async def extract(self, url: str) -> str: ...


class SpeechProvider(Protocol):
    async def synthesize(self, text: str, voice: str, output: Path) -> Path: ...


class AudioProvider(Protocol):
    async def duration(self, path: Path) -> float: ...
    async def render(self, segments: list[Path], output: Path, pause_ms: int) -> Path: ...
