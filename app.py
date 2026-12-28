"""Guestbook starter: FastAPI, with optional Postgres (DATABASE_URL) and Redis (REDIS_URL)."""

import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
import redis
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from store import MemoryStore, PostgresStore

log = logging.getLogger("uvicorn.error")

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
REDIS_URL = os.getenv("REDIS_URL", "").strip()
APP_NAME = os.getenv("APP_NAME", "Guestbook")
CACHE_KEY = "guestbook:recent"
CACHE_SECONDS = 30

store = PostgresStore(DATABASE_URL) if DATABASE_URL else MemoryStore()
cache = (
    redis.Redis.from_url(
        REDIS_URL, decode_responses=True, socket_timeout=2, socket_connect_timeout=2
    )
    if REDIS_URL
    else None
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.open()
    yield
    store.close()


app = FastAPI(title=APP_NAME, lifespan=lifespan)
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


def recent_messages() -> tuple[list[dict], str]:
    """Return the newest messages and where they came from. A broken cache never breaks the page."""
    if cache:
        try:
            if hit := cache.get(CACHE_KEY):
                return json.loads(hit), "cache"
        except redis.RedisError as err:
            log.warning("cache read failed: %s", type(err).__name__)
    messages = store.recent()
    if cache:
        try:
            cache.set(CACHE_KEY, json.dumps(messages), ex=CACHE_SECONDS)
        except redis.RedisError as err:
            log.warning("cache write failed: %s", type(err).__name__)
    return messages, "store"


def render(
    request: Request, status: int = 200, error: str = "", name: str = "", body: str = ""
) -> HTMLResponse:
    messages, source = [], "store"
    if status != 503:
        try:
            messages, source = recent_messages()
        except psycopg.Error as err:
            log.error("database unavailable: %s", type(err).__name__)
            status, error = 503, "The database is not reachable. Check DATABASE_URL."
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "app_name": APP_NAME,
            "messages": messages,
            "source": source,
            "storage": store.label,
            "cache_on": cache is not None,
            "error": error,
            "name": name,
            "body": body,
        },
        status_code=status,
    )


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return render(request)


@app.post("/messages", response_class=HTMLResponse)
def add_message(request: Request, name: str = Form(""), body: str = Form("")):
    name, body = name.strip(), body.strip()
    if not (0 < len(name) <= 60 and 0 < len(body) <= 500):
        error = "Enter a name (up to 60 characters) and a message (up to 500)."
        return render(request, 422, error, name, body)
    try:
        store.add(name, body)
    except psycopg.Error as err:
        log.error("could not save message: %s", type(err).__name__)
        return render(request, 503, "Your message was not saved. Please try again.", name, body)
    if cache:
        try:
            cache.delete(CACHE_KEY)
        except redis.RedisError as err:
            log.warning("cache clear failed: %s", type(err).__name__)
    return RedirectResponse("/", status_code=303)


@app.get("/api/messages")
def api_messages():
    try:
        return recent_messages()[0]
    except psycopg.Error as err:
        log.error("database unavailable: %s", type(err).__name__)
        raise HTTPException(503, "The database is not reachable.") from err


@app.get("/healthz")
def healthz():
    """Used by Seagit's health check. Does not call the database, so a database
    outage shows an error on the page instead of restarting the app."""
    return {"status": "ok"}
