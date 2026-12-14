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

import main as yacine_api  # noqa: E402
from providers import albasha_live_entries, refresh_sarib_metadata, sarib_channels_entries, syria_live_entries  # noqa: E402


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
    http_only_dropped = 0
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
            print(f"Skipping Yacine category {category_id}: {str(getattr(exc, 'detail', exc))[:240]}")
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
                detail = str(getattr(exc, "detail", exc))
                print(f"Skipping Yacine channel {channel_id}: {detail[:240]}")
                # A 403 from the shared upstream API host is an access-level
                # failure, not a bad individual channel. Stop immediately
                # instead of issuing the same rejected request for hundreds
                # of channel IDs on every scheduled run.
                if "HTTPError: 403" in detail or "403 Client Error" in detail:
                    raise RuntimeError(
                        "Yacine upstream denied channel access with HTTP 403; "
                        "stopping this refresh early and preserving the last-known-good playlists."
                    ) from exc
                continue
            non_drm = [
                stream for stream in streams
                if not stream.get("drm") and valid_stream_url(stream.get("url"))
            ]
            public_api = os.getenv("PUBLIC_API_URL", "").strip().rstrip("/")
            usable = [stream for stream in non_drm if urlparse(valid_stream_url(stream.get("url"))).scheme == "https"]
            if public_api and non_drm and not usable:
                http_only_dropped += 1
                print(f"HTTP-only channel dropped (proxy requires HTTPS): {channel_name} [{category_name}]")
            for index, stream in enumerate(usable if public_api else non_drm, 1):
                stream_name = clean(stream.get("name"), f"Source {index}")
                display = channel_name if os.getenv("PUBLIC_API_URL", "").strip() or len(usable) == 1 else f"{channel_name} - {stream_name}"
                result.append({
                    "provider": "Yacine TV",
                    "id": channel_id,
                    "name": display,
                    "group": category_name,
                    "logo": channel.get("logo"),
                    "url": valid_stream_url(stream.get("url")),
                    "headers": stream.get("headers") if isinstance(stream.get("headers"), dict) else {},
                })
    if os.getenv('PUBLIC_API_URL', '').strip():
        print(f'HTTP-only Yacine channels dropped: {http_only_dropped}')
    return result


def main() -> None:
    # Catalogue responses are decoded with the native APK's fixed prefix
    # plus the response "t" header; no YACINE_RESPONSE_KEY secret is needed.
    public_api = os.getenv("PUBLIC_API_URL", "").strip().rstrip("/")
    if public_api and not public_api.startswith("https://"):
        raise SystemExit("Invalid PUBLIC_API_URL. When configured, it must be the HTTPS URL of your deployed backend.")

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
    try:
        syria, status = syria_live_entries()
        entries.extend(syria)
        print(f"Syria Live: {len(syria)} streams ({status.get('status', 'unknown')})")
    except Exception as exc:
        failures.append("Syria Live: " + str(exc)[:240])
        print(f"Syria Live unavailable: {failures[-1]}")

    # Keep the last-known-good files only when no provider returned fresh
    # usable entries. Yacine and ALBASHA can now refresh independently.
    if not entries:
        raise SystemExit(
            "All providers failed or returned no fresh usable streams; preserving existing playlists. "
            + " | ".join(failures)
        )

    unique: dict[str, dict] = {}
    for item in entries:
        url = valid_stream_url(item.get("url"))
        if not url:
            continue
        key = f"yacine:{item.get('id')}" if public_api and item.get("provider") == "Yacine TV" else url
        unique.setdefault(key, item)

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

    def build_lines(include_vlc_options: bool, proxy_yacine: bool) -> list[str]:
        lines = ["#EXTM3U"]
        for item in unique.values():
            name = clean(item.get("name"), "Live channel")
            group = clean(item.get("group") or item.get("provider"), "Live TV")
            logo = valid_url(item.get("logo"))
            raw_id = clean(item.get("id") or name)
            channel_id = f"{item.get('provider', 'live')}:{raw_id}" if item.get("provider") != "Yacine TV" else raw_id
            lines.append(
                f'#EXTINF:-1 tvg-id="{channel_id}" tvg-name="{name}" '
                f'tvg-logo="{logo}" group-title="{group}",{name}'
            )
            if proxy_yacine and item.get("provider") == "Yacine TV" and item.get("id"):
                lines.append(f"{public_api}/watch/{clean(item.get('id'))}")
            else:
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
                lines.append(valid_stream_url(item.get("url")))
        return lines

    lines = build_lines(include_vlc_options=True, proxy_yacine=bool(public_api))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Smarters must not receive VLC-only directives. All three variants use
    # the same /watch/{id} bridge for Yacine whenever the backend is configured.
    smarters_output = ROOT / "public" / "smarters.m3u"
    smarters_output.write_text("\n".join(build_lines(False, bool(public_api))) + "\n", encoding="utf-8")

    ottplayer_output = ROOT / "public" / "ottplayer.m3u"
    ottplayer_output.write_text("\n".join(build_lines(False, bool(public_api))) + "\n", encoding="utf-8")

    if not public_api:
        print("WARNING: PUBLIC_API_URL is unset; all playlists use direct upstream URLs. Deploy the backend and set PUBLIC_API_URL to enable fresh proxied playback.")
    proxied = sum(1 for item in unique.values() if public_api and item.get("provider") == "Yacine TV")
    direct = len(unique) - proxied
    print(f"Playlist totals: {len(unique)} entries; proxied={proxied}; direct={direct}; HTTP-dropped=reported above")
    print(f"Published playlist data: {len(unique)} unique streams -> {output}")
    print(f"Published Smarters-compatible M3U -> {smarters_output}")
    print(f"Published OTTPlayer header-free M3U -> {ottplayer_output}")
    if failures:
        print("Some providers failed; successful provider results were retained: " + " | ".join(failures))


if __name__ == "__main__":
    main()
