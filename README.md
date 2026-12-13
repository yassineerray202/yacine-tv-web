# Yacine TV + Iraq TV — automatically refreshed M3U playlists

This repository can publish Yacine TV and an authorized Iraq TV Xtream-compatible account into combined M3U playlists. Yacine uses its native catalogue decoder; Iraq TV uses the app-confirmed Xtream `player_api.php` actions and `.m3u8` URL pattern. **Iraq TV requires your own provider-issued account details.**

## IPTV Smarters playlist

Use this URL in IPTV Smarters:

`https://yassineerray202.github.io/yacine-tv-web/smarters.m3u`

Other published playlists:

- `https://yassineerray202.github.io/yacine-tv-web/playlist.m3u`
- `https://yassineerray202.github.io/yacine-tv-web/ottplayer.m3u`

## Automatic refresh

- GitHub Actions attempts a refresh every **5 minutes**.
- Iraq TV refresh uses the repository Actions secrets `IRAQ_XTREAM_BASE_URL`, `IRAQ_XTREAM_USERNAME`, and `IRAQ_XTREAM_PASSWORD`.
- Set the base URL to the HTTPS server URL only (no `/player_api.php` suffix). The workflow never prints the credentials.
- It also runs after relevant code changes and can be started manually from **Actions → Refresh Yacine playlists → Run workflow**.
- Each refresh reads Yacine categories and streams, and (when configured) Iraq TV categories and live streams.
- Iraq TV calls `player_api.php?action=get_live_categories` and `player_api.php?action=get_live_streams`, then formats authorized live stream IDs as `.m3u8` URLs.
- The APK-native catalogue decoder uses the response header `t` and the fixed native prefix implemented in `backend/main.py`. No response-key secret is required.
- Only HTTPS provider endpoints are accepted for Iraq TV; its M3U entries contain the configured Xtream credentials in the standard provider URL format. Keep the generated playlist private.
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
