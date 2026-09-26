"""Consumer contract for the pinned canonical retrieval dependency."""

from __future__ import annotations

from open_web_retrieval import JinaReaderAdapter, __version__
from open_web_retrieval.client import OpenWebRetrievalClient
from open_web_retrieval.models import SearchQuery


def test_pinned_retrieval_exposes_approved_keyless_providers() -> None:
    assert __version__ == "0.12.0"
    query = SearchQuery(
        query="causal process observations",
        providers=("hackernews", "arxiv", "openalex"),
    )
    assert tuple(query.providers) == ("hackernews", "arxiv", "openalex")

    with OpenWebRetrievalClient(
        enable_hackernews=True,
        enable_arxiv=True,
        enable_openalex=True,
    ) as client:
        assert set(client.adapters.adapters) == {"hackernews", "arxiv", "openalex"}


def test_pinned_retrieval_accepts_opt_in_reddit_without_credentials_at_import() -> None:
    query = SearchQuery(
        query="practitioner accounts of causal process observations",
        providers=("reddit",),
    )

    assert tuple(query.providers) == ("reddit",)


def test_pinned_retrieval_exposes_opt_in_reader_without_enabling_it() -> None:
    assert JinaReaderAdapter.provider_name == "jina_reader"

    with OpenWebRetrievalClient(enable_hackernews=True) as client:
        assert client.fetcher._enable_jina_fallback is False
