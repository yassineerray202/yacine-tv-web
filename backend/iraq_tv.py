"""Authorized Xtream-compatible Iraq TV adapter.

Configure IRAQ_XTREAM_BASE_URL, IRAQ_XTREAM_USERNAME and
IRAQ_XTREAM_PASSWORD as deployment/GitHub Actions secrets. Credentials are
never returned by the API or written to playlist metadata.
"""
from __future__ import annotations

import os
from typing import Any
from urllib.parse import quote, urlsplit

import requests

TIMEOUT = float(os.getenv("IRAQ_XTREAM_TIMEOUT", "15"))


def configuration() -> tuple[str, str, str]:
    base = os.getenv("IRAQ_XTREAM_BASE_URL", "").strip().rstrip("/")
    username = os.getenv("IRAQ_XTREAM_USERNAME", "").strip()
    password = os.getenv("IRAQ_XTREAM_PASSWORD", "").strip()
    parsed = urlsplit(base)
    if not (parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password):
        return "", "", ""
    return base, username, password


def configured() -> bool:
    base, username, password = configuration()
    return bool(base and username and password)


def _request(action: str, **extra: str) -> Any:
    base, username, password = configuration()
    if not (base and username and password):
        raise RuntimeError("Iraq TV is not configured. Add the three IRAQ_XTREAM_* secrets.")
    response = requests.get(
        base + "/player_api.php",
        params={"username": username, "password": password, "action": action, **extra},
        headers={"User-Agent": "MK-TV-App/3.0 Android", "Accept": "application/json"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    if isinstance(payload, dict) and payload.get("user_info", {}).get("auth") == 0:
        raise RuntimeError("Iraq TV rejected the configured Xtream account.")
    return payload


def live_categories() -> list[dict[str, str]]:
    payload = _request("get_live_categories")
    if not isinstance(payload, list):
        raise RuntimeError("Iraq TV returned an invalid live-category response.")
    return [
        {"id": str(row.get("category_id") or ""), "name": str(row.get("category_name") or "Uncategorized")}
        for row in payload if isinstance(row, dict) and row.get("category_id") is not None
    ]


def live_channels(category_id: str | None = None) -> list[dict[str, Any]]:
    params = {"category_id": category_id} if category_id else {}
    payload = _request("get_live_streams", **params)
    if not isinstance(payload, list):
        raise RuntimeError("Iraq TV returned an invalid live-stream response.")
    categories = {item["id"]: item["name"] for item in live_categories()}
    base, username, password = configuration()
    rows = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        stream_id = str(item.get("stream_id") or "")
        if not stream_id.isdigit():
            continue
        cat_id = str(item.get("category_id") or "")
        rows.append({
            "id": stream_id,
            "name": str(item.get("name") or f"Channel {stream_id}"),
            "categoryId": cat_id,
            "categoryName": categories.get(cat_id, "Iraq TV"),
            "logo": item.get("stream_icon") or None,
            "url": f"{base}/live/{quote(username, safe='')}/{quote(password, safe='')}/{stream_id}.m3u8",
        })
    return rows


def stream_for(channel_id: str) -> dict[str, Any]:
    if not channel_id.isdigit():
        raise ValueError("Invalid Iraq TV channel ID.")
    match = next((row for row in live_channels() if row["id"] == channel_id), None)
    if not match:
        raise LookupError("Iraq TV channel was not found in the live catalogue.")
    return {
        "name": match["name"], "url": match["url"], "type": "hls", "headers": {}
    }


def playlist_entries() -> list[dict[str, Any]]:
    return [
        {"provider": "Iraq TV", "id": row["id"], "name": row["name"],
         "group": row["categoryName"], "logo": row["logo"], "url": row["url"], "headers": {}}
        for row in live_channels()
    ]
