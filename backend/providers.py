"""Optional provider adapters for the Yacine TV web bridge.

Only public/direct stream URLs are emitted. Ostora uses a user-configured
Xtream-compatible account; no previously uploaded server credentials are used.
Syria Live discovery only accepts media URLs published directly in public page
HTML/iframes; it does not recreate signed-token or obfuscated-player schemes.
"""
from __future__ import annotations

import html
import os
import re
import ipaddress
from pathlib import Path
from typing import Any
from urllib.parse import quote, urljoin, urlparse

import requests

TIMEOUT = float(os.getenv("PROVIDER_TIMEOUT", "15"))
UA = "Mozilla/5.0 (compatible; YacineTVWeb/1.0; +https://github.com/yassineerray202/yacine-tv-web)"
MEDIA_RE = re.compile(r"https?://[^\s\"'<>\\]+?\.(?:m3u8|mpd)(?:\?[^\s\"'<>\\]*)?", re.I)


def _safe_http_url(value: Any) -> str:
    url = html.unescape(str(value or "").replace("\\/", "/")).strip()
    parsed = urlparse(url)
    return url if parsed.scheme in ("http", "https") and parsed.netloc else ""


def _get_json(url: str, params: dict[str, str]) -> Any:
    response = requests.get(
        url, params=params, headers={"User-Agent": UA, "Accept": "application/json"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json()



def albasha_live_entries() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Fetch ALBASHA's public live catalogue using its documented form API.

    Only public HTTPS media URLs are published. HTTP-only, DRM, and malformed
    records are skipped; no cached sample URLs or credentials are embedded.
    """
    endpoint = os.getenv("ALBASHA_API_URL", "https://albashatv.site/api.php").strip()
    if not endpoint.startswith("https://"):
        return [], {"configured": True, "status": "invalid_configuration",
                    "message": "ALBASHA_API_URL must use HTTPS."}
    response = requests.post(
        endpoint,
        data={"method": "o6", "event": "view"},
        headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json",
                 "Content-Type": "application/x-www-form-urlencoded"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    if isinstance(payload, dict):
        payload = payload.get("data", payload.get("channels", []))
    if not isinstance(payload, list):
        raise ValueError("ALBASHA API did not return a live-channel array.")

    entries: list[dict[str, Any]] = []
    for item in payload:
        if not isinstance(item, dict) or item.get("drm"):
            continue
        raw_url = _safe_http_url(item.get("url"))
        if not raw_url or not raw_url.startswith("https://"):
            continue
        headers: dict[str, str] = {}
        user_agent = str(item.get("user_agent") or "").strip()
        referer = str(item.get("refrens") or "").strip()
        if user_agent and len(user_agent) <= 512 and "\r" not in user_agent and "\n" not in user_agent:
            headers["User-Agent"] = user_agent
        if referer.startswith("https://") and len(referer) <= 2048:
            headers["Referer"] = referer
        channel_id = str(item.get("id") or "").strip()
        name = str(item.get("name") or f"ALBASHA {channel_id or 'Live'}").strip()
        entries.append({
            "provider": "ALBASHA TV",
            "id": channel_id or raw_url,
            "name": name,
            "group": str(item.get("group_title") or item.get("category") or "ALBASHA TV"),
            "logo": _safe_http_url(item.get("logo") or item.get("img")),
            "url": raw_url,
            "headers": headers,
        })
    return entries, {"configured": True, "status": "ok" if entries else "no_public_https_streams",
                     "channels": len(entries), "http_or_invalid_skipped": len(payload) - len(entries)}

def ostora_live_entries() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Read live channels from a newly configured Xtream-compatible endpoint."""
    base = os.getenv("OSTORA_XTREAM_BASE_URL", "").strip().rstrip("/")
    username = os.getenv("OSTORA_XTREAM_USERNAME", "").strip()
    password = os.getenv("OSTORA_XTREAM_PASSWORD", "").strip()
    if not (base and username and password):
        return [], {"configured": False, "status": "needs_configuration",
                    "message": "Set OSTORA_XTREAM_BASE_URL, OSTORA_XTREAM_USERNAME and OSTORA_XTREAM_PASSWORD."}
    if not _safe_http_url(base):
        return [], {"configured": True, "status": "invalid_configuration",
                    "message": "OSTORA_XTREAM_BASE_URL must be an HTTP(S) base URL."}

    endpoint = base + "/player_api.php"
    auth = {"username": username, "password": password}
    categories = _get_json(endpoint, {**auth, "action": "get_live_categories"})
    streams = _get_json(endpoint, {**auth, "action": "get_live_streams"})
    if not isinstance(streams, list):
        raise ValueError("Ostora API did not return a live-stream list.")
    category_names = {
        str(item.get("category_id")): str(item.get("category_name") or "Ostora")
        for item in (categories if isinstance(categories, list) else [])
        if isinstance(item, dict)
    }
    extension = os.getenv("OSTORA_STREAM_EXTENSION", "ts").strip().lstrip(".") or "ts"
    entries: list[dict[str, Any]] = []
    for item in streams:
        if not isinstance(item, dict) or str(item.get("stream_type", "live")).lower() != "live":
            continue
        stream_id = str(item.get("stream_id") or "").strip()
        if not stream_id.isdigit():
            continue
        stream_url = (
            f"{base}/live/{quote(username, safe='')}/{quote(password, safe='')}/"
            f"{stream_id}.{extension}"
        )
        entries.append({
            "provider": "Ostora",
            "id": stream_id,
            "name": str(item.get("name") or f"Ostora {stream_id}"),
            "group": category_names.get(str(item.get("category_id")), "Ostora"),
            "logo": _safe_http_url(item.get("stream_icon")),
            "url": stream_url,
            "headers": {},
        })
    return entries, {"configured": True, "status": "ok" if entries else "empty",
                     "channels": len(entries)}


def _extract_public_media(page_url: str, body: str) -> list[str]:
    found = []
    for match in MEDIA_RE.findall(body.replace("\\/", "/")):
        url = _safe_http_url(match.rstrip("),;"))
        if url:
            found.append(url)
    # Accept only iframe URLs that are themselves public HTTP pages; the caller
    # may inspect their HTML for plainly exposed media URLs, but will not decode
    # player signatures, forge tokens, or defeat access checks.
    iframe_sources = re.findall(
        r"<iframe\b[^>]*(?:src|data-src|data-litespeed-src)=[\"']([^\"']+)[\"']",
        body, re.I,
    )
    for source in iframe_sources:
        resolved = _safe_http_url(urljoin(page_url, html.unescape(source)))
        if resolved:
            found.append("IFRAME:" + resolved)
    return list(dict.fromkeys(found))


def syria_live_entries() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Find openly embedded HLS/DASH URLs on public Syria Live match pages."""
    base = os.getenv("SYRIA_LIVE_BASE_URL", "https://getkoora.quest").strip().rstrip("/")
    if not _safe_http_url(base):
        return [], {"configured": True, "status": "invalid_configuration",
                    "message": "SYRIA_LIVE_BASE_URL must be an HTTP(S) URL."}
    session = requests.Session()
    session.headers.update({"User-Agent": UA})
    page_urls = [base + path for path in ("/matches-today/", "/matches-tomorrow/")]
    visited: set[str] = set()
    entries: list[dict[str, Any]] = []
    for page_url in page_urls:
        try:
            response = session.get(page_url, timeout=TIMEOUT)
            response.raise_for_status()
            body = response.text
        except requests.RequestException:
            continue
        # The provider's public pages link to match detail pages. Limit discovery
        # to same-site links and a small number of pages to avoid broad crawling.
        links = re.findall(r"<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", body, re.I | re.S)
        match_pages: list[tuple[str, str]] = []
        for href, label in links:
            target = _safe_http_url(urljoin(page_url, html.unescape(href)))
            if not target or urlparse(target).netloc != urlparse(base).netloc or target in visited:
                continue
            if target.rstrip("/") == base or any(x in target for x in ("/matches-today", "/matches-tomorrow", "/matches-yesterday")):
                continue
            title = re.sub(r"<[^>]+>", " ", label)
            title = re.sub(r"\s+", " ", html.unescape(title)).strip() or "Syria Live"
            match_pages.append((target, title))
        for target, title in match_pages[:35]:
            if target in visited:
                continue
            visited.add(target)
            try:
                detail = session.get(target, timeout=TIMEOUT)
                detail.raise_for_status()
            except requests.RequestException:
                continue
            for candidate in _extract_public_media(target, detail.text):
                if candidate.startswith("IFRAME:"):
                    iframe_url = candidate[7:]
                    try:
                        iframe = session.get(iframe_url, timeout=TIMEOUT)
                        iframe.raise_for_status()
                        media = [u for u in _extract_public_media(iframe_url, iframe.text) if not u.startswith("IFRAME:")]
                    except requests.RequestException:
                        media = []
                else:
                    media = [candidate]
                for media_url in media:
                    entries.append({
                        "provider": "Syria Live", "id": media_url, "name": title,
                        "group": "Syria Live", "logo": "", "url": media_url, "headers": {},
                    })
    unique = {item["url"]: item for item in entries}
    result = list(unique.values())
    return result, {"configured": True, "status": "ok" if result else "no_public_direct_streams",
                    "channels": len(result),
                    "message": "Only directly published HLS/DASH URLs are included; signed or obfuscated player links are not decoded."}


def _sarib_public_stream_url(candidate: Any) -> str:
    """Accept only public HTTPS media URLs without embedded credentials or DRM."""
    from urllib.parse import parse_qsl

    raw = str(candidate or "").strip()
    # Player-option suffixes can contain credentials or private headers: reject them.
    if "|" in raw:
        return ""
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower().rstrip(".")
    forbidden = {
        "token", "access_token", "auth", "authorization", "key", "api_key",
        "username", "user", "password", "pass", "mac", "device_id",
        "drm", "drmscheme", "drmlicense", "license", "licensekey", "keys", "clearkey",
    }
    query_keys = {key.lower() for key, _ in parse_qsl(parsed.query, keep_blank_values=True)}
    try:
        address = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        address = None
    if (
        parsed.scheme != "https" or not host or parsed.username or parsed.password
        or query_keys.intersection(forbidden)
        or "drm" in raw.lower() or "license" in raw.lower()
        or "clearkey" in raw.lower() or "widevine" in raw.lower()
        or "playready" in raw.lower() or "keys=" in raw.lower() or ".mpd" in parsed.path.lower()
        or (address is not None and not address.is_global)
    ):
        return ""
    return raw


def sarib_channels_entries() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Refresh Sarib's catalogue and include only authorized, public HTTPS streams.

    HTTP, embedded credentials, tokenized URLs, DRM, private IPs and player-option
    strings are excluded. No host allowlist is needed for the user's authorized
    public HTTPS catalogue entries.
    """
    source = "https://raw.githubusercontent.com/azalkmzc-lab/sarib-TV-2/main/channels.json"
    response = requests.get(source, headers={"User-Agent": UA, "Accept": "application/json"}, timeout=TIMEOUT)
    response.raise_for_status()
    payload = response.json()
    channels = payload.get("channels") if isinstance(payload, dict) else None
    if not isinstance(channels, list):
        raise ValueError("Sarib channels source did not return a channels array.")

    entries: list[dict[str, Any]] = []
    rejected = 0
    for item in channels:
        if not isinstance(item, dict) or item.get("drm"):
            rejected += 1
            continue
        candidates = item.get("urls") if isinstance(item.get("urls"), list) else []
        selected = ""
        for candidate in [item.get("url"), *candidates]:
            selected = _sarib_public_stream_url(candidate)
            if selected:
                break
        if not selected:
            rejected += 1
            continue
        channel_id = str(item.get("id") or item.get("name") or selected).strip()
        entries.append({
            "provider": "Sarib TV",
            "id": channel_id,
            "name": str(item.get("name") or "Sarib channel").strip(),
            "group": str(item.get("group") or item.get("group_title") or "Sarib TV").strip(),
            "logo": _safe_http_url(item.get("logo")),
            "url": selected,
            "headers": {},
        })
    return entries, {"status": "ok" if entries else "no_approved_public_https_streams",
                     "channels": len(entries), "rejected": rejected}

def refresh_sarib_metadata(output_path: Path) -> dict[str, Any]:
    """Fetch the Sarib catalogue and store metadata only, never stream URLs."""
    import json

    source = "https://raw.githubusercontent.com/azalkmzc-lab/sarib-TV-2/main/channels.json"
    response = requests.get(source, headers={"User-Agent": UA, "Accept": "application/json"}, timeout=TIMEOUT)
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict) or not isinstance(payload.get("channels"), list):
        raise ValueError("Sarib source did not return a valid channels array")
    categories = payload.get("categories", [])
    safe_categories = []
    if isinstance(categories, list):
        for category in categories:
            if not isinstance(category, dict):
                continue
            safe_categories.append({key: str(category.get(key) or "")[:300] for key in ("name", "title", "group", "logo") if category.get(key)})
    safe_channels = []
    for item in payload["channels"]:
        if not isinstance(item, dict):
            continue
        # Deliberately omit url, urls, license, keys, cookies and headers.
        safe_channels.append({key: str(item.get(key) or "")[:500] for key in ("id", "name", "group", "group_title", "logo", "category") if item.get(key) is not None})
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps({"source": source, "categories": safe_categories, "channels": safe_channels}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"status": "ok", "channels": len(safe_channels), "categories": len(safe_categories)}


def ntv_live_entries() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Import currently-live events from the public NTV JSON feed.

    The feed wraps its public HLS URL in test.html?url=<encoded-url>; only the
    URL value explicitly present in that JSON is unwrapped. No player page is
    scraped and no tokens, DRM keys, or credentials are generated.
    """
    from urllib.parse import parse_qs, urlparse

    source = "https://livelive24.com/test/ntv/ntv.json"
    try:
        response = requests.get(
            source, headers={"User-Agent": UA, "Accept": "application/json"},
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        return [], {"status": "unavailable", "channels": 0, "error": type(exc).__name__}

    if not isinstance(payload, list):
        return [], {"status": "invalid_payload", "channels": 0}

    entries: list[dict[str, Any]] = []
    rejected = 0
    for event in payload:
        if not isinstance(event, dict) or event.get("live") is not True:
            continue
        if str(event.get("status") or "").lower() not in ("live", "playing", "ongoing"):
            continue
        title = str(event.get("title") or "").strip()
        event_id = str(event.get("id") or title).strip()
        category = str(event.get("category") or "NTV Live").strip()
        sources = event.get("sources")
        if not title or not isinstance(sources, list):
            rejected += 1
            continue
        for stream in sources:
            if not isinstance(stream, dict):
                continue
            wrapper = str(stream.get("url") or "").strip()
            parsed_wrapper = urlparse(wrapper)
            if (
                parsed_wrapper.scheme != "https"
                or parsed_wrapper.hostname != "livelive24.com"
                or parsed_wrapper.path != "/test.html"
            ):
                rejected += 1
                continue
            direct = parse_qs(parsed_wrapper.query).get("url", [""])[0].strip()
            parsed_direct = urlparse(direct)
            if (
                parsed_direct.scheme != "https"
                or not parsed_direct.hostname
                or parsed_direct.username or parsed_direct.password
                or not parsed_direct.path.lower().endswith((".m3u8", ".m3u"))
                or any(key.lower() in {
                    "token", "auth", "authorization", "key", "api_key",
                    "username", "password", "drm", "license",
                } for key in parse_qs(parsed_direct.query))
                or any(marker in direct.lower() for marker in (
                    ".mpd", "drm", "license", "clearkey", "widevine", "playready", "keys="
                ))
            ):
                rejected += 1
                continue
            source_name = str(stream.get("source") or "NTV").strip()
            channel_name = str(stream.get("channelName") or "").strip()
            name = f"{title} ({channel_name})" if channel_name else title
            entries.append({
                "provider": "NTV Live",
                "id": str(stream.get("id") or event_id),
                "name": name,
                "group": f"NTV | {category}",
                "logo": "",
                "url": direct,
                "headers": {},
                "source_name": source_name,
            })

    unique: dict[str, dict[str, Any]] = {}
    for entry in entries:
        unique.setdefault(entry["url"], entry)
    result = list(unique.values())
    return result, {
        "status": "ok" if result else "no_compatible_live_streams",
        "channels": len(result),
        "rejected": rejected,
    }
