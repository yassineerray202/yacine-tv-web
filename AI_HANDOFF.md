# AI Project Handoff — Yacine TV / IPTV Playlists

> **Purpose:** Give a new AI developer enough verified context to continue this project without relying on previous chats.
>
> **Prepared:** 2026-12-15 (UTC)
>
> **Evidence labels used below**
> - **VERIFIED (current GitHub):** checked against the live repository during this handoff.
> - **VERIFIED (historical GitHub):** checked against a prior commit that remains in Git history, but is no longer present on `main`.
> - **CHAT HISTORY:** stated or worked through in prior project conversations; not necessarily re-verified against current files.
> - **PROPOSED / UNVERIFIED:** requested direction, hypothesis, or item requiring investigation.

---

## 1. Project overview and objectives

### Main project

**Yacine TV / IPTV playlist tooling**: build and maintain GitHub-hosted M3U playlists that can be loaded by IPTV Smarters, VLC, OTTPlayer, and other compatible IPTV players. The work has included catalogue discovery, provider adapters, stream-link refresh, playlist generation, a web player, GitHub Actions, GitHub Pages deployment, and troubleshooting playback.

The user's main practical requirement is a playlist that works in common IPTV players and refreshes source links when the provider rotates or expires them. The user prefers concrete implementation and verified GitHub Actions outcomes; do not report a build or workflow as successful until the run has actually completed successfully.

### Current new objective: VOD catalogue export

**CHAT HISTORY — latest feature request, not implemented:** the user supplied this library URL:

- `https://soulima.pages.dev/ar/films`

They want an automated catalogue extractor that:
1. Enumerates the entire accessible library.
2. Extracts all movie and series titles.
3. Captures categories, descriptions, posters/artwork, and other available metadata.
4. Captures series seasons and episodes where exposed.
5. Resolves direct playable HLS (`.m3u8`) URLs only where the source makes them available and the user is authorized to export/use them.
6. Produces a separate playlist named **`vods.m3u`**.
7. Preserves a clean, standard M3U structure compatible with IPTV Smarters, VLC, and other M3U players.
8. Ideally refreshes catalogue metadata and expiring links automatically.

The user confirmed that they have permission to export and redistribute Soulima's video streams. This is a user statement, not independently verified legal evidence. Respect source terms and technical access controls. Do not bypass DRM, authentication, paywalls, or other access controls.

**Important current status:** the website was not accessible to the assistant's browser at the time it was supplied. No Soulima API endpoint, page schema, catalogue count, or stream URL format has been identified. No VOD extractor has been implemented. The immediate next step is to inspect browser Network Fetch/XHR requests or receive a HAR export/source/API details from the user.

---

## 2. GitHub repository and current state

### Active repository

- Repository: [yassineerray202/yacine-tv-web](https://github.com/yassineerray202/yacine-tv-web)
- Actions: [GitHub Actions](https://github.com/yassineerray202/yacine-tv-web/actions)
- Account used for the recent repository changes: the connected GitHub account for `yassineerray202`.

### CRITICAL: repository was deliberately emptied

**VERIFIED (current GitHub, 2026-12-15):**
- The user explicitly chose “Option 1”: empty the repository, keeping the GitHub repository itself.
- All tracked files on `main` were deleted through GitHub commits.
- The repository still exists; it was not deleted.
- Commit history remains.
- Current `main` HEAD after the emptying operation:
  - `0fdf254e3c835c37e6b4a2b26c12e21190e0c498`
  - Message: `Empty repository contents`
  - Its Git tree is Git's empty tree: `4b825dc642cb6eb9a060e54bf8d69288fbee4904`.
- The last pre-emptying project commit:
  - `67b7d747594b5bc17f7d36014d7225a4d0ce9428`
- The prior repository tree is recoverable from Git history at that commit. Do not assume files are currently present on `main`.

**Current repository structure:** empty tree; no tracked source files, README, package manifest, playlist files, workflow files, backend, tests, or website files remain on `main`. The handoff file being added by this task will be the first new tracked file on the empty branch.

**Recovery reference:** inspect commit `67b7d747594b5bc17f7d36014d7225a4d0ce9428` to recover the previous codebase. If the user wants to rebuild from the previous project, restore that historical tree intentionally rather than guessing file contents.

### Related repositories / URLs mentioned in chat history

These are historical references; check ownership, availability, and current contents before relying on them:

- Older repository: [yassineerray202/digi](https://github.com/yassineerray202/digi)
- Older Yacine web repository reference: [yassineerray202/yacine-tv-web](https://github.com/yassineerray202/yacine-tv-web) (this is the active repo now emptied)
- Yacine TV API reference repository: [aimadnet/yacinetv-api](https://github.com/aimadnet/yacinetv-api)
- Previous converter site: [webpage2m3u GitHub Pages](https://yassineerray202.github.io/webpage2m3u/)
- Older converter playlist source: `https://raw.githubusercontent.com/yassineerray202/webpage2m3u/main/playlist.m3u`

Previously used playlist URLs (these are historical and may now return 404 or stale content because the repo was emptied):
- `https://yassineerray202.github.io/yacine-tv-web/smarters.m3u`
- `https://yassineerray202.github.io/yacine-tv-web/playlist.m3u`
- `https://yassineerray202.github.io/yacine-tv-web/ottplayer.m3u`
- `https://yassineerray202.github.io/yacine-tv-web/ottplayer.m3u` was also reported as not working in an earlier discussion.
- `https://yassineerray202.github.io/digi/smarters.m3u`
- `https://raw.githubusercontent.com/yassineerray202/digi/main/result.m3u`

Do not tell the user these URLs currently work until they are restored and tested.

---

## 3. Previous repository structure (historical snapshot)

**VERIFIED (historical GitHub at commit `67b7d747594b5bc17f7d36014d7225a4d0ce9428`):** the last pre-emptying tree had these principal paths:

```text
.
├── .env.example
├── .github/
│   └── workflows/
│       ├── build.yml
│       ├── deploy-website.yml
│       └── refresh-channels.yml
├── .gitignore
├── README.md
├── backend/
│   ├── check_upstream.py
│   ├── main.py
│   ├── providers.py
│   ├── requirements.txt
│   ├── test_main.py
│   └── test_providers.py
├── data/
│   ├── channel_status.json
│   └── yacine_channels.json
├── index.html
├── package.json
├── postcss.config.js
├── public/
│   ├── 404.html
│   ├── channels.json
│   ├── ottplayer.m3u
│   ├── playlist.m3u
│   ├── sarib-channels.json
│   ├── smarters.m3u
│   └── yacine.m3u
├── scripts/
│   ├── generate_playlist.py
│   ├── import_external_m3u.py
│   ├── test_channels.py
│   ├── test_hls_proxy.py
│   ├── test_playback_regressions.py
│   ├── test_playlist_format.py
│   ├── test_security.py
│   ├── test_static_import.py
│   └── update_catalog.py
├── src/
│   ├── App.tsx
│   ├── components/Player.tsx
│   ├── lib/provider.ts
│   ├── lib/storage.ts
│   ├── main.tsx
│   ├── styles.css
│   ├── types.ts
│   └── vite-env.d.ts
├── supabase/
│   └── schema.sql
├── tailwind.config.js
├── tsconfig.app.json
├── tsconfig.json
├── tsconfig.node.json
└── vite.config.ts
```

This is a historical layout only. All of these files were deleted from current `main`.

---

## 4. Technologies, frameworks, and architecture (historical)

**VERIFIED (historical package/config files):**
- Frontend: React 18, React DOM 18, TypeScript ~5.7, Vite 6.
- Styling/build: Tailwind CSS 3, PostCSS, Autoprefixer.
- Playback libraries: `hls.js` and `dashjs`.
- Icons: `lucide-react`.
- Optional data client: `@supabase/supabase-js`.
- Backend and automation: Python 3.12, `requests`, Python standard library tests / unittest.
- Hosting: GitHub Pages for static website and playlist delivery.
- Automation: GitHub Actions.
- Repository history includes a backend proxy/player bridge, provider adapters, static catalogue generation, and browser-side playback.

**Historical architecture (summary):**
1. Python scripts/adapters query provider catalogues or import public source data.
2. The generator validates/filters entries and writes static M3U and JSON metadata under `public/`.
3. GitHub Actions runs tests and scheduled refreshes, commits changed generated files, and triggers Pages deployment.
4. React/Vite builds the web player/website.
5. M3U clients consume the static playlist URLs directly.

The old README at the last historical commit did not fully match the code: it described a Yacine TV native catalogue decoder and a 5-minute refresh, while the checked-in generator at that same commit was explicitly Sarib-only. Treat README claims as potentially stale.

---

## 5. Implemented features (historical, not present on current main)

The following were present or described in the previous codebase and conversations. They are **not currently available on `main`** because the repository was emptied.

### Playlist generation
- Generated `public/playlist.m3u`, `public/smarters.m3u`, and `public/ottplayer.m3u`.
- M3U output used `#EXTM3U` and `#EXTINF` entries with fields such as `tvg-id`, `tvg-name`, `tvg-logo`, and `group-title`.
- Generator filtered to HTTPS entries and de-duplicated streams.
- Smarters and OTTPlayer variants were generated without private player headers.
- A metadata catalogue `public/sarib-channels.json` was generated separately.

### Provider integrations
- Sarib TV catalogue adapter was the active source in the last checked generator.
- ALBASHA provider adapter existed in `backend/providers.py`, but the last checked generator did not call it.
- Earlier versions included NTV source integration from `https://livelive24.com/test/ntv/ntv.json`; that source was subsequently removed at the user's request.
- Older adapter code also contained optional Ostora Xtream-compatible and Syria Live public-page discovery functions. These required configuration or were optional and were not necessarily active in the generator.
- External M3U import utility existed at `scripts/import_external_m3u.py`; validate its historical implementation before reuse.

### Frontend / player
- React/Vite application with a player component.
- Historical dependencies indicate HLS and DASH playback support.
- Historical paths included `src/components/Player.tsx`, provider/storage helpers, and Supabase schema.
- Do not assume any specific feature/UI is complete without restoring and inspecting those files.

### Tests
Historical test files included:
- `backend/test_main.py`
- `backend/test_providers.py`
- `scripts/test_channels.py`
- `scripts/test_hls_proxy.py`
- `scripts/test_playback_regressions.py`
- `scripts/test_playlist_format.py`
- `scripts/test_security.py`
- `scripts/test_static_import.py`

### VOD feature
- **Not implemented.** The Soulima VOD catalogue extractor and `vods.m3u` are a new request, not a historical feature.

---

## 6. Latest known commits and changes

### Latest main history before emptying

**VERIFIED (GitHub history):**
- `0fdf254e3c835c37e6b4a2b26c12e21190e0c498` — Empty repository contents (current main HEAD).
- `67b7d747594b5bc17f7d36014d7225a4d0ce9428` — last historical full project snapshot before emptying.
- `07df385c23f8f951838651bc8d9c70de6a7e6e59` — removed NTV entries from `public/playlist.m3u`.
- `fb548ec9d574e4060fbebd79743b57769500baaf` — removed NTV entries from `public/smarters.m3u`.
- `67b7d747594b5bc17f7d36014d7225a4d0ce9428` — removed NTV entries from `public/ottplayer.m3u`.
- `98bce243ea2a8cb6dec7cced33114a941a882aec` — generator changed to Sarib-only (as recorded in conversation history; inspect commit if restoring).
- `3748171bf6e5eaf82afbac2bce080f6c09e52d39` — test update removing NTV expectation (as recorded in conversation history).
- `8aad130715d7db2ca1ce1a28d4334c8e02231ce5` — removed the NTV provider function (as recorded in conversation history).

**Note:** the sequence above includes several separate commits. Confirm exact parent order and diffs via GitHub before cherry-picking or restoring.

### NTV removal decision

The user explicitly asked to remove the NTV feed source `https://livelive24.com/test/ntv/ntv.json`. The provider function/import/call and NTV test expectation were removed, and NTV playlist entries were removed from the three published playlist files. This was the last explicit provider-source change before the repository was emptied.

### Other earlier technical decisions recorded in chat history

- User had requested Option C for a static GitHub Actions + GitHub Pages pipeline, avoiding Render and the `YACINE_RESPONSE_KEY` secret dependency.
- External M3U import should be optional and configured by repository variable; validate it, reject credential-bearing/private/HTTP URLs, de-duplicate, check reachable channels, and keep last-known-good output on failure. This was a requested design; verify whether all of it was actually implemented before claiming completion.
- User requested `python scripts/test_playback_regressions.py` be included in CI. Historical `build.yml` at commit `67b7d7` does include it.
- User requested refresh cadence of 2 hours in earlier discussions. However, the **last checked historical workflow file** used `cron: "*/5 * * * *"` (every 5 minutes). The README at that commit also said 5 minutes. The discrepancy must be resolved with the user before recreating the schedule.
- A historical user report said commit `42e611d` fixed playback regressions, proxy hardening, and player fixes.
- A historical user report said commit `f25f7ff` made the HLS rewriter fail closed instead of exposing an original upstream signed URI when rewriting a manifest failed; a regression test was added.
- A historical user report said commit `afa038c` fixed a literal newline in a GitHub Actions command and the refresh workflow no longer required the secret. Verify these SHAs in history if they matter; they are not the latest main commit.

---

## 7. GitHub Actions workflows and schedules (historical)

All workflow files have been deleted from current `main`. The following is from the last historical snapshot at `67b7d747...`.

### `.github/workflows/build.yml`

- Name: `Build and test`.
- Triggers: push to `main`, pull requests targeting `main`.
- Node.js 20; `npm install`; `npm run build`.
- Python 3.12; install `backend/requirements.txt`.
- Runs backend unittest discovery.
- Runs:
  - `python scripts/test_hls_proxy.py`
  - `python scripts/test_playlist_format.py`
  - `python scripts/test_security.py`
  - `python scripts/test_static_import.py`
  - `python scripts/test_playback_regressions.py`
- Runs `py_compile` for `scripts/generate_playlist.py` and `backend/main.py`.

### `.github/workflows/deploy-website.yml`

- Name: `Deploy website to GitHub Pages`.
- Triggers: push to `main` except certain generated playlist/catalogue files; workflow completion for `Check and refresh channel links`; manual dispatch.
- Uses GitHub Pages permissions and the official configure/upload/deploy Pages actions.
- Builds with Node 20 and `npm run build`.
- Historical inconsistency: the refresh workflow's actual name was `Refresh ALBASHA and Sarib playlists`, while deploy workflow listened for `Check and refresh channel links`. This name mismatch may mean the `workflow_run` trigger did not fire as intended. Investigate before reuse.

### `.github/workflows/refresh-channels.yml`

- Name: `Refresh ALBASHA and Sarib playlists`.
- Triggers: manual dispatch, push to selected generator/provider/test/workflow paths, scheduled cron.
- **Verified historical cron:** `*/5 * * * *` (every five minutes), not two hours.
- Python 3.12; installs backend requirements.
- Runs offline playlist/static import tests and backend unittest discovery.
- Runs `python scripts/generate_playlist.py`.
- Commits generated playlist and Sarib metadata files if changed.
- Uses `contents: write` permission.
- Concurrency group `static-playlist-refresh`, `cancel-in-progress: false`.

### Historical workflow status

The conversation history recorded these workflow runs after NTV deletion:
- Build/test run `49331777369` on `67b7d747...`: in progress at the last recorded check.
- Build/test run `49331764458`: in progress at the last recorded check.
- Build/test run `49331755212`: in progress at the last recorded check.
- Pages deploy run `49331723439`: in progress at the last recorded check.
- Build/test run `49331723351`: in progress at the last recorded check.
- Refresh run `49331723347`: completed failure.
- Earlier refresh run `49331700266`: completed failure.

These are historical observations, not current statuses. The repo was emptied afterward; verify Actions history if diagnosing.

---

## 8. API integrations and deployment configuration

### Historical provider/API integrations

**Sarib TV**
- The last checked generator imported `refresh_sarib_metadata` and `sarib_channels_entries` from `backend/providers.py`.
- It wrote `public/sarib-channels.json`.
- It emitted only HTTPS URLs, removed duplicates, and preserved existing playlists if no usable entries were returned.
- The generator printed provider status and counts.
- Exact upstream API endpoint/schema is not established in this handoff; inspect historical provider code at commit `67b7d7...` and related commits before implementing.

**ALBASHA**
- Historical provider function used `ALBASHA_API_URL`, defaulting to `https://albashatv.site/api.php`.
- It POSTed form data `method=o6` and `event=view`, expecting a JSON array or `data`/`channels` wrapper.
- It filtered to public HTTPS URLs and skipped DRM records.
- At the last checked commit, the generator was Sarib-only, so this function was not active in the generation path despite the workflow name mentioning ALBASHA.
- Do not assume the endpoint remains available or authorized.

**Ostora Xtream-compatible**
- Historical adapter read `OSTORA_XTREAM_BASE_URL`, `OSTORA_XTREAM_USERNAME`, `OSTORA_XTREAM_PASSWORD`, and optional `OSTORA_STREAM_EXTENSION`.
- It called `player_api.php` for live categories and streams.
- No credentials are recorded here. Never retrieve or reproduce old credentials from conversation history or files.

**Syria Live**
- Historical adapter attempted discovery from public match pages and publicly embedded media URLs.
- Its own module comments stated that it did not recreate signed-token or obfuscated-player schemes.
- Validate the current implementation and legal basis before reusing.

**Yacine TV Android/API analysis**
- Prior conversations analyzed decompiled Android source (including files such as `RemoteYacineConfig.java`, `YacineUpdateConfig.java`, player/catalogue model classes).
- A historical source inspection found a default API host string `def33.ycnapi.com` in `RemoteYacineConfig.java`.
- Other endpoint references appeared in extracted text, including Yacine API hosts and a `tw_key?stream_name=` path. These are investigative findings only, not a current supported API contract.
- Historical implementation discussions included APK-native catalogue response decoding and refreshing stream URLs, but the last repository README's claims were inconsistent with the actual Sarib-only generator.
- Do not bypass DRM, signatures, authentication, or access controls.

### Historical deployment configuration

- GitHub Pages was configured as static hosting for the built website and `public/` files.
- GitHub Actions generated and committed playlists.
- The old project originally explored a Render backend/proxy and a `PUBLIC_API_URL` plus `YACINE_RESPONSE_KEY` configuration.
- The user later requested removal of Render and secret dependencies in favor of static GitHub Actions + Pages. The historical README at `67b7d7...` said no Render service, external backend, API key, or proxy host was required.
- Do not include secrets in this handoff. No API keys, passwords, access tokens, or cookie values are reproduced.

### Historical static playlist URLs

The historical README gave:
- Smarters: `https://yassineerray202.github.io/yacine-tv-web/smarters.m3u`
- Standard: `https://yassineerray202.github.io/yacine-tv-web/playlist.m3u`
- OTTPlayer: `https://yassineerray202.github.io/yacine-tv-web/ottplayer.m3u`

These are not expected to work while the repository's `main` branch is empty and Pages deployment has not been rebuilt.

---

## 9. Known bugs and unresolved issues

### Current confirmed state
1. **Repository is empty on main.** This is intentional per user instruction, but it means no previous app or playlist generator currently builds from main.
2. **VOD extraction has not started.** Soulima URL is known; API/schema and HLS links are unknown.
3. **Soulima page access issue:** assistant's browser could not load the supplied URL. Need user-provided Network request URL, HAR with sensitive headers removed, source files, or API documentation.
4. **Historical Actions status is stale:** last observed build/deploy runs were in progress and refresh runs failed. No current workflows exist on main.
5. **Pages/playlist URLs are likely unavailable/stale** until code and generated files are restored/recreated and deployment is verified.

### Historical issues from conversations
- Expiring signed stream links (around five hours in earlier reports) caused IPTV players to stop working; refreshing the playlist did not guarantee a link stayed valid until the next refresh.
- Some beIN Sports links failed in Smarters and VLC while entertainment channels worked.
- User reported playlist refreshes sometimes retained old beIN links.
- Render free-tier sleep caused delays/timeouts when the old proxy approach was considered.
- Earlier Yacine refresh workflow failed due to missing `YACINE_RESPONSE_KEY`; the user later reported removing the secret dependency.
- A build workflow once had a literal newline accidentally embedded in a command; user reported fixing it in commit `afa038c`.
- `scripts/test_playlist_format.py` previously had a Python import-path issue involving `scripts.generate_playlist`; the user asked to include it in CI and a root-path fix was discussed.
- HLS manifest rewriting once risked falling back to an original upstream signed URL; the user reported a fail-closed fix and regression test in `f25f7ff`.
- Deploy workflow's `workflow_run` name mismatch described above.
- Workflow schedule discrepancy: user requested two-hour cadence in conversation, while last checked historical YAML had a five-minute cron.
- Last generator was Sarib-only even though workflow and README names/descriptions referred to ALBASHA and/or Yacine. Documentation and actual code were out of sync.

---

## 10. Previous solutions and failed attempts

### Yacine / dynamic proxy
- Initial design explored a backend proxy to refresh/resolve expiring Yacine links.
- Render was considered for hosting; free-tier sleeping created reliability problems.
- `PUBLIC_API_URL` and `YACINE_RESPONSE_KEY` were discussed to route playlist entries through `/watch/{id}`.
- User later chose a static generation approach (Option C) to remove Render and secret dependencies.
- Do not reintroduce Render or secret-based provider coupling unless the user explicitly changes direction.

### Static playlists
- Static M3U generation was used to avoid depending on a continuously running backend.
- The playlist generator was changed to Sarib-only after the user requested removal of NTV.
- The last historical generator refused non-HTTPS URLs, de-duplicated links, and preserved last-known-good playlist files if no valid entries were returned.
- NTV was removed from provider code, tests, and all three published playlist files.

### Website / browser extraction ideas
- The user previously discussed a feature named `browser_extract`: use a headless browser to let player JavaScript execute and capture a stream link.
- Treat this as a proposed capability, not confirmed implementation.
- For VOD extraction, first inspect public catalogue/API calls and documented media URLs. Use browser automation only where authorized and permitted. Do not defeat DRM or access controls.

### Android app reverse engineering
- Decompiled Yacine TV source was analyzed to understand catalogue/API routing and player behavior.
- Extracted code showed remote configuration and API host selection logic. This is not a guarantee the endpoint is still live.
- Do not make the new VOD extractor dependent on undocumented Yacine APIs unless the source confirms that dependency.

### Workflow failures
- Missing secret issue, import-path test failure, and malformed workflow command are historical problems described above.
- Always inspect finished run conclusion and job logs before reporting success.

---

## 11. Security, privacy, and important restrictions

1. **Never commit secrets.** Do not put passwords, API keys, access tokens, cookies, signed URL samples, private credentials, or user-specific authorization headers in this document, source code, logs, generated files, or commits.
2. Use GitHub Actions Secrets only for genuinely required private credentials; never print secret values.
3. Keep provider URLs HTTPS where possible. Validate URL scheme, hostname, redirects, DNS/IP destinations, and reject localhost/private/link-local/reserved IPs for user-supplied URL imports to prevent SSRF.
4. Apply request timeouts, response-size limits, bounded pagination, concurrency limits, and retry/backoff.
5. Do not execute arbitrary JavaScript or HTML from a catalogue source in the CI runner.
6. Treat source website content and API responses as untrusted data. Sanitize M3U metadata (remove CR/LF/control characters and escape or remove quotes) to prevent playlist injection.
7. De-duplicate entries using stable IDs and/or normalized URLs; do not accidentally merge distinct episodes.
8. Preserve last-known-good generated output when an upstream API is unavailable, returns malformed data, or yields zero valid items.
9. Validate generated M3U syntax and check a sample of authorized stream URLs without logging signed query tokens.
10. Do not bypass DRM, Widevine, FairPlay, PlayReady, license checks, login restrictions, paywalls, anti-bot controls, or other access controls. Do not forge signatures or tokens.
11. Only export streams the user owns or is authorized to redistribute. User confirmed permission for Soulima, but still avoid bypassing technical controls.
12. Never publish credentials embedded in Xtream URLs. If an authorized playlist format requires user credentials, store them privately and do not commit them to a public repository.
13. Use least-privilege GitHub Actions permissions. Refresh workflow needs `contents: write` only if it commits generated output; deploy workflow needs Pages permissions.
14. Keep CI logs free of full stream URLs where query strings may contain tokens.
15. The repository is public. Assume every committed file is public.

---

## 12. Pending tasks — prioritized

### P0 — establish the intended baseline
1. Confirm whether the user wants to restore the historical Yacine web app or create a clean VOD-focused project in the now-empty repository. Do not restore automatically.
2. If restoring, inspect commit `67b7d747594b5bc17f7d36014d7225a4d0ce9428` and compare its history/diffs; selectively restore only what the user wants.
3. Confirm intended refresh cadence: historical YAML used every 5 minutes; earlier user request said every 2 hours.
4. Verify GitHub Pages settings and current deployment status after repository reconstruction.

### P0 — Soulima catalogue discovery
1. Ask the user to open `https://soulima.pages.dev/ar/films` in desktop Chrome.
2. Open DevTools → Network → Fetch/XHR; refresh and scroll through the catalogue.
3. Identify requests with movie/series/category/episode JSON.
4. Inspect request URL, method, query/body parameters, response schema, pagination, and whether results are complete.
5. Ask the user for a copied request URL, sanitized HAR file, API documentation, or source bundle.
6. Do not ask them to expose cookies, bearer tokens, passwords, or other secrets. If authenticated access is needed, design local/private configuration and do not share credentials in chat or commit them.
7. Determine whether media URLs are directly supplied, generated by an authorized endpoint, or exposed in page data. Confirm HLS format and access model. No bypass of DRM or access controls.

### P1 — design VOD data model and generator
1. Define a normalized JSON catalogue schema for movies, series, seasons, episodes, genres, posters, synopsis, release year, duration, language, and stream URL.
2. Support pagination and incremental/full catalogue scans; avoid arbitrary fixed page limits without a clear reason.
3. Build a VOD-specific generator separate from the live-TV generator.
4. Output `public/vods.m3u` with `#EXTM3U` header and one `#EXTINF` + media URL pair per playable item.
5. Suggested groups: `VOD | Movies | <Category>` and `VOD | Series | <Category>`. For episodic content, preserve series/season/episode identifiers in metadata and names.
6. Include `tvg-name`, `tvg-logo`, `group-title`, and stable `tvg-id` where available. Use safe metadata encoding and avoid line breaks.
7. Decide how to represent multi-episode series in M3U based on player compatibility; test in VLC and IPTV Smarters rather than assuming every player interprets series metadata identically.
8. Maintain a machine-readable catalogue JSON alongside M3U for diagnostics and future UI.
9. Keep last-known-good VOD output if refresh fails or produces zero valid streams.

### P1 — tests and validation
1. Unit tests for catalogue parsing, pagination, duplicates, malformed records, missing posters, and series episode mapping.
2. M3U format tests for all generated entries.
3. URL security tests (HTTPS, credentials, private IP, redirects, malformed URLs).
4. Tests that ensure no DRM/protected media is treated as a normal HLS URL.
5. Regression test proving that failed refresh does not overwrite the previous valid `vods.m3u`.
6. Test sample output with VLC and IPTV Smarters using authorized streams.

### P2 — automation and hosting
1. Add a GitHub Actions VOD refresh workflow after the extractor is stable.
2. Add manual dispatch and a user-approved schedule.
3. Use cache/ETag/Last-Modified if supported; avoid unnecessarily crawling the entire site every few minutes.
4. Commit updated `public/vods.m3u` and catalogue JSON only when content changes.
5. Deploy through GitHub Pages and verify the published raw playlist URL returns HTTP 200 and begins with `#EXTM3U`.
6. Consider keeping VOD workflow separate from live-TV refresh workflow so a failure in one does not break the other.

### P2 — documentation and handover
1. Update README with the VOD playlist URL, source configuration, refresh cadence, supported fields, and known playback limitations.
2. Record source API schema and pagination behavior without credentials.
3. Record verified counts, CI run IDs, deployment URL, and actual player playback tests.

---

## 13. Exact instructions for the next AI developer

### Start here — do not assume code exists

1. Read this file first.
2. Check the current GitHub repository tree and branch HEAD. At handoff time, `main` is empty except for this handoff file once its creation commit lands.
3. The previous complete project tree is in commit `67b7d747594b5bc17f7d36014d7225a4d0ce9428`. Inspect it only if the user asks to restore or reuse the old code.
4. Ask whether the repository should be repopulated from that historical commit or rebuilt as a clean VOD project. Do not restore it without direction.
5. Work on the Soulima source discovery first. The URL alone has not yielded a verified API or catalogue response.

### Soulima extraction workflow

1. Have the user open the URL in desktop Chrome.
2. In DevTools, select Network → Fetch/XHR, clear the log, reload, and scroll the full catalogue.
3. Inspect likely JSON requests and determine pagination. Copy the request URL or export a sanitized HAR with content.
4. Do not request cookies, Authorization headers, or login credentials in a shared HAR. If the HAR includes them, instruct the user to remove them before upload.
5. Parse the actual response schema before writing code. Do not guess endpoint names, query parameters, category IDs, pagination, or media URL patterns.
6. Determine if direct HLS links are returned by an authorized API or embedded openly in the page. Use only authorized access.
7. If links are short-lived, determine their expiry and the correct supported refresh method. Never assume a five-minute or two-hour schedule fixes an URL that expires faster or requires session state.
8. Build a small proof of concept that extracts one movie and one episode first; show the parsed metadata and sanitized URL host to the user.
9. Only after validation, implement full catalogue pagination and M3U generation.

### GitHub and CI rules

1. Commit small, reviewable changes.
2. Add tests before enabling scheduled automation.
3. Run local checks and then inspect the actual GitHub Actions run until it is completed.
4. Report success only when the workflow conclusion is `success`; queued or in-progress is not success.
5. Never claim the Pages playlist works until the published URL has been fetched and checked.
6. Do not add Render, API keys, or secrets by default; the user previously preferred static GitHub Actions + Pages.
7. If a private source credential is truly required, explain why and request explicit approval before adding it to GitHub Secrets.

### Output expected

- `public/vods.m3u`
- A machine-readable VOD catalogue JSON (suggested: `public/vods-catalog.json`)
- Source adapter/parser module with pagination support
- Tests for parsing, M3U validity, safety, duplicates, and last-known-good preservation
- A separate VOD refresh GitHub Actions workflow
- README instructions with the verified playlist URL
- Evidence of successful CI and Pages deployment

### Communication style with the user

- Respond in English unless the user asks for Arabic/Darija.
- Be direct and practical.
- Do not claim to have inspected a site, extracted a catalogue, generated a playlist, or tested playback unless it was actually done.
- Distinguish confirmed repository facts from historical chat reports and assumptions.
- Ask one focused question when blocked; do not overwhelm the user with a large questionnaire.
- The user values end-to-end work and verified finished results over “pending/queued” status updates.

---

## 14. Project files and source material known from prior conversations

The following filenames appeared in project uploads or file-search results. They are useful leads, but their contents and availability should be re-opened before relying on them:

- `yacine-core.txt` — extracted/decompiled Android source excerpts, including Yacine TV configuration and update code.
- `catalog-search.txt` — Yacine API/catalogue investigation notes.
- `yacine-next-analysis.txt` — analysis of Yacine remote configuration/API routing.
- `yacine-files.txt` and `yacine-files-list.txt` — extracted source file listings.
- `results.txt` — extracted URL/domain strings from the Android application.
- `yacine-config.json` — a previously inspected sample remote config; not a credential.
- `sources_auto.json` — a separate ALBASHA TV source configuration/data file. It contained many source endpoints and sample live data; do not copy sensitive or token-bearing stream samples into public code.
- `Yacinetv.m3u` — a playlist file previously uploaded in a conversation.
- Other uploads mentioned in project conversations included `Yacintv.zip`, `Forja_1.17_APKPure.xapk`, and generated VOD catalogue files. These are not necessarily part of the active GitHub repository. Re-open the exact file before using it.

This handoff is based on the project conversation context, available file-search results, and the historical/current GitHub state inspected during preparation. It is not a claim that every past chat or every binary attachment has been exhaustively re-read. Any source-specific detail not confirmed above should be verified before implementation.
