import asyncio
import json
import logging
import sqlite3
import time
from contextlib import closing

import aiohttp
from aiohttp import web
from multidict import CIMultiDict
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from yarl import URL

import metrics
import storage


UPSTREAM = web.AppKey("upstream", str)
DATABASE = web.AppKey("database", str)
MODEL = web.AppKey("model", str)
SESSION = web.AppKey("session", aiohttp.ClientSession)
HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "proxy-connection",
    "te", "trailer", "transfer-encoding", "upgrade", "host", "content-length", "content-encoding",
}


def forward_headers(headers) -> CIMultiDict:
    excluded = HOP_HEADERS | {
        name.strip().lower() for value in headers.getall("Connection", []) for name in value.split(",")
    }
    return CIMultiDict((key, value) for key, value in headers.items() if key.lower() not in excluded)


def json_object(data: bytes | bytearray) -> dict:
    try:
        result = json.loads(data)
    except ValueError:
        return {}
    return result if isinstance(result, dict) else {}


async def forward_body(
    upstream: aiohttp.ClientResponse, downstream: web.StreamResponse, observe: bool, final: dict
) -> None:
    if observe and upstream.content_type != "application/x-ndjson":
        body = await upstream.read()
        final.update(json_object(body))
        await downstream.write(body)
        return

    pending = bytearray()
    async for chunk in upstream.content.iter_any():
        if observe:
            pending.extend(chunk)
            if b"\n" in pending:
                complete, _, pending = pending.rpartition(b"\n")
                result = json_object(complete.rstrip().rsplit(b"\n", 1)[-1])
                if result.get("done") is True:
                    final.update(result)
        await downstream.write(chunk)
    if observe and pending.strip():
        result = json_object(pending)
        if result.get("done") is True:
            final.update(result)


def store_result(path: str, model: str, timestamp: float, measurements: dict, status: str) -> None:
    try:
        with closing(storage.open_database(path)) as connection:
            storage.record_collection(
                connection, f"ollama-live/{model}", timestamp, measurements,
                None if status == "success" else status,
            )
    except sqlite3.Error:
        logging.exception("Could not store terminal dashboard measurement")


async def proxy(request: web.Request) -> web.StreamResponse:
    body = await request.read()
    inference = request.method == "POST" and request.path in ("/api/chat", "/api/generate")
    model = json_object(body).get("model") if inference else None
    if not isinstance(model, str) or not model:
        model = request.app[MODEL]

    headers = forward_headers(request.headers)
    headers["Accept-Encoding"] = "identity"
    response = None
    final = {}
    status = "error"
    try:
        async with request.app[SESSION].request(
            request.method, URL(request.app[UPSTREAM] + request.raw_path, encoded=True),
            data=body, headers=headers, allow_redirects=False,
        ) as upstream:
            response = web.StreamResponse(status=upstream.status, headers=forward_headers(upstream.headers))
            await response.prepare(request)
            await forward_body(upstream, response, inference and 200 <= upstream.status < 300, final)
            await response.write_eof()
            return response
    except asyncio.CancelledError:
        status = "cancelled"
        raise
    except (aiohttp.ClientError, TimeoutError) as error:
        if response is not None and response.prepared:
            raise  # An incomplete streamed response must terminate the connection.
        logging.warning("Ollama upstream unavailable: %s", type(error).__name__)
        return web.json_response({"error": "Ollama upstream unavailable"}, status=504 if isinstance(error, TimeoutError) else 502)
    except ConnectionError:
        status = "cancelled"
        raise
    finally:
        if inference:
            if final.get("done") is True:
                status = "success"
            measurements = metrics.observe(model, final) if status == "success" else {}
            metrics.REQUESTS.labels(model, status).inc()
            if measurements:
                logging.info("%s: %s", model, measurements)
            await asyncio.to_thread(store_result, request.app[DATABASE], model, time.time(), measurements, status)


async def metrics_handler(request: web.Request) -> web.Response:
    return web.Response(body=generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


async def health_handler(request: web.Request) -> web.Response:
    return web.json_response({"status": "ok"})


async def upstream_session(app: web.Application):
    timeout = aiohttp.ClientTimeout(total=None, sock_connect=10)
    async with aiohttp.ClientSession(timeout=timeout, cookie_jar=aiohttp.DummyCookieJar()) as session:
        app[SESSION] = session
        yield


def create_app(upstream_url: str, db_path: str, model: str) -> web.Application:
    app = web.Application(client_max_size=0)
    app[UPSTREAM] = upstream_url.rstrip("/")
    app[DATABASE] = db_path
    app[MODEL] = model
    with closing(storage.open_database(db_path)):
        pass
    metrics.initialize_model(model)
    app.cleanup_ctx.append(upstream_session)
    app.router.add_get("/health", health_handler)
    app.router.add_get("/metrics", metrics_handler)
    app.router.add_route("*", "/{path:.*}", proxy)
    return app


def run(upstream_url: str, db_path: str, model: str) -> None:
    web.run_app(create_app(upstream_url, db_path, model), host="0.0.0.0", port=8080, handler_cancellation=True)
