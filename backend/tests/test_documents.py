import app as app_module


def test_document_traversal_is_refused(client):
    for path in ["../../app.py", "%2e%2e/%2e%2e/app.py", "..%2f..%2fconfig.py"]:
        r = client.get(f"/api/documents/{path}")
        assert r.status_code in (403, 404), path
        assert "TURBOCHAT_DATA_DIR" not in r.text


def test_document_absolute_path_is_refused(client):
    r = client.get("/api/documents//etc/passwd")
    assert r.status_code in (403, 404)
    assert "root:" not in r.text


def test_document_inside_dir_is_served(client, data_dir):
    import os

    p = os.path.join(data_dir, "documents", "visible.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write("bonjour")
    r = client.get("/api/documents/visible.txt")
    assert r.status_code == 200
    assert r.text == "bonjour"


def test_html_document_is_served_as_text(client, data_dir):
    import os

    p = os.path.join(data_dir, "documents", "page.html")
    with open(p, "w", encoding="utf-8") as f:
        f.write("<script>alert(1)</script>")
    r = client.get("/api/documents/page.html")
    assert r.headers["content-type"].startswith("text/plain")


def test_symlink_escape_is_refused(client, data_dir, tmp_path):
    import os

    target = tmp_path / "outside.txt"
    target.write_text("secret")
    link = os.path.join(data_dir, "documents", "link.txt")
    os.symlink(target, link)
    r = client.get("/api/documents/link.txt")
    assert r.status_code == 403
