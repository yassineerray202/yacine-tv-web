# Yacine TV Web — GitHub Pages M3U publisher

This repository publishes the static website and a refreshable M3U playlist directly through **GitHub Pages**. No Render service or separate Python hosting service is used for the published playlist.

## Playlist URL

After the first successful **Build and publish GitHub Pages playlist** workflow run, the playlist is available at:

```
https://yassineerray202.github.io/yacine-tv-web/playlist.m3u
```

The workflow refreshes the playlist every 30 minutes and can also be started manually from the GitHub **Actions** tab.

## How it works

1. GitHub Actions runs `scripts/generate_playlist.py`.
2. The generator requests the currently available Yacine TV catalogue and stream URLs, and checks the optional Ostora and Syria Live adapters.
3. It writes `public/playlist.m3u`.
4. Vite builds the site with that playlist included in `dist/playlist.m3u`.
5. GitHub Pages publishes the site and playlist together.

The playlist URL remains stable. The channel list is a snapshot refreshed by the scheduled workflow, not a live API request on every IPTV-player refresh. Provider streams can still expire or go offline between refreshes.

## Optional GitHub Actions settings

For Ostora, add these under **Repository → Settings → Secrets and variables → Actions → New repository secret**:

- `OSTORA_XTREAM_BASE_URL`
- `OSTORA_XTREAM_USERNAME`
- `OSTORA_XTREAM_PASSWORD`

Optional variables:

- `OSTORA_STREAM_EXTENSION` — defaults to `ts`.
- `SYRIA_LIVE_BASE_URL` — defaults to the public site configured in the adapter.
- `YACINE_API_FALLBACKS` — comma-separated Yacine API base URLs, if the provider changes them.

Optional secrets:

- `YACINE_API_BASE_URL`
- `YACINE_RESPONSE_KEY` — only if the provider's response key has legitimately changed and you have the correct authorized value.

Never put account credentials in source files or commit them to Git.

## Provider limitations

- **Yacine TV:** The workflow follows the public category → channels → stream-list API flow already implemented in this project. If the upstream API host is unreachable or changes its access requirements, Yacine channels will not appear until the provider endpoint is reachable again.
- **Ostora:** Requires a current Xtream-compatible account you are authorized to use, configured with the repository secrets above.
- **Syria Live:** Only openly published direct HLS/DASH URLs are included. The generator does not forge signed tokens, decode protected player configurations, or bypass access controls.

## Important GitHub Pages limitation

GitHub Pages is static hosting. It cannot run the FastAPI backend or a server-side playback proxy. This GitHub Pages playlist therefore contains direct provider stream URLs and any supported M3U header directives. Streams that require a custom server-side proxy or protected playback flow cannot be made playable by GitHub Pages alone.

## Manual refresh

1. Open the repository on GitHub.
2. Select **Actions**.
3. Open **Build and publish GitHub Pages playlist**.
4. Press **Run workflow** and wait for the deployment job to succeed.

The scheduled workflow also refreshes the playlist every 30 minutes.

## Local development

```bash
npm ci
npm run build
```

To test the playlist generator locally:

```bash
pip install -r backend/requirements.txt
python scripts/generate_playlist.py
```
