# Yacine TV Web — static IPTV playlists

This project publishes static M3U files through GitHub Pages. The scheduled static-playlist workflow does not require a Yacine API key, a backend, Render, or a proxy service. It imports an authorized public M3U feed when one is configured.

## IPTV Smarters playlist

Use this URL in IPTV Smarters:

`https://yassineerray202.github.io/yacine-tv-web/smarters.m3u`

The workflow also publishes:

- `https://yassineerray202.github.io/yacine-tv-web/playlist.m3u`
- `https://yassineerray202.github.io/yacine-tv-web/ottplayer.m3u`

## Configure automatic refresh

1. Open the repository on GitHub.
2. Go to **Settings → Secrets and variables → Actions → Variables**.
3. Create a repository variable named `EXTERNAL_M3U_URL`.
4. Set its value to your authorized HTTPS M3U feed URL. Do not include username/password credentials in the URL.
5. Open **Actions → Check and refresh channel links → Run workflow** to run it immediately.

The workflow also runs every **5 minutes**. If `EXTERNAL_M3U_URL` is not configured, it completes without changing the committed last-known-good playlists. A successful no-change run does not mean that a feed was refreshed.

## Import safety and publishing behaviour

- Only credential-free HTTPS feed and media URLs are accepted.
- HTTP, embedded URL credentials, private/reserved IP destinations, localhost, and non-standard ports are rejected.
- Redirect destinations are validated before the next request is made.
- Duplicate media URLs are removed.
- Each imported media URL is checked for a recognizable media response before publication.
- If the feed cannot be fetched or no channel passes checks, the previous playlist is preserved.
- Smarters, OTTPlayer, and generic playlist variants contain no VLC-only directives.
- The importer does not decrypt protected feeds, bypass DRM, or obtain streams from unauthorized sources.

Reachability checks confirm that a URL returns recognizable media bytes; they do not guarantee that every app can decode or play every format. The importer does not print stream URLs.

## Local tests

```bash
python scripts/test_static_import.py
python scripts/test_playlist_format.py
python -m unittest discover -s backend -p "test_*.py"
```

The GitHub Build and test workflow runs the project tests on pushes and pull requests.
