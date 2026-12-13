#!/usr/bin/env python3
"""Check M3U channel URLs by fetching the HLS playlist and a media segment.

This is a network/reachability test, not a guarantee that a player can decode
or that the stream is authorized/available in every app. Signed URLs and
request headers are never printed.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen


@dataclass
class Channel:
    name: str
    url: str = ""
    headers: dict[str, str] | None = None


def parse_playlist(path: Path) -> list[Channel]:
    channels: list[Channel] = []
    current: Channel | None = None
    pending_headers: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#EXTINF"):
            name = line.rsplit(",", 1)[-1].strip() or "Unnamed channel"
            current = Channel(name=name, headers={})
            channels.append(current)
            pending_headers = {}
        elif line.startswith("#EXTVLCOPT:") and current:
            option = line.partition(":")[2]
            key, sep, value = option.partition("=")
            if sep:
                if key.lower() == "http-user-agent":
                    pending_headers["User-Agent"] = value
                elif key.lower() == "http-referrer":
                    pending_headers["Referer"] = value
                elif key.lower() == "http-header":
                    hname, eq, hvalue = value.partition("=")
                    if eq:
                        pending_headers[hname] = hvalue
            current.headers = pending_headers.copy()
        elif not line.startswith("#") and current:
            current.url = line
            current.headers = pending_headers.copy()
            current = None
            pending_headers = {}
    return [c for c in channels if c.url]


def fetch(url: str, headers: dict[str, str], timeout: float, byte_range: bool = False):
    request_headers = {"User-Agent": "Mozilla/5.0 (compatible; M3U-Channel-Checker/1.0)"}
    request_headers.update(headers or {})
    if byte_range:
        request_headers["Range"] = "bytes=0-1023"
    req = Request(url, headers=request_headers, method="GET")
    with urlopen(req, timeout=timeout) as response:
        body = response.read(1024 * 1024 if not byte_range else 2048)
        return response.status, response.geturl(), response.headers.get("Content-Type", ""), body


def check_channel(channel: Channel, timeout: float) -> tuple[str, str]:
    parsed = urlparse(channel.url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return "BAD_URL", "URL is not a valid HTTP(S) address"
    headers = channel.headers or {}
    try:
        status, final_url, content_type, body = fetch(channel.url, headers, timeout)
    except HTTPError as exc:
        return f"HTTP_{exc.code}", "Playlist request was rejected"
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        reason = getattr(exc, "reason", exc)
        return "NETWORK_ERROR", type(reason).__name__

    if not 200 <= status < 300:
        return f"HTTP_{status}", "Playlist request failed"
    text = body.decode("utf-8", errors="replace")
    if "#EXTM3U" not in text[:4096]:
        if "text/html" in content_type.lower() or re.search(r"<html|<!doctype", text[:1000], re.I):
            return "NOT_HLS", "Server returned an HTML page, not an HLS playlist"
        return "NOT_HLS", "Response does not contain an HLS #EXTM3U header"

    # Resolve one actual media URI. For master playlists, choose the first
    # variant playlist; then resolve its first segment.
    playlist_url = final_url
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    uri_lines = [x for x in lines if not x.startswith("#")]
    if not uri_lines:
        return "EMPTY_HLS", "HLS playlist contains no media references"

    first_uri = uri_lines[0]
    child_url = urljoin(playlist_url, first_uri)
    if "#EXT-X-STREAM-INF" in text:
        try:
            child_status, child_final, _, child_body = fetch(child_url, headers, timeout)
            if not 200 <= child_status < 300 or b"#EXTM3U" not in child_body[:4096]:
                return "MASTER_ONLY_FAIL", "Master playlist loaded but its variant did not"
            child_text = child_body.decode("utf-8", errors="replace")
            child_lines = [x.strip() for x in child_text.splitlines() if x.strip() and not x.startswith("#")]
            if not child_lines:
                return "EMPTY_MEDIA", "Variant playlist contains no segment references"
            playlist_url = child_final
            child_url = urljoin(playlist_url, child_lines[0])
        except HTTPError as exc:
            return f"VARIANT_HTTP_{exc.code}", "Variant playlist request failed"
        except (URLError, TimeoutError, OSError, ValueError) as exc:
            reason = getattr(exc, "reason", exc)
            return "VARIANT_NETWORK_ERROR", type(reason).__name__

    try:
        segment_status, _, segment_type, segment_body = fetch(child_url, headers, timeout, byte_range=True)
        if 200 <= segment_status < 300 and segment_body:
            return "OK", f"Playlist and first segment reachable (HTTP {segment_status})"
        return "SEGMENT_FAIL", f"Segment returned HTTP {segment_status}"
    except HTTPError as exc:
        return f"SEGMENT_HTTP_{exc.code}", "Playlist loaded but first segment request failed"
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        reason = getattr(exc, "reason", exc)
        return "SEGMENT_NETWORK_ERROR", type(reason).__name__


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("playlist", nargs="?", default="public/smarters.m3u", help="M3U file (default: public/smarters.m3u)")
    parser.add_argument("--timeout", type=float, default=12.0, help="per-request timeout in seconds")
    parser.add_argument("--csv", dest="csv_path", help="also write a CSV report")
    args = parser.parse_args()

    path = Path(args.playlist)
    if not path.is_file():
        print(f"Playlist not found: {path}", file=sys.stderr)
        return 2
    channels = parse_playlist(path)
    if not channels:
        print("No channel entries found.", file=sys.stderr)
        return 2

    results = []
    print(f"Checking {len(channels)} channels in {path} (playlist + one segment each)...")
    for index, channel in enumerate(channels, 1):
        status, detail = check_channel(channel, args.timeout)
        results.append((channel.name, status, detail))
        print(f"[{status:22}] {index:>3}/{len(channels)}  {channel.name} — {detail}")
        time.sleep(0.05)

    counts: dict[str, int] = {}
    for _, status, _ in results:
        counts[status] = counts.get(status, 0) + 1
    print("\nSummary:")
    for status, count in sorted(counts.items()):
        print(f"  {status}: {count}")
    print("\nNote: OK means the playlist and one segment were reachable, not that playback/decoding is guaranteed.")

    if args.csv_path:
        with open(args.csv_path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["channel", "status", "details"])
            writer.writerows(results)
        print(f"CSV report saved to {args.csv_path}")

    return 0 if all(status == "OK" for _, status, _ in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
