# Yacine TV Web

A responsive live-TV web frontend with a provider adapter, HLS playback, channel catalogue, search, favorites, and recently watched history.

## Important source-analysis boundary

The supplied Android provider source describes a dynamic catalogue and playback-time stream resolution. It does not contain a static channel list or permanent stream URLs. This repository therefore starts with an honest empty state and does not invent channels.

The browser app is intentionally **not** an implementation of the Android app's private API protocol, embedded app identity, obfuscated response decoder, or app-identity-based remote configuration discovery. Connect a server-side adapter only to an API you own or are authorized to use. Keep provider credentials on the server; do not place private credentials in Vite variables.

## Stack

- React + TypeScript + Vite
- hls.js with native HLS fallback
- Optional Supabase integration (schema provided; local favorites/history work without it)

## Run locally

```bash
npm install
cp .env.example .env
npm run dev
```

## Provider adapter contract

Configure `VITE_PROVIDER_API_BASE_URL` to point to your own backend that exposes:

- `GET /categories` → `{ "data": [{ "id": "sports", "name": "Sports" }] }`
- `GET /categories/:id/channels` → `{ "data": [{ "id": "channel-id", "name": "Channel", "categoryId": "sports", "logo": "https://..." }] }`
- `GET /channels/:id/stream` → `{ "data": [{ "name": "Primary", "url": "https://...m3u8", "headers": {} }] }`

The server should validate authorization, fetch fresh playback URLs when a user selects a channel, apply only permitted request headers, and return authorized HLS URLs. Do not expose secrets in the browser. Configure CORS for your web origin. The frontend currently expects the stream URL to be directly playable by the browser; if upstream requires secret headers or server-side session handling, proxy it through your authorized backend.

## Supabase (optional)

See `supabase/schema.sql` for tables and starter RLS policies. The current app stores favorites and history in browser localStorage; Supabase persistence can be wired in as a follow-up without blocking the UI.

## Deploy

Build with `npm run build`, then deploy the `dist` directory to Vercel, Netlify, or another static host. Set the provider base URL in the hosting environment.

## Current status

This is the initial application scaffold and UI implementation. It has not yet been connected to a live authorized provider API, and live playback cannot be verified until that backend is configured.
