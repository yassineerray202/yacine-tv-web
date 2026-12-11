from __future__ import annotations

import base64
import json
import os
import re
import secrets
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin

import requests
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse

BASE_KEY = os.getenv("YACINE_RESPONSE_KEY", "c!xZj+N9&G@Ev@vw")
DEFAULT_BASES = [
    # Additional API host discovered in the uploaded Yacine TV Black v3.4 APK.
    "https://def33.ycnapi.com/api",
    "https://def11.ycnapi.com/api",
    "https://deft.yacinelive.com/api",
    "https://def.yacinelive.com/api",
    "https://v3.yacinelive.com/api",
    "https://v31.yacinelive.com/api",
    "http://ver3.yacinelive.com/api",
]
configured_base = os.getenv("YACINE_API_BASE_URL", "").strip().rstrip("/")
fallbacks = [x.strip().rstrip("/") for x in os.getenv("YACINE_API_FALLBACKS", ",".join(DEFAULT_BASES)).split(",") if x.strip()]
API_BASES = ([configured_base] if configured_base else []) + [x for x in fallbacks if x != configured_base]
TIMEOUT = float(os.getenv("YACINE_API_TIMEOUT", "15"))
TOKEN_TTL = int(os.getenv("PLAYBACK_TOKEN_TTL", "3600"))

session = requests.Session()
session.headers.update({"User-Agent": "okhttp/4.12.0", "Accept": "application/json"})

@dataclass
class PlaybackTarget:
    url: str
    headers: dict[str, str]
    expires_at: float

playback_targets: dict[str, PlaybackTarget] = {}
active_base: str | None = None

def decode_response(body: str, timestamp: str) -> dict[str, Any]:
    encrypted = base64.b64decode(body.strip(), validate=True)
    key = (BASE_KEY + timestamp).encode("utf-8")
    if not key:
        raise ValueError("Empty response key")
    decoded = bytes(value ^ key[index % len(key)] for index, value in enumerate(encrypted))
    result = json.loads(decoded.decode("utf-8"))
    if not isinstance(result, dict):
        raise ValueError("Unexpected API response format")
    return result

def api_request(path: str) -> dict[str, Any]:
    global active_base
    errors: list[str] = []
    bases = ([active_base] if active_base else []) + [base for base in API_BASES if base != active_base]
    for base in bases:
        try:
            response = session.get(f"{base}/{path.lstrip('/')}", timeout=TIMEOUT)
            response.raise_for_status()
            timestamp = response.headers.get("t") or str(int(time.time()))
            payload = decode_response(response.text, timestamp)
            active_base = base
            return payload
        except Exception as exc:
            errors.append(f"{base}: {type(exc).__name__}: {str(exc)[:180]}")
    raise HTTPException(
        status_code=502,
        detail="Yacine upstream API is unavailable or returned an unreadable response. "
               + ("Tried " + ", ".join(errors) if errors else ""),
    )

def data_list(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        values = payload
    elif isinstance(payload, dict):
        values = payload.get("data") or []
    else:
        values = []
    return [item for item in values if isinstance(item, dict)]

def clean_headers(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    blocked = {"host", "content-length", "connection", "transfer-encoding"}
    return {
        str(key): str(value)
        for key, value in raw.items()
        if str(key).lower() not in blocked and isinstance(value, (str, int, float))
    }

def clean_text(value: Any, fallback: str = "") -> str:
    return re.sub(r"[\r\n]", " ", str(value or fallback)).strip()

def register_playback(url: str, headers: dict[str, str]) -> str:
    if not url.startswith(("http://", "https://")):
        raise ValueError("Upstream returned a non-HTTP stream URL")
    token = secrets.token_urlsafe(24)
    playback_targets[token] = PlaybackTarget(url=url, headers=headers, expires_at=time.time() + TOKEN_TTL)
    return token

def get_target(token: str) -> PlaybackTarget:
    now = time.time()
    for key in [key for key, value in playback_targets.items() if value.expires_at <= now]:
        playback_targets.pop(key, None)
    target = playback_targets.get(token)
    if not target:
        raise HTTPException(status_code=404, detail="Playback link expired. Reload the channel to obtain a fresh link.")
    return target

def public_url(request: Request, path: str) -> str:
    configured = os.getenv("PUBLIC_API_URL", "").strip().rstrip("/")
    if configured:
        return f"{configured}/{path.lstrip('/')}"
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
    host = request.headers.get("host", request.url.netloc)
    return f"{scheme}://{host}/{path.lstrip('/')}"

def normalise_category(item: dict[str, Any]) -> dict[str, str]:
    return {"id": str(item.get("id", "")), "name": clean_text(item.get("name"), "Uncategorized")}

def normalise_channel(item: dict[str, Any], category_id: str) -> dict[str, Any]:
    return {
        "id": str(item.get("id", "")),
        "name": clean_text(item.get("name"), "Unknown channel"),
        "categoryId": str(item.get("categoryId") or category_id),
        "logo": item.get("logo") or None,
    }

def normalise_streams(payload: Any, request: Request) -> list[dict[str, Any]]:
    streams = []
    for index, item in enumerate(data_list(payload), start=1):
        url = clean_text(item.get("url")).replace("www.elahmad.coo", "www.elahmad.com")
        if not url.startswith(("http://", "https://")):
            continue
        headers = clean_headers(item.get("headers"))
        token = register_playback(url, headers)
        streams.append({
            "name": clean_text(item.get("name"), f"Server {index}"),
            "url": public_url(request, f"play/{token}"),
            "headers": {},
        })
    return streams

def rewrite_dash_manifest(text: str, upstream_url: str, headers: dict[str, str], request: Request) -> str:
    """Rewrite DASH BaseURL references so segments use the same header-aware proxy."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise HTTPException(status_code=502, detail=f"Invalid DASH manifest: {exc}")

    base_nodes = root.findall(".//{*}BaseURL")
    if not base_nodes:
        token = register_playback(urljoin(upstream_url, "./"), headers)
        namespace = root.tag.split("}")[0] + "}" if "}" in root.tag else ""
        base = ET.Element(namespace + "BaseURL")
        base.text = public_url(request, f"play/{token}/")
        root.insert(0, base)
    else:
        for node in base_nodes:
            raw = (node.text or "").strip()
            absolute = urljoin(upstream_url, raw or "./")
            token = register_playback(absolute, headers)
            node.text = public_url(request, f"play/{token}/")

    for element in root.iter():
        for attribute in ("media", "initialization", "sourceURL", "href"):
            value = element.attrib.get(attribute)
            if value and value.startswith(("http://", "https://")):
                token = register_playback(value, headers)
                element.attrib[attribute] = public_url(request, f"play/{token}")
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def rewrite_manifest(text: str, upstream_url: str, headers: dict[str, str], request: Request) -> str:
    def proxied(uri: str) -> str:
        absolute = urljoin(upstream_url, uri.strip())
        token = register_playback(absolute, headers)
        return public_url(request, f"play/{token}")

    rewritten: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            rewritten.append(line)
        elif stripped.startswith("#"):
            rewritten.append(re.sub(
                r'URI="([^"]+)"',
                lambda match: 'URI="' + proxied(match.group(1)) + '"',
                line,
            ))
        else:
            rewritten.append(proxied(stripped))
    return "\n".join(rewritten) + "\n"

app = FastAPI(title="Yacine TV API bridge", version="1.0.0")
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "*").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=False,
    allow_methods=["GET", "HEAD", "OPTIONS"],
    allow_headers=["*"],
)

@app.get("/")
def root() -> dict[str, str]:
    return {"name": "Yacine TV API bridge", "health": "/health", "upstream_check": "/health/upstream"}

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "yacine-tv-api-bridge"}

@app.get("/health/upstream")
def upstream_health() -> dict[str, Any]:
    payload = api_request("categories")
    categories = data_list(payload)
    return {"status": "ok", "api_base": active_base, "categories": len(categories)}

@app.get("/categories")
def categories() -> dict[str, Any]:
    payload = api_request("categories")
    return {"data": [normalise_category(item) for item in data_list(payload)]}

@app.get("/categories/{category_id}/channels")
def category_channels(category_id: str) -> dict[str, Any]:
    payload = api_request(f"categories/{category_id}/channels")
    return {"data": [normalise_channel(item, category_id) for item in data_list(payload)]}

@app.get("/channel/{channel_id}")
def channel_streams(channel_id: str, request: Request) -> dict[str, Any]:
    payload = api_request(f"channel/{channel_id}")
    return {"data": normalise_streams(payload, request)}

@app.get("/playlist.m3u")
def playlist(request: Request) -> PlainTextResponse:
    categories_payload = api_request("categories")
    categories_data = [normalise_category(item) for item in data_list(categories_payload)]
    lines = ["#EXTM3U"]
    total = 0
    for category in categories_data:
        if not category["id"]:
            continue
        channels_payload = api_request(f"categories/{category['id']}/channels")
        for raw_channel in data_list(channels_payload):
            channel_data = normalise_channel(raw_channel, category["id"])
            if not channel_data["id"]:
                continue
            streams_payload = api_request(f"channel/{channel_data['id']}")
            for stream_index, stream in enumerate(data_list(streams_payload), start=1):
                source_url = clean_text(stream.get("url")).replace("www.elahmad.coo", "www.elahmad.com")
                if not source_url.startswith(("http://", "https://")):
                    continue
                headers = clean_headers(stream.get("headers"))
                token = register_playback(source_url, headers)
                name = clean_text(channel_data["name"], "Channel")
                server = clean_text(stream.get("name"), f"Server {stream_index}")
                display_name = name if len(data_list(streams_payload)) == 1 else f"{name} - {server}"
                logo = clean_text(channel_data.get("logo"))
                lines.append(
                    f'#EXTINF:-1 tvg-id="{clean_text(channel_data["id"])}" '
                    f'tvg-name="{name}" tvg-logo="{logo}" '
                    f'group-title="{clean_text(category["name"])}",{display_name}'
                )
                lines.append(public_url(request, f"play/{token}"))
                total += 1
    if total == 0:
        raise HTTPException(status_code=502, detail="The API returned no stream entries.")
    return PlainTextResponse("\n".join(lines) + "\n", media_type="audio/x-mpegurl")

@app.api_route("/play/{token}", methods=["GET", "HEAD"])
@app.api_route("/play/{token}/{subpath:path}", methods=["GET", "HEAD"])
def play(token: str, request: Request, subpath: str = ""):
    target = get_target(token)
    target_url = urljoin(target.url, subpath) if subpath else target.url
    headers = dict(target.headers)
    range_header = request.headers.get("range")
    if range_header:
        headers["Range"] = range_header
    try:
        upstream = session.get(target_url, headers=headers, params=request.query_params, stream=True, allow_redirects=True, timeout=(10, 30))
        upstream.raise_for_status()
    except requests.RequestException:
        raise HTTPException(status_code=502, detail="The upstream stream could not be opened.")

    content_type = upstream.headers.get("content-type", "")
    is_manifest = (
        "mpegurl" in content_type.lower()
        or ".m3u8" in upstream.url.lower()
        or ".m3u" in upstream.url.lower()
    )
    is_dash_manifest = "dash+xml" in content_type.lower() or upstream.url.lower().split("?")[0].endswith(".mpd")
    if (is_manifest or is_dash_manifest) and request.method != "HEAD":
        body = upstream.content
        upstream.close()
        if len(body) > 4 * 1024 * 1024:
            raise HTTPException(status_code=502, detail="The upstream playlist is unexpectedly large.")
        try:
            text = body.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(status_code=502, detail="The upstream playlist is not valid UTF-8.")
        if is_dash_manifest:
            rewritten = rewrite_dash_manifest(text, upstream.url, target.headers, request)
            return PlainTextResponse(rewritten, media_type="application/dash+xml")
        rewritten = rewrite_manifest(text, upstream.url, target.headers, request)
        return PlainTextResponse(rewritten, media_type="application/vnd.apple.mpegurl")

    response_headers: dict[str, str] = {"Access-Control-Allow-Origin": "*"}
    for name in ("content-type", "content-length", "content-range", "accept-ranges"):
        if name in upstream.headers:
            response_headers[name] = upstream.headers[name]
    if request.method == "HEAD":
        upstream.close()
        from fastapi import Response
        return Response(status_code=upstream.status_code, headers=response_headers)

    def stream_body():
        try:
            for chunk in upstream.iter_content(chunk_size=64 * 1024):
                if chunk:
                    yield chunk
        finally:
            upstream.close()

    return StreamingResponse(stream_body(), status_code=upstream.status_code, headers=response_headers)
