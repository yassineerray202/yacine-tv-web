#!/usr/bin/env python3
"""Import an authorized public HTTPS M3U feed into static Smarters playlists.

The importer rejects credential-bearing, HTTP, private/reserved and non-public
hosts (including DNS resolutions to private addresses). It checks each media
URL before publishing and preserves the previous playlist if the feed fails or
no channels are reachable. No stream URLs are printed.
"""
from __future__ import annotations

import ipaddress
import os
import re
import socket
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"
TIMEOUT = float(os.getenv("CHANNEL_CHECK_TIMEOUT", "12"))
FEED_URL = os.getenv("EXTERNAL_M3U_URL", "").strip()
UA = "Mozilla/5.0 (compatible; StaticM3UImporter/1.0)"


def public_https_url(value: str) -> str:
    value = value.strip()
    p = urlsplit(value)
    if p.scheme != "https" or not p.hostname or p.username or p.password:
        raise ValueError("Only credential-free public HTTPS URLs are allowed")
    if p.port not in (None, 443):
        raise ValueError("Non-standard ports are not allowed")
    host = p.hostname.rstrip(".").lower()
    if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
        raise ValueError("Local hostnames are not allowed")
    try:
        addresses = {ipaddress.ip_address(x[4][0].split("%")[0])
                     for x in socket.getaddrinfo(host, p.port or 443, type=socket.SOCK_STREAM)}
    except (OSError, ValueError):
        raise ValueError("Host did not resolve")
    if not addresses or any(not a.is_global for a in addresses):
        raise ValueError("Private or reserved network destinations are not allowed")
    return value


class PublicHTTPSRedirectHandler(HTTPRedirectHandler):
    """Validate every redirect target before urllib makes the next request."""
    max_redirections = 5
    max_repeats = 2

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        destination = urljoin(req.full_url, newurl)
        public_https_url(destination)
        return super().redirect_request(req, fp, code, msg, headers, destination)


# The old importer referenced opener without ever creating it.
opener = build_opener(PublicHTTPSRedirectHandler())


def fetch(url: str, limit: int = 5 * 1024 * 1024) -> tuple[bytes, str]:
    current = public_https_url(url)
    req = Request(current, headers={"User-Agent": UA, "Accept": "application/vnd.apple.mpegurl,audio/mpegurl,*/*"})
    try:
        with opener.open(req, timeout=TIMEOUT) as response:
            final = public_https_url(response.geturl())
            data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError("Feed exceeds size limit")
            return data, final
    except HTTPError as exc:
        raise ValueError(f"Feed returned HTTP {exc.code}") from exc
    except URLError as exc:
        raise ValueError("Feed could not be reached") from exc


def parse_m3u(data: bytes, base_url: str) -> list[tuple[str, str]]:
    text = data.decode("utf-8-sig", errors="replace")
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    if not lines or lines[0] != "#EXTM3U":
        raise ValueError("Feed is not a valid M3U playlist")
    entries: list[tuple[str, str]] = []
    name = "Live channel"
    for line in lines[1:]:
        if line.startswith("#EXTINF:"):
            name = line.rsplit(",", 1)[-1].strip() or "Live channel"
        elif line.startswith("#"):
            continue
        else:
            url = public_https_url(urljoin(base_url, line))
            entries.append((re.sub(r"[\r\n\x00-\x1f]", " ", name)[:160], url))
            name = "Live channel"
    if not entries:
        raise ValueError("Feed contains no media entries")
    return entries


def looks_like_media(data: bytes, url: str) -> bool:
    """Reject HTML/error pages masquerading as reachable stream URLs."""
    sample = data[:8192].lstrip(b"\xef\xbb\xbf\x00\r\n\t ")
    lower = sample[:1024].lower()
    if not sample or lower.startswith((b"<!doctype html", b"<html", b"<?xml")):
        return False
    if b"#extm3u" in sample[:4096].lower():
        return True
    path = urlsplit(url).path.lower()
    # MPEG-TS packets begin with sync byte 0x47 at 188-byte intervals.
    if len(data) >= 376 and data[0] == 0x47 and data[188] == 0x47:
        return True
    # ISO BMFF (MP4) commonly advertises an ftyp box near the beginning.
    if b"ftyp" in data[:64]:
        return True
    # Recognizable audio containers/frames.
    if data.startswith((b"ID3", b"OggS", b"fLaC")) or data[:2] == b"\xff\xfb":
        return True
    # A playlist-looking URL must return a manifest, not an arbitrary page.
    if path.endswith((".m3u8", ".m3u")):
        return False
    return False


def reachable(url: str) -> bool:
    try:
        data, final = fetch(url, limit=1024 * 1024)
        return public_https_url(final) == final and looks_like_media(data, final)
    except (ValueError, OSError):
        return False


def main() -> int:
    if not FEED_URL:
        print("EXTERNAL_M3U_URL is not configured; leaving the committed last-known-good playlist unchanged.")
        return 0
    try:
        data, final_feed = fetch(FEED_URL)
        candidates = parse_m3u(data, final_feed)
        seen: set[str] = set()
        lines = ["#EXTM3U"]
        checked = 0
        for name, url in candidates:
            if url in seen:
                continue
            seen.add(url)
            if not reachable(url):
                continue
            safe_name = name.replace('"', "'")
            lines.extend([f'#EXTINF:-1 tvg-name="{safe_name}" group-title="Imported",{safe_name}', url])
            checked += 1
        if checked == 0:
            raise ValueError("No imported channel passed reachability checks; preserving last-known-good playlist")
        content = "\n".join(lines) + "\n"
        PUBLIC.mkdir(parents=True, exist_ok=True)
        # Header-free variants for IPTV Smarters and OTTPlayer.
        for filename in ("smarters.m3u", "ottplayer.m3u", "playlist.m3u"):
            target = PUBLIC / filename
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=PUBLIC, delete=False) as tmp:
                tmp.write(content)
                temp_name = tmp.name
            os.replace(temp_name, target)
        print(f"Imported {checked} reachable channels; duplicates removed={len(candidates)-len(seen)}.")
        return 0
    except Exception as exc:
        print(f"External M3U import failed ({type(exc).__name__}); preserving last-known-good playlist.")
        print(str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
