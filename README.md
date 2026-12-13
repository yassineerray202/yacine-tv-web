# Yacine TV Web — refreshable M3U

This repository contains a GitHub Pages website, a static M3U snapshot generator, and a FastAPI playback bridge.

## Important: which playlist should I use?

The GitHub-hosted M3U is a **static snapshot**:

```
https://raw.githubusercontent.com/yassineerray202/yacine-tv-web/main/public/smarters.m3u
```

The Smarters file contains stable `/watch/{channel_id}` links for Yacine channels when the Render backend is configured. A successful refresh does **not** prove that every upstream stream can be opened by IPTV Smarters; it only confirms playlist generation.

The generated Smarters playlist is the recommended option for IPTV Smarters. The backend resolves a fresh non-DRM source each time a channel is opened and rewrites HLS/DASH media references through the proxy. For VLC, the backend also offers a dynamic playlist:

```
https://YOUR-API-HOST/playlist.m3u?provider=yacine
```

The backend resolves a fresh non-DRM source when VLC opens a channel, sends the provider headers upstream, and rewrites HLS/DASH manifest references through the proxy. It does not bypass DRM or paid protections.

### Static playlist formats

The refresh job publishes three deliberately different variants:

- `playlist.m3u` — VLC-oriented output; retains supported `#EXTVLCOPT` User-Agent/Referer directives for direct non-Yacine provider URLs.
- `smarters.m3u` — IPTV Smarters-friendly output; never includes `#EXTVLCOPT` directives.
- `ottplayer.m3u` — header-free OTTPlayer variant; intentionally omits VLC-only directives.

When `PUBLIC_API_URL` is configured, Yacine entries in all three variants use the stable `/watch/{channel_id}` backend route rather than publishing temporary upstream URLs. Other providers remain direct where supported.

The parser regression test validates every generated file's `#EXTINF`/URL pairing, unique `tvg-id` values, absence of VLC directives in Smarters, and absence of direct signed Yacine URLs when proxy mode is enabled. Run it with:

```bash
python scripts/test_playlist_format.py
```

## Deploy the playback backend

1. Open [Deploy to Render](https://render.com/deploy?repo=https://github.com/yassineerray202/yacine-tv-web) and sign in to Render.
2. Render reads `render.yaml`; review the Blueprint and create the services. When prompted, enter `YACINE_RESPONSE_KEY` directly in Render as a secret (never in chat).
3. Wait for the `yacine-tv-api` service to finish deploying.
4. Copy its public service URL (for example, `https://your-api-name.onrender.com`).
5. Check `https://YOUR-API-HOST/health`, then `https://YOUR-API-HOST/health/upstream`.
6. In GitHub, open **Settings → Secrets and variables → Actions** and add repository secret `YACINE_RESPONSE_KEY` with the same private value you entered in Render. Under **Variables**, add `PUBLIC_API_URL` with the exact Render API URL, including `https://` and no trailing slash.
7. Run **Actions → Check and refresh channel links → Run workflow**. After it completes successfully, use `https://yassineerray202.github.io/yacine-tv-web/smarters.m3u` in IPTV Smarters.

The free Render web service may sleep when idle, so its first request can take longer while it wakes. The backend URL must be a real deployed Render URL; GitHub Pages and raw GitHub URLs cannot execute FastAPI routes.

## Static playlist refresh

GitHub Actions refreshes the static M3U snapshot on its 10-minute schedule and after relevant source-code changes. You can also run **Check and refresh channel links** manually from the repository's Actions tab.

Refresh workflow success means the catalogue was fetched and the generated files were committed. It is not a live playback test.

## Test whether channels are reachable

Run the channel checker from the repository root after installing the backend requirements (or with Python's standard library only):

```bash
python scripts/test_channels.py public/smarters.m3u --timeout 12 --csv channel-test-results.csv
```

The checker requests each channel URL, validates the HLS manifest, follows the first variant playlist when present, and requests the first media segment. It prints a per-channel status and can write a CSV report. It does not print signed URLs or token query strings.

- `OK`: manifest and first segment were reachable from the machine running the test.
- `HTTP_*` / `SEGMENT_HTTP_*`: the server rejected a playlist or segment request.
- `NOT_HLS`: the URL returned something other than an HLS manifest.
- `NETWORK_ERROR`: DNS, TLS, connection, or timeout failure.

This is a reachability check, not proof of successful video decoding or compatibility with IPTV Smarters. Run it from a network similar to the device/player being used; a stream can be reachable from GitHub Actions but blocked on another network, or vice versa. A static M3U also cannot make a player send arbitrary provider headers unless that player supports them.

## Backend endpoints

- `/health` — confirms the service is running.
- `/health/upstream` — checks whether the Yacine catalogue API can be reached.
- `/categories` and `/categories/{id}/channels` — catalogue.
- `/channel/{id}` — current non-DRM stream sources.
- `/watch/{id}` — stable per-channel URL; resolves a fresh source for each open/retry.
- `/playlist.m3u?provider=yacine` — dynamic playlist using the playback proxy.

## Provider behaviour and limitations

- **Yacine TV:** discovered from the configured plugin API; DRM-marked sources are skipped.
- **Syria Live:** only publicly exposed direct HLS/DASH media URLs are supported; protected or obfuscated player flows are not decoded.

## Troubleshooting IPTV Smarters

If the playlist has no Yacine channels, check that the GitHub Actions secret `YACINE_RESPONSE_KEY` and variable `PUBLIC_API_URL` are configured, then rerun the refresh workflow. If playback fails, check the Render `/health` and `/health/upstream` endpoints. A refresh or catalogue check is not proof that media segments are playable.

## Troubleshooting VLC

If VLC says “Your input can't be opened” for the static GitHub playlist, first test the dynamic Render playlist. If the dynamic playlist also fails, check `/health/upstream` and inspect the VLC error log for the HTTP status returned by the upstream. Do not assume a successful GitHub Actions refresh means a channel is playable.
