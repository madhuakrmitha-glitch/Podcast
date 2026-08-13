import pytest

from podcast_agent.config import Settings
from podcast_agent.store import FileJobStore
from podcast_agent.workflow import PodcastWorkflow
from tests.fakes import FakeAudio, FakeLLM, FakeSearch, FakeTTS


@pytest.fixture
def components(tmp_path):
    settings = Settings(data_dir=tmp_path, max_duration_corrections=2)
    tts, audio = FakeTTS(), FakeAudio([60, 60, 60])
    workflow = PodcastWorkflow(llm=FakeLLM(), search=FakeSearch(), tts=tts, audio=audio,
                               store=FileJobStore(tmp_path), settings=settings)
    return workflow, tts, audio, settings
