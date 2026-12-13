# Yacine TV Web — static IPTV playlists

This project publishes static M3U files through GitHub Pages. The static workflow does not require a Yacine API key, a backend, Render, or a proxy service.

## IPTV Smarters playlist

Use this URL in IPTV Smarters:

`https://yassineerray202.github.io/yacine-tv-web/smarters.m3u`

The file is header-free and is regenerated from an optional external M3U feed.

## Add your own external M3U URL

1. Open the repository on GitHub.
2. Go to **Settings → Secrets and variables → Actions → Variables**.
3. Choose **New repository variable**.
4. Set the name to `EXTERNAL_M3U_URL`.
5. Set the value to your authorized M3U feed URL. It must be HTTPS, have no username/password in the URL, and resolve only to public IP addresses.
6. Save it, then open **Actions → Refresh static IPTV playlist → Run workflow**.

The workflow also runs every 10 minutes. If the variable is empty, the committed last-known-good playlist is left unchanged.

## Import safety and publishing behaviour

- Only credential-free HTTPS feed and media URLs are accepted.
- HTTP, embedded URL credentials, private/reserved IP destinations, localhost, and non-standard ports are rejected.
- Redirect destinations are validated before following them.
- Duplicate media URLs are removed.
- Each imported media URL is checked for reachability before publication.
- If the feed cannot be fetched or no channel passes checks, the previous playlist is preserved.
- Smarters, OTTPlayer, and generic playlist variants contain no VLC-only directives.
- The importer does not decrypt protected feeds, bypass DRM, or obtain streams from unauthorized sources.

Reachability checks confirm that a URL responds; they do not guarantee that every app can decode or play every format. The importer reports counts and does not print signed media URLs.

## Local tests

```bash
python scripts/test_static_import.py
```

The GitHub Build and test workflow also runs the static importer tests.
