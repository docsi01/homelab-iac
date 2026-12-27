"""Sale detection.

The trade site never says why a listing is gone. You can only take an item down in
game though, so if it vanishes while the seller is offline, it was bought.

Online status is only visible on in-person listings. Sellers who only use instant
buyout are checked through Discord instead (see activity.py), and if that doesn't
work either the item is reported as "sold or taken down".
"""

from datetime import datetime, timezone

from trade import FETCH_BATCH, MAX_RESULTS

# The trade site can lag behind, so an item taken down right before logging off may
# only disappear a few minutes later. Don't count anything as sold until then.
MIN_OFFLINE = 15 * 60


def is_in_person(item):
    return item.get("instant_buyout") is False


async def check_sales(
    trade, entry, now, max_gap, playing=None, last_playing=0, ignore_online=False
):
    """Compare a user's items.json entry with what's listed now.

    Returns (updated entry, sold, unclear), where unclear items were either sold or
    taken down. In-person items are never reported, since you have to be in game to
    trade them anyway.

    max_gap: seconds since the last check after which we stop trusting that the
        seller stayed offline the whole time
    playing, last_playing: what Discord says, see GameActivity
    ignore_online: treat everything that disappears as sold, for /test_sales
    """
    listings = await trade.find_listings(
        entry["account"], entry["league"], many=entry["total_listed"] > MAX_RESULTS
    )
    ids = listings.ids
    listed = set(ids)
    saved = {item["id"]: item for item in entry["items"]}
    # Over 100 buyouts, so these might be gone or just didn't make the cheapest 100
    unsure = []
    if not listings.has_all_buyouts:
        unsure = [i for i, item in saved.items() if i not in listed and not is_in_person(item)]
    new = [item_id for item_id in ids if item_id not in saved]
    # The "online" search returns nothing for offline sellers, so fall back to an
    # in-person listing we already know about
    in_person = [i for i, item in saved.items() if is_in_person(item)]
    in_person = [i for i in in_person if i in listed] or (in_person if listings.split else [])

    # Everything has to fit in one request: a listing that shows the online status,
    # then new items, then whichever known items are next in line for a price refresh
    turn = entry.get("next_refresh", 0)
    start = turn % max(1, len(ids))
    if unsure:
        # Rotate these as well, but items already flagged as missing go first
        first = turn % len(unsure)
        unsure = [*unsure[first:], *unsure[:first]]
        unsure.sort(key=lambda item_id: not saved[item_id].get("missing"))
    batch = [*in_person[:1], *unsure[:4], *new, *ids[start:], *ids[:start]]
    batch = list(dict.fromkeys(batch))[:FETCH_BATCH]
    details, online = {}, None
    if batch:
        items, online = await trade.fetch(batch, listings.search_id)
        details = {item["id"]: item for item in items}
    if listings.in_person_total:
        online = True

    last_check = datetime.fromisoformat(entry["fetched_at"]).timestamp()
    # No game on Discord could also mean activity sharing is off. Only believe it for
    # users we've seen in game at least once.
    shows_game = entry.get("discord_shows_game", False) or bool(playing or last_playing)
    if playing:
        online = True
    elif online is None and playing is False and shows_game:
        online = False
    last_online = now if online else max(entry.get("last_online", 0), last_playing)
    was_online = last_online >= last_check or now - last_online < MIN_OFFLINE
    offline_since = entry.get("offline_since") if now - last_check <= max_gap else None
    if offline_since is None or offline_since < last_online:
        offline_since = now
    if online is not False:
        offline_since = None
    was_offline = offline_since is not None and now - offline_since >= MIN_OFFLINE

    kept, sold, unclear = {}, [], []
    for item_id, item in saved.items():
        if item_id in listed:
            kept[item_id] = details.get(item_id) or {
                key: value for key, value in item.items() if key not in ("missing", "sold")
            }
        elif is_in_person(item):
            # Offline sellers' in-person listings aren't in the split search
            if listings.split and not online and (item_id in details or item_id not in batch):
                kept[item_id] = item
        elif item_id in unsure and (item_id in details or item_id not in batch):
            kept[item_id] = item  # still up, or not looked up yet
        elif item.get("missing"):
            # Second check in a row, so not just a hiccup on the trade site
            (sold if item["sold"] else unclear).append(item)
        elif ignore_online or not was_online:
            kept[item_id] = {**item, "missing": True, "sold": was_offline or ignore_online}
        # else: they were online and probably took it down themselves, so just drop it

    for item_id in new:
        if item_id in details:
            kept[item_id] = details[item_id]

    total = listings.total
    if listings.split:
        in_person_count = sum(map(is_in_person, kept.values()))
        total = listings.buyout_total + max(listings.in_person_total, in_person_count)

    position = {item_id: index for index, item_id in enumerate(ids)}
    updated = {
        **entry,
        "fetched_at": datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="seconds"),
        "last_online": int(last_online),
        "offline_since": int(offline_since) if offline_since else None,
        "discord_shows_game": shows_game,
        "next_refresh": (turn + FETCH_BATCH) % 10_000,
        "total_listed": total,
        "buyout_total": listings.buyout_total,
        "items": sorted(kept.values(), key=lambda item: position.get(item["id"], len(ids))),
    }
    return updated, sold, unclear
