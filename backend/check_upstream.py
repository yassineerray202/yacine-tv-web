import os

from main import api_request, data_list


def main() -> None:
    if not os.getenv("YACINE_RESPONSE_KEY", "").strip():
        print("SKIP: YACINE_RESPONSE_KEY is not configured; live upstream smoke test was not run.")
        return
    categories = data_list(api_request("categories"))
    print(f"Categories returned: {len(categories)}")
    if not categories:
        raise SystemExit("The upstream API returned no categories.")

    tested = 0
    failures = 0
    for category in categories:
        category_id = str(category.get("id", ""))
        if not category_id:
            continue
        try:
            channels = data_list(api_request(f"categories/{category_id}/channels"))
        except Exception as exc:
            print(f"Skipping unavailable category {category_id}: {type(exc).__name__}")
            continue
        for channel in channels:
            channel_id = str(channel.get("id", ""))
            if not channel_id:
                continue
            tested += 1
            try:
                streams = data_list(api_request(f"channel/{channel_id}"))
            except Exception as exc:
                failures += 1
                print(f"Channel {channel_id} unavailable: {type(exc).__name__}")
                continue
            playable = [
                item for item in streams
                if not item.get("drm")
                and str(item.get("url", "")).startswith(("http://", "https://"))
            ]
            if playable:
                print(f"PASS: channel {channel_id} returned {len(playable)} non-DRM stream source(s).")
                print(f"Tested channels: {tested}; unavailable channels skipped: {failures}")
                return

    raise SystemExit(
        f"No non-DRM stream source was returned after testing {tested} channels "
        f"({failures} unavailable)."
    )


if __name__ == "__main__":
    main()
