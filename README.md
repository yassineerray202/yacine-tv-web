# Yacine TV Web — multi-provider M3U bridge

This repository provides a web player and a server-side playlist generator for three provider integrations: Yacine TV, Ostora, and Syria Live.

## Stable playlist endpoint

After deploying the API service, use:

```
https://YOUR-API-HOST/playlist.m3u
```

That is the combined playlist endpoint. Optional provider-specific playlists:

- `/playlist.m3u?provider=yacine`
- `/playlist.m3u?provider=ostora`
- `/playlist.m3u?provider=syria-live`

Provider diagnostics:

```
https://YOUR-API-HOST/providers
```

The endpoint discovers channels and resolves current stream URLs at request time. It does not commit temporary stream URLs to GitHub. If a provider is unavailable or returns no direct media URLs, that provider contributes no entries; the bridge does not invent placeholder channels.

## Provider adapters

### Yacine TV

The adapter follows the provider flow found in the supplied CloudStream source: fetch categories, fetch each category's channels, and request each channel's stream list when building the playlist. The existing bridge handles the provider's timestamp-header response format and proxies stream requests with the stream-supplied headers.

The upstream API hosts can change or become unavailable. This integration does not call Firebase Remote Config as the official app, impersonate the official Android app, or bypass DRM. If the provider changes its API or requires an unavailable authorization flow, the Yacine adapter reports an upstream error rather than fabricating results.

### Ostora

The Ostora adapter supports a standard Xtream-compatible account configured by the repository owner at deployment time. It calls `player_api.php` for live categories and live streams, then builds the corresponding live stream URLs.

Set these environment variables on the API service:

- `OSTORA_XTREAM_BASE_URL` — current authorized server base URL, without `/player_api.php`.
- `OSTORA_XTREAM_USERNAME` — current account username.
- `OSTORA_XTREAM_PASSWORD` — current account password.
- `OSTORA_STREAM_EXTENSION` — optional; defaults to `ts`.

No old server address, username, or password from previous conversations or uploaded catalogues is embedded in this repository. Configure only a current account you are authorized to use. Credentials are never returned by `/providers`, although standard Xtream M3U stream URLs necessarily contain account credentials.

### Syria Live

The adapter reads the public match pages identified by the supplied CloudStream provider source (default base: `https://getkoora.quest`) and includes only direct HLS (`.m3u8`) or DASH (`.mpd`) URLs openly present in a public match page or its iframe.

It intentionally does not reproduce the plugin's private signed-token generation, decode obfuscated player configuration, forge signatures, or bypass stream access controls. If the website only exposes signed/obfuscated player configuration rather than a public direct media URL, the adapter reports no direct streams for that page.

Optional environment variable:

- `SYRIA_LIVE_BASE_URL` — public site base URL, if the provider changes its website domain.

## API routes

- `GET /health` — service health.
- `GET /health/upstream` — checks the Yacine upstream API.
- `GET /providers` — provider configuration and playlist routes; never returns account secrets.
- `GET /categories` — Yacine categories for the web player.
- `GET /categories/{id}/channels` — Yacine category channels.
- `GET /channel/{id}` — current Yacine stream sources for a channel.
- `GET /playlist.m3u` — combined dynamic M3U.
- `GET /playlist.m3u?provider=...` — provider-specific M3U.
- `GET /play/{token}` — short-lived playback proxy for Yacine streams.

## Deploy

1. Connect this repository to Render.
2. Create a Blueprint deployment from `render.yaml`.
3. Wait for both the API and static website services to deploy.
4. Open the API service's `/health` endpoint.
5. Open `/providers` to check provider configuration.
6. Add current Ostora account settings to the API service environment if you want Ostora included.
7. Add the API service's public host plus `/playlist.m3u` to your IPTV player.

The repository's GitHub Pages workflow can publish the static frontend, but GitHub Pages cannot run the Python API. The dynamic M3U endpoint requires the Render API service (or another Python host).

## Local development

Backend:

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Frontend:

```bash
npm install
VITE_PROVIDER_API_BASE_URL=http://localhost:8000 npm run dev
```

Tests:

```bash
python -m unittest discover -s backend -p "test_*.py"
```

## Reliability notes

The playlist URL remains stable, but the underlying provider streams can expire, go offline, change domains, or require access that is not available to this bridge. Fetching the playlist again obtains fresh entries from providers that are currently reachable. A successful API deployment does not by itself prove that any particular channel is playable; test the generated M3U in the target IPTV player.
