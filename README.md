# Yacine TV Web

A responsive live-TV website connected to a server-side Yacine API bridge. The bridge retrieves categories and channels, resolves stream sources when a channel is opened, proxies HLS requests with the source-provided headers, and exposes a live M3U playlist.

## Deploy the website and API

1. Fork or connect this repository to your Render account.
2. In Render, choose **New → Blueprint** and select this repository. Render reads `render.yaml` and creates both the Python API service and the static website.
3. Wait for both services to finish deploying.
4. Open the API service health page at `/health`, then test `/health/upstream`.
5. Open the website service URL. The categories and channels should load from the upstream API when that service is reachable.
6. Use the download icon in the website header or open the API service's `/playlist.m3u` endpoint.

## API integration

The backend follows the public `aimadnet/yacinetv-api` wrapper's documented routes:

- `GET /categories`
- `GET /categories/{id}/channels`
- `GET /channel/{id}`

The upstream API returns a Base64-encoded response with a timestamp header. The bridge decodes the response server-side so the browser does not need to know the upstream response key. It tries the known static API hosts in order; it does **not** impersonate the Android app, call Firebase Remote Config, or bypass DRM.

You can override the upstream host in the Render API service environment:
- `YACINE_API_BASE_URL` — optional primary API base URL, including `/api`.
- `YACINE_API_FALLBACKS` — comma-separated fallback base URLs.
- `YACINE_API_TIMEOUT` — upstream request timeout in seconds.

Default candidates are the known v3/default and fallback hosts from the inspected provider source. The legacy HTTP host is last because it does not provide transport encryption.

## Playback and M3U

The API bridge creates short-lived playback tokens and proxies the stream requests server-side. This allows it to attach source-provided headers and rewrite HLS playlist segment/key URLs through the same proxy. Tokens expire after one hour by default; reload a channel or fetch a fresh M3U playlist to obtain new ones.

- Website player: selects a channel, requests fresh stream sources, then plays the proxy URL.
- M3U: `/playlist.m3u` resolves all categories/channels and returns a generated playlist.
- The playlist is dynamic; it is not a static file committed to GitHub.

For a multi-instance deployment, configure shared token storage before scaling beyond one API instance. The current in-memory token registry is intended for a single API instance.

## Local development

Frontend:
```bash
npm install
VITE_PROVIDER_API_BASE_URL=http://localhost:8000 npm run dev
```

Backend:
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Run backend unit tests:
```bash
python -m unittest discover -s backend -p "test_*.py"
```

## Important limitations

This repository cannot guarantee that the upstream Yacine API remains online or that every stream is authorized, available, or compatible with every IPTV player. The API health endpoint is the definitive runtime check after deployment. No stream link can be renewed if the upstream API stops providing it.
