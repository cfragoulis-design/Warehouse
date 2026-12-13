from fastapi.testclient import TestClient

from app.app import app
from app.templating import inject_robots_meta

ROBOTS_TAG = "noindex, nofollow"
ROBOTS_TXT = "User-agent: *\nAllow: /\n"
ROBOTS_META = '<meta name="robots" content="noindex, nofollow">'


def test_inject_robots_meta_targets_full_documents_only() -> None:
    document = b"<!doctype html><html><head><title>Login</title></head><body>ok</body></html>"
    tagged = inject_robots_meta(document)
    assert ROBOTS_META.encode() in tagged
    assert tagged.endswith(b"</html>")
    assert inject_robots_meta(tagged) == tagged
    assert inject_robots_meta(b'{"ok": true}') == b'{"ok": true}'


def test_http_responses_carry_noindex_and_robots_txt_allows_crawling() -> None:
    with TestClient(app) as client:
        root = client.get("/", follow_redirects=False)
        login = client.get("/login")
        health = client.get("/health")
        robots = client.get("/robots.txt")
        static_script = client.get("/static/js/datetime.js")

    assert root.status_code == 303
    assert root.headers["location"] == "/dashboard"
    assert login.status_code == 200
    assert health.status_code == 200
    assert health.json() == {"ok": True}
    assert static_script.status_code == 200

    for response in (root, login, health, robots, static_script):
        assert response.headers["x-robots-tag"] == ROBOTS_TAG

    assert ROBOTS_META in login.text
    assert "Σύνδεση · Sklavounos Warehouse" in login.text
    assert "Created by Christos Fragoulis" in login.text
    assert robots.headers["content-type"].startswith("text/plain")
    assert robots.text == ROBOTS_TXT
    assert "Disallow" not in robots.text
    assert "User-agent: *" in robots.text
    assert "Allow: /" in robots.text
