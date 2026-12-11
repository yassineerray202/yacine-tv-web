# Yacine TV Web — refreshable M3U

This repository generates a fresh M3U from the Yacine TV plugin API and publishes the result as a normal GitHub file. No JSON export file is needed.

## M3U URL

Use this stable playlist URL in your IPTV player:

```
https://raw.githubusercontent.com/yassineerray202/yacine-tv-web/main/public/playlist.m3u
```

The file is refreshed automatically every 30 minutes and can be refreshed manually from **GitHub → Actions → Refresh and publish M3U playlist → Run workflow**.

The latest committed file is a real generated playlist, not a placeholder. The current generated snapshot contains 270 channel entries with stream URLs and the provider-supplied Referer/User-Agent headers.

## How refresh works

1. GitHub Actions reads the current Yacine categories.
2. It requests each category's channels.
3. It requests current stream sources for each channel.
4. It keeps only HTTP(S), non-DRM sources and preserves the headers returned by the provider.
5. It writes `public/playlist.m3u` and commits the refreshed file.
6. Your IPTV player keeps using the same raw GitHub playlist URL; reload the playlist to fetch the latest snapshot.

The stream links observed in the supplied CloudStream capture include expiry timestamps. The scheduled refresh replaces those links before their observed five-hour expiry window.

## Per-channel retry refresh

The FastAPI backend also has a stable Yacine URL:

```
https://YOUR-API-HOST/watch/CHANNEL_ID
```

Every playback attempt requests a fresh stream URL and headers from the Yacine API. It skips DRM-marked sources and tries another returned non-DRM source if the first source fails before playback begins. The dynamic backend playlist is:

```
https://YOUR-API-HOST/playlist.m3u?provider=yacine
```

This immediate per-channel refresh requires the FastAPI service to be deployed using `render.yaml`. GitHub raw file hosting is static and cannot run the `/watch/{channel_id}` endpoint.

## CloudStream capture findings

The supplied PCAP showed the plugin using `def90.ycnapi.com`. Catalogue requests use HTTPS, while channel-detail requests use HTTP. The bridge now follows that split and uses the same OkHttp User-Agent and gzip request encoding observed in the capture.

The capture also showed Yacine channel IDs including 1424–1429. The generator discovers the full catalogue from the API rather than hardcoding those IDs.

## Current provider coverage

- **Yacine TV:** Generated from the plugin API. The latest verified generator run produced 270 unique M3U entries.
- **Ostora:** Not included until a current authorized Xtream-compatible account is configured with `OSTORA_XTREAM_BASE_URL`, `OSTORA_XTREAM_USERNAME`, and `OSTORA_XTREAM_PASSWORD`.
- **Syria Live:** Only public direct HLS/DASH links are included. Protected or signed player configurations are not decoded or bypassed.

## Manual refresh

1. Open the repository's **Actions** tab.
2. Select **Refresh and publish M3U playlist**.
3. Press **Run workflow**.
4. Wait for the run to finish, then reload the same raw M3U URL in your IPTV player.

## Important limitation

A static M3U file cannot detect a playback failure inside an IPTV player. It refreshes on the 30-minute schedule or when the workflow is run manually. For per-channel refresh every time the player retries, deploy the FastAPI backend and use its dynamic playlist URL.
