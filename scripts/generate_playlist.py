#!/usr/bin/env python3
"""Generate a static M3U snapshot with fresh non-DRM URLs.

If every provider fails or returns no streams, retain the last known-good
playlist instead of replacing it with an empty file.
"""
from __future__ import annotations

import os
import re
import sys
import time
import unicodedata
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from providers import albasha_live_entries, refresh_sarib_metadata, sarib_channels_entries  # noqa: E402


def clean(value: object, fallback: str = "") -> str:
    # Remove invisible Unicode control/format characters from M3U metadata
    # and HTTP header values (notably copied Referer strings).
    raw = str(value or fallback)
    raw = "".join(ch for ch in raw if not unicodedata.category(ch).startswith("C") and ch not in "\u3164\u115f\u1160\u2800\uffa0")
    return re.sub(r'[\r\n"]', " ", raw).strip()


def valid_url(value: object) -> str:
    url = clean(value)
    parsed = urlparse(url)
    return url if parsed.scheme in ("http", "https") and parsed.netloc else ""


def valid_stream_url(value: object) -> str:
    """Reject expired signed URLs instead of publishing dead sports links."""
    url = valid_url(value)
    if not url:
        return ""
    expiry_values = parse_qs(urlparse(url).query).get("e", [])
    if expiry_values:
        try:
            if int(expiry_values[0]) <= int(time.time()) + 120:
                return ""
        except (TypeError, ValueError):
            pass
    return url


def add_entry(lines: list[str], item: dict, include_vlc_options: bool = True) -> None:
    url = valid_stream_url(item.get("url"))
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
    for key, value in (headers.items() if include_vlc_options else []):
        key_lower = str(key).lower()
        header_value = clean(value)
        if key_lower == "user-agent":
            lines.append("#EXTVLCOPT:http-user-agent=" + header_value)
        elif key_lower == "referer":
            lines.append("#EXTVLCOPT:http-referrer=" + header_value)
        else:
            lines.append("#EXTVLCOPT:http-header=" + clean(key) + "=" + header_value)
    lines.append(url)


def main() -> None:
    # Sync Sarib's public catalogue metadata on every scheduled refresh.
    try:
        metadata = refresh_sarib_metadata(ROOT / "public" / "sarib-channels.json")
        print(f"Sarib catalogue metadata refreshed: {metadata['channels']} channels, {metadata['categories']} categories")
    except Exception as exc:
        print(f"Sarib catalogue metadata unavailable: {type(exc).__name__}: {str(exc)[:200]}")

    entries: list[dict] = []
    failures: list[str] = []
    try:
        albasha, status = albasha_live_entries()
        entries.extend(albasha)
        print(f"ALBASHA TV: {len(albasha)} public HTTPS streams ({status.get('status', 'unknown')})")
    except Exception as exc:
        failures.append("ALBASHA TV: " + str(exc)[:240])
        print(f"ALBASHA TV unavailable: {failures[-1]}")
    try:
        sarib, status = sarib_channels_entries()
        entries.extend(sarib)
        print(f"Sarib TV: {len(sarib)} approved HTTPS streams ({status.get('status', 'unknown')})")
    except Exception as exc:
        failures.append("Sarib TV: " + str(exc)[:240])
        print(f"Sarib TV unavailable: {failures[-1]}")

    if not entries:
        print("No fresh approved streams; preserving the existing M3U playlists. Catalogue metadata can still be committed.")
        if failures:
            print("Provider errors: " + " | ".join(failures))
        return

    unique: dict[str, dict] = {}
    for item in entries:
        url = valid_stream_url(item.get("url"))
        if url:
            unique.setdefault(url, item)
    if not unique:
        print("No valid ALBASHA/Sarib streams; preserving the existing M3U playlists.")
        return

    def build_lines(include_vlc_options: bool) -> list[str]:
        lines = ["#EXTM3U"]
        for item in unique.values():
            name = clean(item.get("name"), "Live channel")
            group = clean(item.get("group") or item.get("provider"), "Live TV")
            logo = valid_url(item.get("logo"))
            raw_id = clean(item.get("id") or name)
            channel_id = f"{item.get('provider', 'live')}:{raw_id}"
            lines.append(
                f'#EXTINF:-1 tvg-id="{channel_id}" tvg-name="{name}" '
                f'tvg-logo="{logo}" group-title="{group}",{name}'
            )
            headers = item.get("headers") if isinstance(item.get("headers"), dict) else {}
            for key, value in (headers.items() if include_vlc_options else []):
                key_lower = str(key).lower()
                header_value = clean(value)
                if key_lower == "user-agent":
                    lines.append("#EXTVLCOPT:http-user-agent=" + header_value)
                elif key_lower == "referer":
                    lines.append("#EXTVLCOPT:http-referrer=" + header_value)
            lines.append(valid_stream_url(item.get("url")))
        return lines

    output = ROOT / "public" / "playlist.m3u"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(build_lines(True)) + "\n", encoding="utf-8")
    (ROOT / "public" / "smarters.m3u").write_text(
        "\n".join(build_lines(False)) + "\n", encoding="utf-8"
    )
    (ROOT / "public" / "ottplayer.m3u").write_text(
        "\n".join(build_lines(False)) + "\n", encoding="utf-8"
    )
    print(f"Published {len(unique)} ALBASHA/Sarib streams; Yacine TV and Syria Live are disabled.")
    if failures:
        print("Some providers failed; successful provider results were retained: " + " | ".join(failures))


if __name__ == "__main__":
    main()
