# Yacine TV Web
A responsive live-TV frontend with a channel-import, M3U generation and scheduled stream-check pipeline.

## Import real channels
1. In the Yacine TV plugin settings, choose **تصدير القنوات بصيغة JSON**.
2. Save the generated `yacine_channels.json`.
3. Replace `data/yacine_channels.json` in this repository with that export and commit it.
4. The site reads `public/channels.json`; the workflow generates `public/yacine.m3u`.

The ZIP contains the export-capable plugin source, not the JSON file generated when you run its export action.

## Two-hour monitoring and automatic renewal
GitHub Actions runs every two hours. It checks stream URLs with a small ranged HTTP GET, follows redirects, records online/offline status, and regenerates the M3U.

A dead/expired URL cannot be renewed merely by testing it. To replace expired URLs automatically, add a repository secret named `CHANNEL_REFRESH_FEED_URL` pointing to an endpoint you own or are authorized to use. It must return a fresh `yacine-channel-export` JSON document with the same categories/channels/streams structure as the plugin export. The workflow imports that feed before checking links. Without it, the workflow can detect failures but cannot mint new tokens or discover fresh URLs.

This project does not impersonate a private mobile app, bypass DRM, or defeat provider access controls. Keep credentials in GitHub Secrets. Do not commit secrets.

## M3U
Generated playlist: `/yacine.m3u`. It includes EXTHTTP and VLC header directives where supplied; support varies by IPTV player. Streams requiring unsupported custom headers need an authorized server-side proxy.

## Local development
```bash
npm install
npm run dev
```
