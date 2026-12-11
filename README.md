# Yacine TV Web — refreshable M3U publisher

This repository publishes the web player and a refreshable M3U playlist through GitHub Pages. The FastAPI backend also supports stable playback URLs that fetch fresh provider links whenever a channel is opened or retried.

## GitHub Pages playlist

After the **Build and publish GitHub Pages playlist** workflow succeeds, the static playlist is available at:

```
https://yassineerray202.github.io/yacine-tv-web/playlist.m3u
```

GitHub Actions refreshes this static snapshot every five minutes and can also be started manually from the Actions tab. GitHub Pages is static hosting, so this file contains the latest direct provider URLs captured at the last refresh. If a stream fails, refresh/reload the playlist in the IPTV player to receive the next snapshot.

## Automatic per-channel refresh (recommended)

When the FastAPI service is deployed, use its dynamic playlist endpoint:

```
https://YOUR-API-HOST/playlist.m3u?provider=yacine
```

Yacine entries use stable URLs in this format:

```
https://YOUR-API-HOST/watch/CHANNEL_ID
```

Every time the IPTV player opens or retries that channel, `/watch/{channel_id}` requests the channel's current stream list from the Yacine API, selects a non-DRM source, applies the returned Referer/User-Agent headers, and proxies the stream. If one source fails before playback begins, it tries the next returned source. The player does not need a newly copied M3U URL when an upstream token changes.

The FastAPI service is configured by `render.yaml`. GitHub Pages alone cannot run this dynamic endpoint or proxy.

## CloudStream capture update

The supplied PCAP showed CloudStream requesting:

- `/api/channel/1425`
- `/api/channel/1426`
- `/api/channel/1427`
- `/api/channel/1428`
- `/api/channel/1429`

The observed API host was `def90.ycnapi.com`. It returned fresh HLS links with an expiry parameter and per-stream Referer/User-Agent headers. This host is now the first Yacine API candidate, followed by the existing fallbacks. The capture did not include category responses, so the generator still discovers the complete catalogue through the categories API rather than inventing channel names from IDs alone.

## Providers

- **Yacine TV:** Calls the observed plugin API flow: categories → category channels → channel streams. Stream URLs and headers are fetched again on each dynamic playback attempt.
- **Ostora:** Optional Xtream-compatible account. Configure `OSTORA_XTREAM_BASE_URL`, `OSTORA_XTREAM_USERNAME`, and `OSTORA_XTREAM_PASSWORD` as backend environment variables or GitHub Actions secrets.
- **Syria Live:** Includes only openly published direct HLS/DASH URLs. It does not decode protected player configurations, forge signatures, or bypass access controls.

The bridge skips entries marked DRM-protected.

## Manual refresh

1. Open the repository's **Actions** tab.
2. Select **Build and publish GitHub Pages playlist**.
3. Press **Run workflow**.
4. Wait for the deployment to succeed, then reload the static M3U in your IPTV player.

The scheduled workflow runs every five minutes. The dynamic backend playlist does not need this scheduled refresh for Yacine links because it resolves fresh sources at playback time.

## Deployment

For the static playlist, enable GitHub Pages in **Settings → Pages** and select **GitHub Actions** as the build source if it is not already selected.

For per-channel auto-refresh, deploy the Python service using the repository's `render.yaml` Blueprint, then use the API host's `/playlist.m3u?provider=yacine` URL. The backend must be running for stable `/watch/{channel_id}` URLs to work.

## Limitations

- A stable M3U address does not make a provider stream permanently available. If the upstream channel itself is offline, refreshing cannot create a working source.
- Static GitHub Pages snapshots refresh every five minutes; they cannot react instantly to an IPTV player's playback error.
- Per-channel refresh-on-retry requires the FastAPI backend.
- DRM-protected streams are not played or bypassed.
