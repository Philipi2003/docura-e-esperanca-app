import os

import app_config


def test_loads_public_firebase_settings_from_functions_env(tmp_path, monkeypatch):
    functions_dir = tmp_path / "functions"
    functions_dir.mkdir()
    env_path = functions_dir / ".env"
    env_path.write_text(
        "DOCURA_DE_ESPERANCA_FIREBASE_API_KEY=\"test-api-key\"\n"
        "DOCURA_DE_ESPERANCA_AUTH_DOMAIN=\"test.firebaseapp.com\"\n"
        "DOCURA_DE_ESPERANCA_PROJECT_ID=\"test-project\"\n"
        "FCM_VAPID_KEY=\"test-vapid-key\"\n"
        "SUPABASE_DB_URL: postgres://server-secret\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(app_config, "FUNCTIONS_ENV_PATH", env_path)
    monkeypatch.setattr(app_config, "ENV_PATHS", (env_path,))
    for key in (
        "FIREBASE_API_KEY",
        "AUTH_DOMAIN",
        "PROJECT_ID",
        "FCM_VAPID_KEY",
        "SUPABASE_DB_URL",
    ):
        monkeypatch.delenv(key, raising=False)

    app_config._load_env_file()

    assert os.environ["FIREBASE_API_KEY"] == "test-api-key"
    assert os.environ["AUTH_DOMAIN"] == "test.firebaseapp.com"
    assert os.environ["PROJECT_ID"] == "test-project"
    assert os.environ["FCM_VAPID_KEY"] == "test-vapid-key"
    assert "SUPABASE_DB_URL" not in os.environ


def test_firebase_web_config_contains_only_configured_values(monkeypatch):
    monkeypatch.setattr(app_config, "FIREBASE_API_KEY", "public-key")
    monkeypatch.setattr(app_config, "AUTH_DOMAIN", "test.firebaseapp.com")
    monkeypatch.setattr(app_config, "PROJECT_ID", "test-project")
    monkeypatch.setattr(app_config, "STORAGE_BUCKET", "")
    monkeypatch.setattr(app_config, "MESSAGING_SENDER_ID", "123")
    monkeypatch.setattr(app_config, "APP_ID", "app-id")
    monkeypatch.setattr(app_config, "MEASUREMENT_ID", "")

    assert app_config.firebase_web_config() == {
        "apiKey": "public-key",
        "authDomain": "test.firebaseapp.com",
        "projectId": "test-project",
        "messagingSenderId": "123",
        "appId": "app-id",
    }
