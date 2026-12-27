"""Client for the PoE2 trade site and the currency exchange API.

The trade endpoints are the ones the website itself uses. They're undocumented and
can break whenever GGG changes something. The currency exchange API is official:
https://www.pathofexile.com/developer/docs/reference
"""

import asyncio
import re
import time
from collections import deque
from dataclasses import dataclass
from urllib.parse import quote

import aiohttp

BASE_URL = "https://www.pathofexile.com/api/trade2"
EXCHANGE_URL = "https://web.poecdn.com/api/currency-exchange/poe2"
HEADERS = {"User-Agent": "poe2-discord-trade-bot/0.1"}
MAX_RESULTS = 100  # per search, enforced by the site
FETCH_BATCH = 10  # listings per fetch request, enforced by the site
MAX_WAIT = 30  # seconds to sit out a rate limit before giving up
LEAGUE_CACHE_SECONDS = 3600

# Trade site name -> metadata ID in the currency exchange API
CURRENCIES = {
    "exalted": "Metadata/Items/Currency/CurrencyAddModToRare",
    "divine": "Metadata/Items/Currency/CurrencyModValues",
    "chaos": "Metadata/Items/Currency/CurrencyRerollRare",
    "annul": "Metadata/Items/Currency/CurrencyRemoveMod",
    "regal": "Metadata/Items/Currency/CurrencyUpgradeMagicToRare",
    "vaal": "Metadata/Items/Currency/CurrencyCorrupt",
    "alch": "Metadata/Items/Currency/CurrencyUpgradeToRare",
    "mirror": "Metadata/Items/Currency/CurrencyDuplicate",
}


class TradeError(Exception):
    """The message gets shown to the user as is."""


@dataclass
class Listings:
    search_id: str
    ids: list
    total: int
    # Only set for sellers with over 100 listings
    split: bool = False
    buyout_total: int = 0
    in_person_total: int = 0  # 0 if the seller is offline

    @property
    def has_all_buyouts(self):
        return not self.split or self.buyout_total <= MAX_RESULTS


class RateLimiter:
    """Sliding window limiter, kept one request below the real limits.

    Going over gets the IP blocked for minutes, or up to an hour for the 6 hour limit.
    """

    def __init__(self, rules):
        self.history = {}
        self.blocked_until = 0.0
        self.set_rules(rules)

    def set_rules(self, rules):
        self.history = {rule: self.history.get(rule, deque()) for rule in rules}

    def wait_time(self):
        now = time.monotonic()
        wait = self.blocked_until - now
        for (limit, period), sent in self.history.items():
            while sent and sent[0] <= now - period:
                sent.popleft()
            allowed = max(1, limit - 1)
            if len(sent) >= allowed:
                wait = max(wait, sent[-allowed] + period - now)
        return max(0.0, wait)

    def record(self):
        now = time.monotonic()
        for sent in self.history.values():
            sent.append(now)

    def block(self, seconds):
        self.blocked_until = max(self.blocked_until, time.monotonic() + seconds)

    def update(self, headers):
        """Sync with the X-Rate-Limit headers."""
        usage = {}
        for name in headers.get("X-Rate-Limit-Rules", "").split(","):
            name = name.strip()
            rules = headers.get(f"X-Rate-Limit-{name}")
            states = headers.get(f"X-Rate-Limit-{name}-State")
            if not name or not rules or not states:
                continue
            # Rules are "max:period:penalty", states are "used:period:blocked_for"
            for rule, state in zip(rules.split(","), states.split(",")):
                limit, period, _ = map(int, rule.split(":"))
                used, _, blocked_for = map(int, state.split(":"))
                usage[(limit, period)] = max(used, usage.get((limit, period), 0))
                if blocked_for:
                    self.block(blocked_for)

        if not usage:
            return
        self.set_rules(usage)
        now = time.monotonic()
        for rule, used in usage.items():
            # Limits are per IP, so this also covers requests from before a restart
            # or from a browser on the same connection
            sent = self.history[rule]
            sent.extend([now] * (used - len(sent)))


class TradeClient:
    def __init__(self):
        self.session = aiohttp.ClientSession(
            headers=HEADERS, timeout=aiohttp.ClientTimeout(total=20)
        )
        self.lock = asyncio.Lock()
        # (max requests, seconds). Replaced by whatever the headers say.
        self.search_limiter = RateLimiter([(5, 10), (15, 60), (30, 300), (600, 21600)])
        self.fetch_limiter = RateLimiter([(12, 4), (16, 12), (50, 300), (1000, 21600)])
        self.leagues = []
        self.leagues_loaded_at = 0.0

    async def close(self):
        await self.session.close()

    async def _request(self, method, url, limiter=None, result_key="result", **kwargs):
        async with self.lock:
            if limiter:
                wait = limiter.wait_time()
                if wait > MAX_WAIT:
                    raise TradeError(
                        f"The trade site's rate limit is reached. Try again in {wait:.0f} seconds."
                    )
                await asyncio.sleep(wait)
                limiter.record()
            try:
                async with self.session.request(method, url, **kwargs) as response:
                    if limiter:
                        limiter.update(response.headers)
                    if response.status == 429:
                        retry_after = response.headers.get("Retry-After", "")
                        seconds = int(retry_after) if retry_after.isdigit() else 60
                        if limiter:
                            limiter.block(seconds)
                        raise TradeError(
                            f"The trade site is rate limiting the bot. Try again in {seconds} seconds."
                        )
                    if response.status in (401, 403):
                        raise TradeError("The trade site refused the bot's request.")
                    if response.status >= 500:
                        raise TradeError("The trade site is having problems. Try again later.")
                    data = await response.json()
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as error:
                raise TradeError("Couldn't get a valid response from the trade site.") from error

        if not isinstance(data, dict) or result_key not in data:
            error = data.get("error") if isinstance(data, dict) else None
            message = error.get("message") if isinstance(error, dict) else None
            raise TradeError(f"The trade site returned an error: {message or 'unknown error'}")
        return data

    async def get_leagues(self):
        """League names, current softcore league first."""
        if not self.leagues or time.monotonic() - self.leagues_loaded_at > LEAGUE_CACHE_SECONDS:
            data = await self._request("GET", f"{BASE_URL}/data/leagues")
            self.leagues = [x["id"] for x in data["result"] if x.get("realm") == "poe2"]
            self.leagues_loaded_at = time.monotonic()
            if not self.leagues:
                raise TradeError("The trade site didn't return any PoE2 leagues.")
        return self.leagues

    async def search(self, account, league, status="any"):
        """Return (search ID, listing IDs, total).

        Statuses: "any", "securable" (instant buyout) or "online" (in person, and only
        while the seller is online).
        """
        query = {
            "query": {
                "status": {"option": status},
                "stats": [{"type": "and", "filters": []}],
                "filters": {"trade_filters": {"filters": {"account": {"input": account}}}},
            },
            "sort": {"price": "asc"},
        }
        data = await self._request(
            "POST", f"{BASE_URL}/search/poe2/{quote(league)}", self.search_limiter, json=query
        )
        return data["id"], data["result"], data.get("total", len(data["result"]))

    async def find_listings(self, account, league, many=False):
        """Search buyout and in-person listings separately if one search can't fit both.

        many: skip the combined search, for sellers known to have over 100 listings
        """
        ids, total = [], 0
        if not many:
            search_id, ids, total = await self.search(account, league)
            if total <= len(ids):
                return Listings(search_id, ids, total)
        search_id, buyout_ids, buyout_total = await self.search(account, league, "securable")
        _, in_person_ids, in_person_total = await self.search(account, league, "online")
        return Listings(
            search_id=search_id,
            ids=list(dict.fromkeys([*buyout_ids, *in_person_ids, *ids]))[: 2 * MAX_RESULTS],
            total=max(total, buyout_total + in_person_total),
            split=True,
            buyout_total=buyout_total,
            in_person_total=in_person_total,
        )

    async def fetch(self, ids, search_id):
        """Return (items, online). All IDs have to belong to the same seller."""
        data = await self._request(
            "GET",
            f"{BASE_URL}/fetch/{','.join(ids)}",
            self.fetch_limiter,
            params={"query": search_id, "realm": "poe2"},
        )
        # Removed listings come back as null or with a "gone" flag
        entries = [entry for entry in data["result"] if entry and not entry.get("gone")]
        # null on instant buyout listings, false if offline, otherwise an object
        statuses = [entry["listing"]["account"].get("online") for entry in entries]
        known = [bool(status) for status in statuses if status is not None]
        online = any(known) if known else None
        return [parse_listing(entry) for entry in entries], online

    async def get_listings(self, account, league):
        listings = await self.find_listings(account, league)
        items = []
        for start in range(0, len(listings.ids), FETCH_BATCH):
            batch, _ = await self.fetch(
                listings.ids[start : start + FETCH_BATCH], listings.search_id
            )
            items += batch
        return items, listings

    async def get_exchange_rates(self, known_hour=0):
        """Return (hour, {league: {currency: value in exalted}}).

        hour is the Unix time the hour started. Returns None if there's nothing newer
        than known_hour.
        """
        last_full_hour = int(time.time()) // 3600 * 3600 - 3600
        # The last full hour might not be published yet
        for hour in (last_full_hour, last_full_hour - 3600):
            if hour <= known_hour:
                return None
            data = await self._request("GET", f"{EXCHANGE_URL}/{hour}", result_key="markets")
            if data["markets"]:
                rates = {}
                for league in await self.get_leagues():
                    values = currency_values(data["markets"], league)
                    if len(values) > 1:
                        rates[league] = values
                return hour, rates
        return None


def currency_values(markets, league):
    """Average price of each currency in exalted, from the traded volumes."""
    traded = {}  # (a, b) -> (amount of a, amount of b)
    for market in markets:
        if market["league"] == league:
            a, b = market["market_pair"]
            volume = market["volume_traded"]
            if volume.get(a) and volume.get(b):
                traded[a, b] = (volume[a], volume[b])
                traded[b, a] = (volume[b], volume[a])

    values = {"exalted": 1.0}
    # Divine and chaos first, the rest can be priced through them
    for name in ("divine", "chaos", *CURRENCIES):
        if name in values:
            continue
        best_volume = 0
        for base in ("exalted", "divine", "chaos"):
            pair = (CURRENCIES[name], CURRENCIES[base])
            if base not in values or pair not in traded:
                continue
            amount, base_amount = traded[pair]
            volume = base_amount * values[base]
            # Thin markets are all over the place, so go with the busiest one
            if volume > best_volume:
                best_volume = volume
                values[name] = volume / amount
    return values


def clean(text):
    # "[Resistances|Cold Resistance]" -> "Cold Resistance"
    return re.sub(r"\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]", r"\1", text)


def parse_listing(entry):
    listing, item = entry["listing"], entry["item"]
    price = listing.get("price")
    mods = {}
    for key, values in item.items():
        if key.endswith("Mods") and isinstance(values, list):
            # explicitMods, implicitMods, runeMods, ...
            mods[key.removesuffix("Mods")] = [
                clean(mod["description"] if isinstance(mod, dict) else mod) for mod in values
            ]
    return {
        "id": entry["id"],
        "name": item.get("name", ""),
        "type": item.get("typeLine", ""),
        "base_type": item.get("baseType", ""),
        "rarity": item.get("rarity"),
        "item_level": item.get("ilvl"),
        "stack_size": item.get("stackSize", 1),
        "corrupted": item.get("corrupted", False),
        "price": {"amount": price["amount"], "currency": price["currency"]} if price else None,
        "properties": [
            {"name": clean(prop["name"]), "values": [value[0] for value in prop.get("values", [])]}
            for prop in item.get("properties", [])
        ],
        "mods": mods,
        # There's no explicit flag for it, but only instant buyout listings have a fee
        "instant_buyout": "fee" in listing,
        "stash_tab": (listing.get("stash") or {}).get("name"),
        "listed_at": listing.get("indexed"),
        "icon": item.get("icon"),
    }
