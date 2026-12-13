# Yacine TV — automatically refreshed M3U playlists

This repository uses GitHub Actions to read the Yacine TV catalogue API, decode its native catalogue response format, fetch current non-DRM stream URLs, and publish static M3U playlists through GitHub Pages. **No Render service, external backend, API key, or proxy host is required.**

## IPTV Smarters playlist

Use this URL in IPTV Smarters:

`https://yassineerray202.github.io/yacine-tv-web/smarters.m3u`

Other published playlists:

- `https://yassineerray202.github.io/yacine-tv-web/playlist.m3u`
- `https://yassineerray202.github.io/yacine-tv-web/ottplayer.m3u`

## Automatic refresh

- GitHub Actions attempts a refresh every **5 minutes**.
- It also runs after relevant code changes and can be started manually from **Actions → Refresh Yacine playlists → Run workflow**.
- Each refresh reads the Yacine categories and channel list, then requests current stream URLs from `channel/{id}`.
- The APK-native catalogue decoder uses the response header `t` and the fixed native prefix implemented in `backend/main.py`. No response-key secret is required.
- Only non-DRM HTTPS stream sources are published.
- If Yacine returns no usable channels or the API is unavailable, the workflow fails and keeps the last known-good playlist files.
- GitHub Pages publishes the refreshed files after the workflow commits them.

## Important playback note

This is a static playlist refresh, not a live proxy. Stream URLs are refreshed on the five-minute schedule, but a provider may expire a URL sooner or restrict playback by region, app, IP address, or request headers. A playlist refresh cannot guarantee that every stream remains playable between runs. Protected/DRM streams are not decrypted or bypassed.

## Local tests

```bash
pip install -r backend/requirements.txt
python scripts/test_playlist_format.py
python scripts/test_static_import.py
python -m unittest discover -s backend -p "test_*.py"
```
