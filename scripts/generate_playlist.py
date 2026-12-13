#!/usr/bin/env python3
"""Generate a static M3U snapshot with fresh non-DRM URLs.

If every provider fails or returns no streams, retain the last known-good
playlist instead of replacing it with an empty file.
"""
from __future__ import annotations

import re
import sys
import time
import unicodedata
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

import main as yacine_api  # noqa: E402
from providers import ostora_live_entries, syria_live_entries  # noqa: E402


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
                print(f"Skipping Yacine channel {channel_id}: {type(exc).__name__}")
                continue
            usable = [
                stream for stream in streams
                if not stream.get("drm") and valid_stream_url(stream.get("url"))
            ]
            for index, stream in enumerate(usable, 1):
                stream_name = clean(stream.get("name"), f"Source {index}")
                display = channel_name if len(usable) == 1 else f"{channel_name} - {stream_name}"
                result.append({
                    "provider": "Yacine TV",
                    "id": channel_id,
                    "name": display,
                    "group": category_name,
                    "logo": channel.get("logo"),
                    "url": valid_stream_url(stream.get("url")),
                    "headers": stream.get("headers") if isinstance(stream.get("headers"), dict) else {},
                })
    return result


def main() -> None:
    entries: list[dict] = []
    failures: list[str] = []
    yacine: list[dict] = []

    try:
        yacine = yacine_entries()
        entries.extend(yacine)
        print(f"Yacine TV: {len(yacine)} fresh non-DRM streams")
        if not yacine:
            failures.append("Yacine TV returned zero fresh non-DRM streams")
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

    # Never replace the working playlists with a partial snapshot when the
    # primary Yacine source did not return fresh non-DRM streams.
    if not yacine:
        raise SystemExit(
            "Yacine refresh failed or returned no fresh streams; preserving existing playlists. "
            + " | ".join(failures)
        )

    unique: dict[str, dict] = {}
    for item in entries:
        url = valid_stream_url(item.get("url"))
        if url:
            unique.setdefault(url, item)

    output = ROOT / "public" / "playlist.m3u"
    if not unique:
        if output.exists() and output.stat().st_size > len("#EXTM3U"):
            print(
                "No fresh streams were available; preserving the existing "
                f"playlist ({output.stat().st_size} bytes)."
            )
            if failures:
                print("Refresh diagnostics: " + " | ".join(failures))
            return
        raise SystemExit(
            "No streams were generated and no previous playlist exists. "
            + " | ".join(failures)
        )

    lines = ["#EXTM3U"]
    for item in unique.values():
        add_entry(lines, item)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # IPTV Smarters does not understand VLC-only #EXTVLCOPT directives.
    # Build its playlist without those lines so they are not appended to
    # channel names by its parser. Header-dependent streams may still require
    # the backend proxy; a static M3U cannot attach arbitrary request headers.
    smarters_lines = ["#EXTM3U"]
    public_api = os.getenv("PUBLIC_API_URL", "").strip().rstrip("/")
    seen_proxy_channels: set[str] = set()
    for item in unique.values():
        if public_api and item.get("provider") == "Yacine TV" and item.get("id"):
            channel_id = clean(item.get("id"))
            if channel_id in seen_proxy_channels:
                continue
            seen_proxy_channels.add(channel_id)
            name = clean(item.get("name"), "Live channel")
            group = clean(item.get("group") or "Yacine TV")
            logo = valid_url(item.get("logo"))
            smarters_lines.append(
                f'#EXTINF:-1 tvg-id="{channel_id}" tvg-name="{name}" '
                f'tvg-logo="{logo}" group-title="{group}",{name}'
            )
            smarters_lines.append(f"{public_api}/watch/{channel_id}")
        else:
            add_entry(smarters_lines, item, include_vlc_options=False)
    if not public_api:
        print("WARNING: PUBLIC_API_URL is unset; Smarters entries still use direct upstream URLs. Deploy the backend and set the repository variable PUBLIC_API_URL to enable fresh proxied playback.")
    smarters_output = ROOT / "public" / "smarters.m3u"
    smarters_output.write_text("\n".join(smarters_lines) + "\n", encoding="utf-8")

    # Keep VLC-specific directives only in the VLC-oriented playlist.
    ottplayer_lines = ["#EXTM3U"]
    for item in unique.values():
        add_entry(ottplayer_lines, item, include_vlc_options=True)
    ottplayer_output = ROOT / "public" / "ottplayer.m3u"
    ottplayer_output.write_text("\n".join(ottplayer_lines) + "\n", encoding="utf-8")

    print(f"Published playlist data: {len(unique)} unique streams -> {output}")
    print(f"Published Smarters-compatible M3U -> {smarters_output}")
    print(f"Published OTTPlayer clean M3U -> {ottplayer_output}")
    if failures:
        print("Some providers failed; successful provider results were retained: " + " | ".join(failures))


if __name__ == "__main__":
    main()
