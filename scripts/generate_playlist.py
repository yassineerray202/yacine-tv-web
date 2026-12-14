#!/usr/bin/env python3
"""Generate M3U playlists exclusively from the Sarib GitHub catalogue."""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from providers import ntv_live_entries, refresh_sarib_metadata, sarib_channels_entries  # noqa: E402


def clean(value: object, fallback: str = "") -> str:
    raw = str(value or fallback)
    raw = "".join(ch for ch in raw if not unicodedata.category(ch).startswith("C"))
    return re.sub(r'[\r\n"]', " ", raw).strip()


def build_lines(entries: list[dict], include_vlc_options: bool) -> list[str]:
    lines = ["#EXTM3U"]
    for item in entries:
        url = clean(item.get("url"))
        if not url.startswith("https://"):
            continue
        name = clean(item.get("name"), "Live channel")
        group = clean(item.get("group") or "Sarib TV")
        logo = clean(item.get("logo"))
        channel_id = clean(item.get("id") or name)
        provider = clean(item.get("provider") or "Sarib TV")
        lines.append(
            f'#EXTINF:-1 tvg-id="{provider}:{channel_id}" tvg-name="{name}" '
            f'tvg-logo="{logo}" group-title="{group}",{name}'
        )
        # The provider adapter intentionally emits no private player headers.
        lines.append(url)
    return lines


def main() -> None:
    public = ROOT / "public"
    public.mkdir(parents=True, exist_ok=True)

    metadata = refresh_sarib_metadata(public / "sarib-channels.json")
    print(f"Sarib catalogue refreshed: {metadata['channels']} channels, {metadata['categories']} categories")

    sarib_entries, sarib_status = sarib_channels_entries()
    ntv_entries, ntv_status = ntv_live_entries()
    print(f"Sarib provider: {len(sarib_entries)} compatible public HTTPS streams ({sarib_status.get('status', 'unknown')})")
    print(f"NTV live source: {len(ntv_entries)} current live events ({ntv_status.get('status', 'unknown')})")
    entries = sarib_entries + ntv_entries
    if not entries:
        print("No compatible streams returned; preserving last-known-good playlists.")
        return

    unique: dict[str, dict] = {}
    for item in entries:
        url = clean(item.get("url"))
        if url.startswith("https://"):
            unique.setdefault(url, item)
    if not unique:
        print("No unique compatible streams; preserving last-known-good playlists.")
        return

    safe_entries = list(unique.values())
    (public / "playlist.m3u").write_text(
        "\n".join(build_lines(safe_entries, True)) + "\n", encoding="utf-8"
    )
    for filename in ("smarters.m3u", "ottplayer.m3u"):
        (public / filename).write_text(
            "\n".join(build_lines(safe_entries, False)) + "\n", encoding="utf-8"
        )
    print(f"Published {len(safe_entries)} channels from Sarib + NTV to all three playlists.")


if __name__ == "__main__":
    main()
