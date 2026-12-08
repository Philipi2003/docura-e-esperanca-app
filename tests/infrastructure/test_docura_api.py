from docura_api import DocuraApiClient


def test_browser_api_url_uses_configured_backend_instead_of_static_host(
    monkeypatch,
):
    monkeypatch.setenv(
        "DOCURA_DE_ESPERANCA_API_URL",
        "https://docura-e-esperanca-app.web.app/",
    )

    url = DocuraApiClient._url(
        "/profile",
        is_browser=True,
        query=None,
    )

    assert url == "https://docura-e-esperanca-app.web.app/api/v1/profile"


def test_browser_api_url_stays_relative_without_backend_override(monkeypatch):
    monkeypatch.delenv("DOCURA_DE_ESPERANCA_API_URL", raising=False)
    monkeypatch.delenv("MAPHI_API_URL", raising=False)

    url = DocuraApiClient._url(
        "/profile",
        is_browser=True,
        query=None,
    )

    assert url == "/api/v1/profile"
