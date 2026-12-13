from __future__ import annotations

import base64
import json
import os
import re
import ipaddress
import socket
import secrets
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse

from providers import syria_live_entries
from iraq_tv import configured as iraq_configured, live_categories as iraq_live_categories, live_channels as iraq_live_channels, stream_for as iraq_stream_for, playlist_entries as iraq_playlist_entries

# Native APK decoder: crpt() prepends this fixed prefix to the response
# header value "t", then XORs the Base64-decoded bytes with that repeating key.
# This is catalogue API response decoding, not playback DRM handling.
YACINE_RESPONSE_PREFIX = "c!xZj+N9&G@Ev@vw"
DEFAULT_BASES = [
    # def90.ycnapi.com was observed serving the channel/{id} API responses.
    "https://def90.ycnapi.com/api",
    # Keep the APK-configured host as the first fallback.
    "https://def33.ycnapi.com/api",
    "https://def11.ycnapi.com/api",
    "https://deft.yacinelive.com/api",
]
configured_base = os.getenv("YACINE_API_BASE_URL", "").strip().rstrip("/")
fallbacks = [x.strip().rstrip("/") for x in (os.getenv("YACINE_API_FALLBACKS") or ",".join(DEFAULT_BASES)).split(",") if x.strip()]
API_BASES = ([configured_base] if configured_base else []) + [x for x in fallbacks if x != configured_base]
TIMEOUT = float(os.getenv("YACINE_API_TIMEOUT", "15"))
TOKEN_TTL = int(os.getenv("PLAYBACK_TOKEN_TTL", "3600"))

session = requests.Session()
session.headers.update({"User-Agent": "okhttp/4.12.0", "Accept": "application/json", "Accept-Encoding": "gzip", "Cache-Control": "no-cache, no-store, max-age=0", "Pragma": "no-cache"})

@dataclass
class PlaybackTarget:
    url: str
    headers: dict[str, str]
    expires_at: float

playback_targets: dict[str, PlaybackTarget] = {}
active_base: str | None = None

def decode_response(body: str, timestamp: str) -> dict[str, Any]:
    """Decode the Yacine catalogue API envelope exactly like native C.dec().

    The APK's native crpt() builds its repeating XOR key as the fixed prefix
    followed by the response header "t". The body is URL-safe Base64.
    """
    encoded = body.strip()
    if not encoded:
        raise ValueError("Empty encrypted API response")
    encoded += "=" * (-len(encoded) % 4)
    encrypted = base64.b64decode(encoded, altchars=b"-_", validate=True)
    key = (YACINE_RESPONSE_PREFIX + str(timestamp)).encode("utf-8")
    decoded = bytes(value ^ key[index % len(key)] for index, value in enumerate(encrypted))
    result = json.loads(decoded.decode("utf-8"))
    if not isinstance(result, dict):
        raise ValueError("Unexpected API response format")
    return result

def api_request(path: str) -> dict[str, Any]:
    global active_base
    errors: list[str] = []
    # The APK supplies the response timestamp in header "t". If absent,
    # its interceptor falls back to the current Unix time in milliseconds.
    preferred_scheme = "https://"
    bases = []
    if active_base and active_base.startswith(preferred_scheme):
        bases.append(active_base)
    bases.extend(base for base in API_BASES if base.startswith(preferred_scheme) and base not in bases)
    for base in bases:
        try:
            response = session.get(f"{base}/{path.lstrip('/')}", timeout=TIMEOUT)
            response.raise_for_status()
            response_timestamp = response.headers.get("t")
            if response_timestamp:
                # The upstream response header is authoritative and is shared
                # by both the older wrapper and the native app.
                payload = decode_response(response.text, response_timestamp)
            else:
                # Compatibility with the public aimadnet wrapper: it falls
                # back to Unix seconds when the response omits "t". The APK
                # interceptor used milliseconds, so try both documented
                # timestamp units without weakening URL/transport security.
                now = time.time()
                decode_errors: list[str] = []
                payload = None
                for fallback_timestamp in (str(int(now * 1000)), str(int(now))):
                    try:
                        payload = decode_response(response.text, fallback_timestamp)
                        break
                    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as decode_exc:
                        decode_errors.append(type(decode_exc).__name__)
                if payload is None:
                    raise ValueError(
                        "Could not decode response without timestamp header "
                        f"(tried milliseconds and seconds: {', '.join(decode_errors)})"
                    )
            active_base = base
            return payload
        except Exception as exc:
            # Keep trying the configured hosts, but preserve a short diagnostic
            # so Actions logs reveal whether the failure is HTTP, decoding, or JSON.
            errors.append(f"{base}: {type(exc).__name__}: {str(exc)[:160]}")
            continue
    detail = "Yacine upstream API is unavailable."
    if errors:
        detail += " " + " | ".join(errors)
    raise HTTPException(status_code=502, detail=detail)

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
    allowed = {"user-agent", "referer"}
    return {str(key): str(value) for key, value in raw.items()
            if str(key).lower() in allowed and isinstance(value, (str, int, float))}


def validate_public_url(value: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise HTTPException(status_code=400, detail="Only public HTTPS media URLs are allowed.")
    host = parsed.hostname.rstrip(".").lower()
    if host in {"localhost", "localhost.localdomain"}:
        raise HTTPException(status_code=400, detail="Local media destinations are blocked.")
    try:
        addresses = {ipaddress.ip_address(item[4][0].split("%")[0])
                     for item in socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)}
    except (OSError, ValueError):
        raise HTTPException(status_code=400, detail="Media host could not be resolved.")
    if not addresses or any(not address.is_global for address in addresses):
        raise HTTPException(status_code=400, detail="Private or reserved media destinations are blocked.")
    return value


def safe_redirect_get(url: str, headers: dict[str, str], params: Any = None, method: str = "GET"):
    current = validate_public_url(url)
    current_headers = dict(headers)
    for _ in range(6):
        response = session.request(method, current, headers=current_headers, params=params, stream=True,
                               allow_redirects=False, timeout=(10, 30))
        params = None
        if response.is_redirect or response.is_permanent_redirect:
            location = response.headers.get("location")
            response.close()
            if not location:
                raise HTTPException(status_code=502, detail="Invalid upstream redirect.")
            next_url = urljoin(current, location)
            validate_public_url(next_url)
            if urlsplit(next_url).netloc.lower() != urlsplit(current).netloc.lower():
                current_headers = {k: v for k, v in current_headers.items() if k.lower() == "user-agent"}
            current = next_url
            continue
        return response
    raise HTTPException(status_code=502, detail="Too many upstream redirects.")

def clean_text(value: Any, fallback: str = "") -> str:
    return re.sub(r"[\r\n]", " ", str(value or fallback)).strip()

def register_playback(url: str, headers: dict[str, str]) -> str:
    validate_public_url(url)
    now = time.time()
    for key in [k for k, v in playback_targets.items() if v.expires_at <= now]:
        playback_targets.pop(key, None)
    while len(playback_targets) >= 10000:
        playback_targets.pop(next(iter(playback_targets)), None)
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
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip().lower()
    if scheme not in {"http", "https"}:
        scheme = request.url.scheme
    host = request.headers.get("host", request.url.netloc)
    if not re.fullmatch(r"[A-Za-z0-9.\-]+(?::\d{1,5})?", host or ""):
        host = request.url.netloc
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
        if item.get("drm"):
            continue
        url = clean_text(item.get("url")).replace("www.elahmad.coo", "www.elahmad.com")
        if not url.startswith("https://"):
            continue
        headers = clean_headers(item.get("headers"))
        try:
            token = register_playback(url, headers)
        except HTTPException:
            continue
        streams.append({
            "name": clean_text(item.get("name"), f"Server {index}"),
            "url": public_url(request, f"play/{token}"),
            "type": "dash" if urlsplit(url).path.lower().endswith(".mpd") else "hls",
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
            absolute = resolve_hls_reference(upstream_url, raw or "./")
            token = register_playback(absolute, headers)
            node.text = public_url(request, f"play/{token}/")

    for element in root.iter():
        for attribute in ("media", "initialization", "sourceURL", "href"):
            value = element.attrib.get(attribute)
            if value and value.startswith(("http://", "https://")):
                token = register_playback(value, headers)
                element.attrib[attribute] = public_url(request, f"play/{token}")
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def resolve_hls_reference(base_url: str, reference: str) -> str:
    """Resolve a manifest URI and retain a parent signature query for relative children.

    Some HLS origins put the access signature on the manifest URL rather than
    repeating it on every relative segment/variant URI. A normal urljoin drops
    that query string, causing the playlist to load while every segment fails.
    Explicit child queries always take precedence.
    """
    reference = reference.strip()
    absolute = urljoin(base_url, reference)
    child = urlsplit(absolute)
    parent = urlsplit(base_url)
    original = urlsplit(reference)
    if not original.scheme and not original.netloc and not original.query and parent.query:
        absolute = urlunsplit((child.scheme, child.netloc, child.path, parent.query, child.fragment))
    return absolute


def rewrite_manifest(text: str, upstream_url: str, headers: dict[str, str], request: Request) -> str:
    def proxied(uri: str) -> str:
        absolute = resolve_hls_reference(upstream_url, uri)
        try:
            token = register_playback(absolute, headers)
        except HTTPException:
            # Never fall back to the original URI: it may carry a signed
            # query string. Fail this manifest so /watch/ can try the
            # next candidate server instead.
            raise HTTPException(status_code=502, detail="A stream reference could not be proxied.")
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
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "https://yassineerray202.github.io").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "HEAD", "OPTIONS"],
    allow_headers=["*"],
)


catalogue_cache: dict[str, tuple[float, Any]] = {}
rate_buckets: dict[str, tuple[int, int]] = {}
CACHE_SECONDS = max(0, int(os.getenv("CATALOG_CACHE_SECONDS", "60")))
RATE_LIMIT = max(10, int(os.getenv("RATE_LIMIT_PER_MINUTE", "90")))


PLAYBACK_RATE_LIMIT = max(300, int(os.getenv("PLAYBACK_RATE_LIMIT_PER_MINUTE", "3000")))


@app.middleware("http")
async def limit_requests(request: Request, call_next):
    now = int(time.time() // 60)
    client = (request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "unknown"))
    path = request.url.path
    is_playback = path.startswith("/play/") or path.startswith("/watch/")
    limit = PLAYBACK_RATE_LIMIT if is_playback else RATE_LIMIT
    bucket = ("playback:" if is_playback else "api:") + client
    count, minute = rate_buckets.get(bucket, (0, now))
    if minute != now:
        count, minute = 0, now
    count += 1
    rate_buckets[bucket] = (count, minute)
    if count > limit and path not in {"/health", "/"}:
        return PlainTextResponse("Too many requests.", status_code=429)
    if len(rate_buckets) > 10000:
        for key, (_, bucket_minute) in list(rate_buckets.items()):
            if bucket_minute < now:
                rate_buckets.pop(key, None)
    response = await call_next(request)
    response.headers.setdefault("Cache-Control", "no-store")
    return response


def cached_api_request(path: str) -> dict[str, Any]:
    if path.startswith("channel/") or CACHE_SECONDS == 0:
        return api_request(path)
    now = time.time()
    cached = catalogue_cache.get(path)
    if cached and cached[0] > now:
        return cached[1]
    value = api_request(path)
    catalogue_cache[path] = (now + CACHE_SECONDS, value)
    return value

@app.get("/")
def root() -> dict[str, str]:
    return {"name": "Yacine TV API bridge", "health": "/health", "upstream_check": "/health/upstream"}

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "yacine-tv-api-bridge"}

@app.get("/health/upstream")
def upstream_health() -> dict[str, Any]:
    payload = cached_api_request("categories")
    categories = data_list(payload)
    return {"status": "ok", "categories": len(categories)}

@app.get("/categories")
def categories() -> dict[str, Any]:
    payload = cached_api_request("categories")
    return {"data": [normalise_category(item) for item in data_list(payload)]}

@app.get("/categories/{category_id}/channels")
def category_channels(category_id: str) -> dict[str, Any]:
    if not category_id.isdigit():
        raise HTTPException(status_code=400, detail="Invalid category ID.")
    payload = cached_api_request(f"categories/{category_id}/channels")
    return {"data": [normalise_channel(item, category_id) for item in data_list(payload)]}

@app.get("/channel/{channel_id}")
def channel_streams(channel_id: str, request: Request) -> dict[str, Any]:
    if not channel_id.isdigit():
        raise HTTPException(status_code=400, detail="Invalid channel ID.")
    payload = api_request(f"channel/{channel_id}")
    return {"data": normalise_streams(payload, request)}

def collect_yacine_entries(request: Request) -> list[dict[str, Any]]:
    categories_data = [normalise_category(item) for item in data_list(cached_api_request("categories"))]
    entries: list[dict[str, Any]] = []
    for category in categories_data:
        if not category["id"].isdigit():
            continue
        try:
            channels = data_list(cached_api_request(f"categories/{category['id']}/channels"))
        except Exception as exc:
            print(f"Skipping Yacine category {category['id']}: {type(exc).__name__}")
            continue
        for raw_channel in channels:
            channel = normalise_channel(raw_channel, category["id"])
            if not channel["id"]:
                continue
            try:
                streams = data_list(api_request(f"channel/{channel['id']}"))
            except Exception as exc:
                # A single unavailable channel must not abort the entire playlist.
                print(f"Skipping Yacine channel {channel['id']}: {type(exc).__name__}")
                continue
            # Keep this playlist URL stable; /watch/{id} obtains a fresh source on every retry.
            usable = [
                stream for stream in streams
                if not stream.get("drm")
                and clean_text(stream.get("url")).startswith("https://")
            ]
            if not usable:
                http_only = any(
                    not stream.get("drm")
                    and clean_text(stream.get("url")).startswith("http://")
                    for stream in streams
                )
                if http_only:
                    print(f"HTTP-only Yacine channel dropped: {clean_text(channel['name'])} [{category['name']}]")
                continue
            # One stable playlist item per channel. watch_channel() tries the
            # available HTTPS sources in order on every player request.
            entries.append({
                "provider": "Yacine TV",
                "id": channel["id"],
                "name": clean_text(channel["name"], "Channel"),
                "group": category["name"],
                "logo": clean_text(channel.get("logo")),
                "url": public_url(request, f"watch/{channel['id']}"),
                "headers": {},
            })
    return entries


@app.api_route("/watch/{channel_id}", methods=["GET", "HEAD"])
def watch_channel(channel_id: str, request: Request):
    """Resolve a fresh provider URL on every playback attempt, then proxy it."""
    if not channel_id.isdigit():
        raise HTTPException(status_code=400, detail="Invalid channel ID.")
    payload = api_request(f"channel/{channel_id}")
    candidates = data_list(payload)
    for stream in candidates:
        # Do not attempt DRM-protected streams or bypass their protection.
        if stream.get("drm"):
            continue
        source_url = clean_text(stream.get("url")).replace("www.elahmad.coo", "www.elahmad.com")
        # The secure proxy only accepts public HTTPS sources; skip HTTP candidates.
        if not source_url.startswith("https://"):
            continue
        try:
            token = register_playback(source_url, clean_headers(stream.get("headers")))
            return play(token, request)
        except HTTPException:
            # A rejected candidate must not prevent trying later provider servers.
            continue
    raise HTTPException(status_code=502, detail="No playable non-DRM stream source was returned for this channel.")


@app.get("/iraq/categories")
def iraq_categories() -> dict[str, Any]:
    try:
        return {"data": iraq_live_categories()}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Iraq TV catalogue unavailable: {type(exc).__name__}") from exc


@app.get("/iraq/categories/{category_id}/channels")
def iraq_category_channels(category_id: str) -> dict[str, Any]:
    try:
        rows = iraq_live_channels(category_id)
        return {"data": [{"id": row["id"], "name": row["name"], "categoryId": row["categoryId"], "logo": row["logo"]} for row in rows]}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Iraq TV channels unavailable: {type(exc).__name__}") from exc


@app.get("/iraq/channel/{channel_id}")
def iraq_channel_streams(channel_id: str) -> dict[str, Any]:
    try:
        return {"data": [iraq_stream_for(channel_id)]}
    except (ValueError, LookupError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Iraq TV playback unavailable: {type(exc).__name__}") from exc


@app.get("/providers")
def provider_status() -> dict[str, Any]:
    """Configuration and capability status; never exposes account secrets."""
    return {
        "providers": [
            {"id": "yacine", "name": "Yacine TV", "mode": "plugin-api",
             "status": "configured_unverified", "catalogue": "/categories", "playlist": "/playlist.m3u?provider=yacine"},
            {"id": "iraq-tv", "name": "Iraq TV", "mode": "xtream-compatible",
             "status": "configured_unverified" if iraq_configured() else "needs_configuration",
             "catalogue": "/iraq/categories", "playlist": "/playlist.m3u?provider=iraq-tv"},
            {"id": "syria-live", "name": "Syria Live", "mode": "public-page-direct-media",
             "status": "site_configured_unverified" if os.getenv("SYRIA_LIVE_BASE_URL", "https://getkoora.quest").strip() else "needs_configuration",
             "playlist": "/playlist.m3u?provider=syria-live",
             "capability": "Only publicly exposed direct HLS/DASH URLs; signed/obfuscated player tokens are not generated."},
        ],
        "playlist": "/playlist.m3u",
        "note": "Provider configuration does not guarantee upstream availability. Check the playlist response for live results.",
    }


@app.get("/playlist.m3u")
def playlist(request: Request, provider: str = "all") -> PlainTextResponse:
    """Build a fresh combined M3U from whichever configured providers respond."""
    selected = provider.strip().lower()
    valid = {"all", "yacine", "syria-live", "iraq-tv"}
    if selected not in valid:
        raise HTTPException(status_code=400, detail="provider must be all, yacine, syria-live, or iraq-tv")

    entries: list[dict[str, Any]] = []
    failures: list[str] = []
    if selected in ("all", "yacine"):
        try:
            entries.extend(collect_yacine_entries(request))
        except Exception as exc:
            failures.append("Yacine TV unavailable")
    if selected in ("all", "syria-live"):
        try:
            syria_entries, _ = syria_live_entries()
            entries.extend(syria_entries)
        except Exception as exc:
            failures.append("Syria Live unavailable")
    if selected in ("all", "iraq-tv"):
        try:
            entries.extend(iraq_playlist_entries())
        except Exception as exc:
            failures.append("Iraq TV unavailable: " + type(exc).__name__)

    # De-duplicate by stream URL while preserving provider order.
    unique: dict[str, dict[str, Any]] = {}
    for item in entries:
        url = _safe_playlist_url(item.get("url"))
        if url:
            item["url"] = url
            unique.setdefault(url, item)

    if not unique:
        detail = "No direct stream URLs were returned by the selected providers. "
        detail += "Check /providers and configure the required provider access. "
        if failures:
            detail += "Diagnostics: " + " | ".join(failures)
        raise HTTPException(status_code=503, detail=detail)

    lines = ["#EXTM3U"]
    for item in unique.values():
        name = clean_text(item.get("name"), "Live channel").replace('"', "'")
        group = clean_text(item.get("group"), clean_text(item.get("provider"), "Live TV")).replace('"', "'")
        logo = clean_text(item.get("logo")).replace('"', "'")
        raw_id = clean_text(item.get("id"), name).replace('"', "'")
        channel_id = raw_id if item.get("provider") == "Yacine TV" else f"{clean_text(item.get('provider'), 'live')}:{raw_id}"
        lines.append(
            f'#EXTINF:-1 tvg-id="{channel_id}" tvg-name="{name}" '
            f'tvg-logo="{logo}" group-title="{group}",{name}'
        )
        headers = clean_headers(item.get("headers"))
        for key, value in headers.items():
            header_value = clean_text(value)
            if str(key).lower() == "user-agent":
                lines.append("#EXTVLCOPT:http-user-agent=" + header_value)
            elif str(key).lower() == "referer":
                lines.append("#EXTVLCOPT:http-referrer=" + header_value)
            else:
                lines.append("#EXTVLCOPT:http-header=" + clean_text(key) + "=" + header_value)
        lines.append(item["url"])

    return PlainTextResponse("\n".join(lines) + "\n", media_type="audio/x-mpegurl")


def _safe_playlist_url(value: Any) -> str:
    url = clean_text(value)
    return url if url.startswith(("http://", "https://")) else ""


@app.api_route("/play/{token}", methods=["GET", "HEAD"])
@app.api_route("/play/{token}/{subpath:path}", methods=["GET", "HEAD"])
def play(token: str, request: Request, subpath: str = ""):
    target = get_target(token)
    if subpath:
        parsed_sub = urlsplit(subpath)
        if parsed_sub.scheme or parsed_sub.netloc:
            raise HTTPException(status_code=400, detail="Invalid playback path.")
        target_url = urljoin(target.url, subpath)
        if urlsplit(target_url).netloc.lower() != urlsplit(target.url).netloc.lower():
            raise HTTPException(status_code=400, detail="Invalid playback path.")
    else:
        target_url = target.url
    validate_public_url(target_url)
    # The shared session defaults to Accept: application/json for the
    # catalogue API. Media origins expect a media-friendly Accept header;
    # otherwise some return an HTML/JSON error instead of HLS bytes.
    headers = dict(target.headers)
    headers["Accept"] = request.headers.get("accept") or "*/*"
    range_header = request.headers.get("range")
    if range_header:
        headers["Range"] = range_header
    try:
        upstream = safe_redirect_get(target_url, headers, request.query_params, method=request.method)
        upstream.raise_for_status()
    except (requests.RequestException, HTTPException):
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

    response_headers: dict[str, str] = {}
    for name in ("content-type", "content-length", "content-range", "accept-ranges", "cache-control"):
        if name in upstream.headers:
            response_headers[name] = upstream.headers[name]
    if request.method == "HEAD":
        if is_manifest or is_dash_manifest:
            # Rewritten manifest length differs from upstream; do not advertise it.
            response_headers.pop("content-length", None)
        if is_manifest:
            response_headers["content-type"] = "application/vnd.apple.mpegurl"
        elif is_dash_manifest:
            response_headers["content-type"] = "application/dash+xml"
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
