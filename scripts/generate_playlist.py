#!/usr/bin/env python3
"""Generate a static M3U snapshot with fresh URLs from the provider API.

GitHub Pages cannot execute a playback proxy. This snapshot is refreshed every
five minutes; the FastAPI service also offers stable /watch URLs that resolve a
fresh upstream URL whenever a channel is opened or retried.
No DRM is bypassed and no stream signatures are forged.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

import main as yacine_api  # noqa: E402
from providers import ostora_live_entries, syria_live_entries  # noqa: E402


def clean(value: object, fallback: str = "") -> str:
    return re.sub(r'[\r\n"]', " ", str(value or fallback)).strip()


def valid_url(value: object) -> str:
    url = clean(value)
    parsed = urlparse(url)
    return url if parsed.scheme in ("http", "https") and parsed.netloc else ""


def add_entry(lines: list[str], item: dict) -> None:
    url = valid_url(item.get("url"))
    if not url:
        return
    name = clean(item.get("name"), "Live channel")
    group = clean(item.get("group") or item.get("provider"), "Live TV")
    logo = valid_url(item.get("logo"))
    channel_id = clean(item.get("id") or name)
    lines.append(
        f'#EXTINF:-1 tvg-id="{channel_id}" tvg-name="{name}" '
        f'tvg-logo="{logo}" group-title="{group}",{name}'
    )
    headers = item.get("headers") if isinstance(item.get("headers"), dict) else {}
    for key, value in headers.items():
        key_lower = str(key).lower()
        header_value = clean(value)
        if key_lower == "user-agent":
            lines.append("#EXTVLCOPT:http-user-agent=" + header_value)
        elif key_lower == "referer":
            lines.append("#EXTVLCOPT:http-referrer=" + header_value)
        else:
            lines.append("#EXTVLCOPT:http-header=" + clean(key) + "=" + header_value)
    lines.append(url)


def yacine_entries() -> list[dict]:
    result: list[dict] = []
    categories = yacine_api.data_list(yacine_api.api_request("categories"))
    for category in categories:
        category_id = str(category.get("id") or "")
        if not category_id:
            continue
        category_name = clean(category.get("name"), "Yacine TV")
        try:
            channels = yacine_api.data_list(
                yacine_api.api_request(f"categories/{category_id}/channels")
            )
        except Exception as exc:
            print(f"Skipping Yacine category {category_id}: {type(exc).__name__}")
            continue
        for channel in channels:
            channel_id = str(channel.get("id") or "")
            if not channel_id:
                continue
            channel_name = clean(channel.get("name"), "Channel")
            try:
                streams = yacine_api.data_list(
                    yacine_api.api_request(f"channel/{channel_id}")
                )
            except Exception as exc:
                # Some channel IDs can be unavailable; continue collecting the rest.
                print(f"Skipping Yacine channel {channel_id}: {type(exc).__name__}")
                continue
            for index, stream in enumerate(streams, 1):
                # Do not publish DRM-protected entries; this bridge only handles direct non-DRM streams.
                if stream.get("drm"):
                    continue
                url = valid_url(stream.get("url"))
                if not url:
                    continue
                stream_name = clean(stream.get("name"), f"Source {index}")
                display = channel_name if len(streams) == 1 else f"{channel_name} - {stream_name}"
                result.append({
                    "provider": "Yacine TV",
                    "id": channel_id,
                    "name": display,
                    "group": category_name,
                    "logo": channel.get("logo"),
                    "url": url,
                    "headers": stream.get("headers") if isinstance(stream.get("headers"), dict) else {},
                })
    return result


def main() -> None:
    entries: list[dict] = []
    failures: list[str] = []

    try:
        yacine = yacine_entries()
        entries.extend(yacine)
        print(f"Yacine TV: {len(yacine)} streams")
    except Exception as exc:
        failures.append("Yacine TV: " + str(getattr(exc, "detail", exc))[:240])
        print(f"Yacine TV unavailable: {failures[-1]}")

    try:
        ostora, status = ostora_live_entries()
        entries.extend(ostora)
        print(f"Ostora: {len(ostora)} streams ({status.get('status', 'unknown')})")
    except Exception as exc:
        failures.append("Ostora: " + str(exc)[:240])
        print(f"Ostora unavailable: {failures[-1]}")

    try:
        syria, status = syria_live_entries()
        entries.extend(syria)
        print(f"Syria Live: {len(syria)} streams ({status.get('status', 'unknown')})")
    except Exception as exc:
        failures.append("Syria Live: " + str(exc)[:240])
        print(f"Syria Live unavailable: {failures[-1]}")

    lines = ["#EXTM3U"]
    seen: set[str] = set()
    for item in entries:
        url = valid_url(item.get("url"))
        if not url or url in seen:
            continue
        seen.add(url)
        add_entry(lines, item)

    if not seen:
        lines.append("# No direct streams were available during the latest refresh.")
        if failures:
            lines.append("# " + clean(" | ".join(failures))[:900])

    output = ROOT / "public" / "playlist.m3u"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Published playlist data: {len(seen)} unique streams -> {output}")


if __name__ == "__main__":
    main()
