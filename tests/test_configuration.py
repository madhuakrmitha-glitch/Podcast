from podcast_agent.api import build_workflow
from podcast_agent.config import Settings
from podcast_agent.providers.openai_clients import OpenAISpeechProvider, OpenAITextProvider
from podcast_agent.providers.search import SearXNGSearchProvider, TavilySearchProvider


def test_provider_configuration_is_vendor_neutral(tmp_path):
    settings = Settings(data_dir=tmp_path, llm_base_url="http://llm.local/v1", llm_api_key="llm-key",
                        llm_model="local-chat", tts_base_url="http://tts.local/v1", tts_api_key="tts-key",
                        tts_model="local-speech", search_backend="searxng", searxng_url="http://search.local")
    workflow = build_workflow(settings)
    assert isinstance(workflow.llm, OpenAITextProvider)
    assert isinstance(workflow.tts, OpenAISpeechProvider)
    assert isinstance(workflow.search, SearXNGSearchProvider)
    assert workflow.llm.model == "local-chat"
    assert workflow.tts.model == "local-speech"


def test_tavily_backend_selection(tmp_path):
    workflow = build_workflow(Settings(data_dir=tmp_path, search_backend="tavily", tavily_api_key="key"))
    assert isinstance(workflow.search, TavilySearchProvider)
