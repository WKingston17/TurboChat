import io
import os

import app as app_module


def test_root(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "running" in r.json()["message"]


def test_status_reports_no_local_model(client):
    r = client.get("/status")
    assert r.status_code == 200


def test_cors_allows_dev_origin_only(client):
    ok = client.get("/", headers={"Origin": "http://localhost:5173"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    other = client.get("/", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in other.headers


def test_models_endpoint_without_models_dir(client):
    r = client.get("/models")
    assert r.status_code == 200
    assert isinstance(r.json()["models"], list)


def test_change_model_rejects_path_traversal(client):
    r = client.post("/change-model", params={"model_file": "../../etc/passwd"})
    assert r.status_code == 400


def test_set_serpapi_key_is_not_echoed(client):
    r = client.post("/set-serpapi-key", json={"api_key": "secret-key-1234567890"})
    assert r.status_code == 200
    assert "secret-key" not in r.text
    assert not os.path.exists("serpapi_available.txt")


def test_serpapi_key_not_persisted_to_disk(client, data_dir):
    client.post("/set-serpapi-key", json={"api_key": "another-secret-0987654321"})
    for root, _, files in os.walk(data_dir):
        for name in files:
            if name.endswith(".json"):
                with open(os.path.join(root, name), encoding="utf-8") as f:
                    assert "another-secret" not in f.read()


def test_set_serpapi_key_empty_is_400(client):
    r = client.post("/set-serpapi-key", json={"api_key": "   "})
    assert r.status_code == 400


def test_chat_with_search_without_key_is_400(client):
    app_module.model_info["serpapi_key"] = None
    r = client.post(
        "/chat-with-search",
        params={"search_query": "meteo"},
        json={"messages": [{"role": "user", "content": "salut"}]},
    )
    assert r.status_code == 400
