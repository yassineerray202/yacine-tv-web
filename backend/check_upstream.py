from main import api_request, data_list

def main() -> None:
    categories = data_list(api_request("categories"))
    print(f"Upstream API base: {__import__('main').active_base}")
    print(f"Categories returned: {len(categories)}")
    if not categories:
        raise SystemExit("The upstream API returned no categories.")

    first_category = categories[0]
    category_id = str(first_category.get("id", ""))
    if not category_id:
        raise SystemExit("The first category has no ID.")

    channels = data_list(api_request(f"categories/{category_id}/channels"))
    print(f"Channels in first category: {len(channels)}")
    if not channels:
        raise SystemExit("The API returned categories, but no channels in the first category.")

    channel_id = str(channels[0].get("id", ""))
    if not channel_id:
        raise SystemExit("The first channel has no ID.")

    streams = data_list(api_request(f"channel/{channel_id}"))
    print(f"Stream sources for first channel: {len(streams)}")
    if not streams:
        raise SystemExit("The API returned channels, but no stream sources for the first channel.")

    print("PASS: categories, channels, and channel stream details are reachable.")

if __name__ == "__main__":
    main()
