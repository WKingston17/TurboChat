import io

import app as app_module
from rag import SimpleEmbeddings


def upload(client, name, content, collection="tests-rag"):
    return client.post(
        "/rag/upload",
        data={"collection_name": collection},
        files={"file": (name, io.BytesIO(content), "text/plain")},
    )


def test_invalid_collection_name_is_rejected(client):
    r = client.post("/rag/collections/..%2Fetc")
    assert r.status_code in (404, 422)
    r = client.post("/rag/collections/a")
    assert r.status_code == 422


def test_upload_rejects_unknown_extension(client):
    r = upload(client, "payload.exe", b"MZ")
    assert r.status_code == 415


def test_upload_rejects_oversized_file(client, monkeypatch):
    monkeypatch.setattr(app_module, "MAX_UPLOAD_BYTES", 10)
    r = upload(client, "grand.txt", b"x" * 100)
    assert r.status_code == 413


def test_upload_neutralises_filename(client, data_dir):
    import os

    r = upload(client, "../../evil.txt", b"contenu anodin")
    assert r.status_code == 200
    assert not os.path.exists(os.path.join(data_dir, "..", "evil.txt"))
    names = os.listdir(os.path.join(data_dir, "documents"))
    assert any(n.endswith("_evil.txt") for n in names)


def test_upload_then_query_roundtrip(client):
    texte = (
        "La photosynthese permet aux plantes de transformer la lumiere en energie. "
        "Elle se deroule dans les chloroplastes."
    ).encode()
    assert upload(client, "bio.txt", texte).status_code == 200
    assert upload(client, "histoire.txt", b"La revolution francaise commence en 1789.").status_code == 200
    r = client.post(
        "/rag/query",
        json={"query": "photosynthese chloroplastes", "collection_name": "tests-rag", "top_k": 2},
    )
    assert r.status_code == 200
    contexts = r.json()["contexts"]
    assert contexts and "photosynthese" in contexts[0]


def test_embeddings_are_deterministic_and_lexical():
    e = SimpleEmbeddings()
    a = e.embed_query("la photosynthese des plantes")
    assert a == e.embed_query("la photosynthese des plantes")
    b = e.embed_query("photosynthese plantes")
    c = e.embed_query("football match ligue")
    dot = lambda u, v: sum(x * y for x, y in zip(u, v))
    assert dot(a, b) > dot(a, c)
