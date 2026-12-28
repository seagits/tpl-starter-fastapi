"""Runs with memory storage by default. Set DATABASE_URL and REDIS_URL to test against real services."""

import uuid

import pytest
from fastapi.testclient import TestClient

import app as guestbook


@pytest.fixture(scope="module")
def client():
    with TestClient(guestbook.app) as c:
        yield c


def test_health(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_message_is_saved_and_escaped(client):
    client.get("/")  # fills the cache, so this also proves that posting clears it
    text = f"<b>{uuid.uuid4()}</b>"
    res = client.post("/messages", data={"name": "Ada", "body": text}, follow_redirects=False)
    assert res.status_code == 303
    page = client.get("/").text
    assert text not in page
    assert text.replace("<", "&lt;").replace(">", "&gt;") in page
    assert client.get("/api/messages").json()[0]["body"] == text


@pytest.mark.parametrize("form", [{}, {"name": " ", "body": "x"}, {"name": "a", "body": "x" * 501}])
def test_bad_input_is_refused(client, form):
    res = client.post("/messages", data=form)
    assert res.status_code == 422
    assert "Enter a name" in res.text


def test_cache_is_used_when_configured(client):
    if not guestbook.cache:
        pytest.skip("REDIS_URL not set")
    guestbook.cache.delete(guestbook.CACHE_KEY)
    assert guestbook.recent_messages()[1] == "store"
    assert guestbook.recent_messages()[1] == "cache"
