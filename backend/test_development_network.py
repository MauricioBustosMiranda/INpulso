from fastapi.testclient import TestClient
from app.main import app


def test_development_network_rejects_other_networks(monkeypatch):
    monkeypatch.setenv('INPULSO_DEV_NETWORK', '192.168.10.20/24')
    with TestClient(app, client=('203.0.113.10', 1234)) as client:
        response = client.get('/api/v1/me')
    assert response.status_code == 403
    assert response.json()['detail'] == 'Acceso restringido a la red de desarrollo'


def test_development_network_allows_local_authentication_check(monkeypatch):
    monkeypatch.setenv('INPULSO_DEV_NETWORK', '192.168.10.20/24')
    for address in ('192.168.10.21', '127.0.0.1'):
        with TestClient(app, client=(address, 1234)) as client:
            assert client.get('/api/v1/me').status_code == 401
