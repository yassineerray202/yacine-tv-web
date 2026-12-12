# Yacine TV Web — refreshable M3U

This repository contains a GitHub Pages website, a static M3U snapshot generator, and a FastAPI playback bridge.

## Important: which playlist should I use?

The GitHub-hosted M3U is a **static snapshot**:

```
https://raw.githubusercontent.com/yassineerray202/yacine-tv-web/main/public/smarters.m3u
```

It contains provider-returned stream URLs and VLC header directives when supplied. A successful playlist refresh does **not** prove that every upstream stream can be opened by VLC. Some upstreams may reject direct player requests or require headers/redirect handling that a static M3U cannot reliably provide.

For channels that require provider headers or fresh signed URLs, use the **dynamic backend playlist** after deploying the Render Blueprint:

```
https://YOUR-API-HOST/playlist.m3u?provider=yacine
```

The backend resolves a fresh non-DRM source when VLC opens a channel, sends the provider headers upstream, and rewrites HLS/DASH manifest references through the proxy. It does not bypass DRM or paid protections.

## Deploy the playback backend

1. Open the repository in GitHub and choose **Deploy to Render** / create a new Blueprint from this repository.
2. Render reads `render.yaml` and creates the FastAPI service and static website.
3. Wait for the `yacine-tv-api` service to finish deploying.
4. Copy its public service URL (for example, `https://your-api-name.onrender.com`).
5. Check `https://YOUR-API-HOST/health`, then `https://YOUR-API-HOST/health/upstream`.
6. Add `https://YOUR-API-HOST/playlist.m3u?provider=yacine` to VLC.

The free Render web service may sleep when idle, so its first request can take longer while it wakes. The backend URL must be a real deployed Render URL; GitHub Pages and raw GitHub URLs cannot execute FastAPI routes.

## Static playlist refresh

GitHub Actions refreshes the static M3U snapshot on its 10-minute schedule and after relevant source-code changes. You can also run **Check and refresh channel links** manually from the repository's Actions tab.

Refresh workflow success means the catalogue was fetched and the generated files were committed. It is not a live playback test.

## Backend endpoints

- `/health` — confirms the service is running.
- `/health/upstream` — checks whether the Yacine catalogue API can be reached.
- `/categories` and `/categories/{id}/channels` — catalogue.
- `/channel/{id}` — current non-DRM stream sources.
- `/watch/{id}` — stable per-channel URL; resolves a fresh source for each open/retry.
- `/playlist.m3u?provider=yacine` — dynamic playlist using the playback proxy.

## Provider behaviour and limitations

- **Yacine TV:** discovered from the configured plugin API; DRM-marked sources are skipped.
- **Ostora:** requires an authorized Xtream-compatible account configured through Render environment variables.
- **Syria Live:** only publicly exposed direct HLS/DASH media URLs are supported; protected or obfuscated player flows are not decoded.

## Troubleshooting VLC

If VLC says “Your input can't be opened” for the static GitHub playlist, first test the dynamic Render playlist. If the dynamic playlist also fails, check `/health/upstream` and inspect the VLC error log for the HTTP status returned by the upstream. Do not assume a successful GitHub Actions refresh means a channel is playable.
