from fastapi.testclient import TestClient

from config import get_settings
from main import app


def test_diagnostics_requires_authentication(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, 'auth_mode', 'api_key')
    monkeypatch.setattr(settings, 'app_api_key', 'test-key')
    client = TestClient(app)

    assert client.get('/diagnostics').status_code == 401
    assert client.get('/diagnostics', headers={'X-API-Key': 'test-key'}).status_code == 200
    assert client.get('/health').status_code == 200
