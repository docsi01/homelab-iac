import json
import os
import time
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import tasks
from dotenv import load_dotenv

from activity import GameActivity
from sales import check_sales, is_in_person
from trade import TradeClient, TradeError

load_dotenv()


class Bot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.presences = True  # privileged, has to be enabled in the developer portal
        super().__init__(intents=intents)
        self.game_activity = GameActivity()
        self.tree = app_commands.CommandTree(self)
        self.trade = None

    async def setup_hook(self):
        self.trade = TradeClient()
        update_rates.start()
        check_for_sales.start()
        await self.tree.sync()

    async def close(self):
        update_rates.cancel()
        check_for_sales.cancel()
        if self.trade:
            await self.trade.close()
        await super().close()


bot = Bot()

CURRENCY_NAMES = {
    "mirror": "Mirror of Kalandra",
    "divine": "Divine Orb",
    "annul": "Orb of Annulment",
    "chaos": "Chaos Orb",
    "vaal": "Vaal Orb",
    "alch": "Orb of Alchemy",
    "regal": "Regal Orb",
    "exalted": "Exalted Orb",
}

ITEMS_PER_PAGE = 15
SALE_CHECK_INTERVAL = 5 * 60  # seconds, per user
TEST_CHECK_INTERVAL = 60  # same, while /test_sales is on
TEST_DURATION = 30 * 60
MAX_RATE_AGE = 24 * 3600


def load_json(path):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_json(path, data):
    # Swap the file in at the end so a crash mid-write can't corrupt it
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
    os.replace(path + ".tmp", path)


# GGG publishes rates hourly but not exactly on the hour, hence the shorter interval.
# Nothing is downloaded if we already have the latest hour.
@tasks.loop(minutes=10)
async def update_rates():
    try:
        saved = load_json("rates.json")
        latest = await bot.trade.get_exchange_rates(saved.get("hour", 0))
        if latest is None:
            return
        hour, new_rates = latest
        # Quiet leagues may have no trades this hour, so keep their old rates around
        leagues = saved.get("leagues", {})
        for league, values in new_rates.items():
            leagues[league] = {"hour": hour, "values": values}
        save_json(
            "rates.json",
            {"hour": hour, "default_league": bot.trade.leagues[0], "leagues": leagues},
        )
    except (TradeError, OSError) as error:
        print(f"Couldn't update rates.json, trying again in 10 minutes: {error}")


last_attempts = {}  # user ID -> timestamp, plus "paused_until" after an error
test_until = {}  # user ID -> timestamp


# One user per run. With more users everyone waits longer, but we never send more
# requests than the trade site allows.
@tasks.loop(minutes=1)
async def check_for_sales():
    now = time.time()
    if now < last_attempts.get("paused_until", 0):
        return
    accounts = load_json("accounts.json")
    # Skips anyone who used /delete_account or switched accounts since fetching
    entries = {
        user_id: entry
        for user_id, entry in load_json("items.json").items()
        if accounts.get(user_id) == entry["account"]
    }

    def next_check(user_id):
        fetched_at = datetime.fromisoformat(entries[user_id]["fetched_at"]).timestamp()
        testing = now < test_until.get(user_id, 0)
        interval = TEST_CHECK_INTERVAL if testing else SALE_CHECK_INTERVAL
        return max(fetched_at, last_attempts.get(user_id, 0)) + interval

    user_id = min(entries, key=next_check, default=None)
    # 5s of slack, otherwise loop jitter pushes the check to the next minute
    if user_id is None or now < next_check(user_id) - 5:
        return
    last_attempts[user_id] = now
    testing = now < test_until.get(user_id, 0)
    entry = entries[user_id]

    try:
        # Has to grow with the user count, since checks get further apart
        max_gap = max(30, 3 * len(entries)) * 60
        playing = await bot.game_activity.check(bot, int(user_id))
        last_playing = bot.game_activity.last_playing.get(int(user_id), 0)
        updated, sold, unclear = await check_sales(
            bot.trade, entry, now, max_gap, playing, last_playing, ignore_online=testing
        )
        data = load_json("items.json")
        if data.get(user_id, {}).get("fetched_at") != entry["fetched_at"]:
            return  # /fetch_items ran while we were waiting on the trade site
        # Save before messaging, a missed message beats a duplicate one
        data[user_id] = updated
        save_json("items.json", data)
        if sold or unclear:
            user = await bot.fetch_user(int(user_id))
            embed = sales_embed(updated, sold, unclear)
            if testing:
                embed.set_footer(text="Test mode: online status is ignored")
            await user.send(embed=embed)
    except discord.HTTPException as error:
        print(f"Couldn't message user {user_id} about a sale: {error}")
    except Exception as error:
        # tasks.loop stops for good on an unhandled exception
        last_attempts["paused_until"] = now + 10 * 60
        print(f"Couldn't check for sales, pausing for 10 minutes: {error!r}")


def sales_embed(entry, sold, unclear):
    lines = [format_item(item) for item in sold[:ITEMS_PER_PAGE]]
    if len(sold) > ITEMS_PER_PAGE:
        lines.append(f"...and {len(sold) - ITEMS_PER_PAGE} more")
    if unclear:
        if sold:
            lines.append("\nNo longer listed:")
        lines += [format_item(item) for item in unclear[:ITEMS_PER_PAGE]]
        if len(unclear) > ITEMS_PER_PAGE:
            lines.append(f"...and {len(unclear) - ITEMS_PER_PAGE} more")
        lines.append("\nSold, unless you took it down yourself. The trade site doesn't show which.")
    if len(sold) == 1:
        title = "You sold an item!"
    else:
        title = f"You sold {len(sold)} items!" if sold else "No longer listed"
    embed = discord.Embed(title=title, description="\n".join(lines))
    embed.set_footer(text=f"{entry['account']} in {entry['league']}")
    return embed


def get_saved_rates(league):
    saved = load_json("rates.json").get("leagues", {}).get(league)
    if not saved or time.time() - saved["hour"] > MAX_RATE_AGE:
        return None
    return saved["values"], saved["hour"]


@bot.event
async def on_raw_presence_update(payload: discord.RawPresenceUpdateEvent):
    bot.game_activity.presence_changed(payload.user_id, payload.activities)


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")


@bot.tree.command(description="Check that the bot is alive")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(f"Pong! {bot.latency * 1000:.0f} ms")


def save_account(user_id, account_name):
    accounts = load_json("accounts.json")
    accounts[str(user_id)] = account_name
    save_json("accounts.json", accounts)


@bot.tree.command(description="Set your PoE2 Account name (e.g. 'JohnDoe#1234')")
async def set_account(interaction: discord.Interaction, account_name: str):
    save_account(interaction.user.id, account_name)
    await interaction.response.send_message(f"Your PoE2 account name has been set to: {account_name}")


@bot.tree.command(description="Get your PoE2 Account name")
async def get_account(interaction: discord.Interaction):
    account_name = load_json("accounts.json").get(str(interaction.user.id))
    if account_name:
        await interaction.response.send_message(f"Your PoE2 account name is: {account_name}")
    else:
        await interaction.response.send_message("You haven't set your PoE2 account name yet. Use /set_account to set it.")


@bot.tree.command(description="Delete your PoE2 Account name")
async def delete_account(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    accounts = load_json("accounts.json")
    if user_id in accounts:
        del accounts[user_id]
        save_json("accounts.json", accounts)
        await interaction.response.send_message("Your PoE2 account name has been deleted.")
    else:
        await interaction.response.send_message("You haven't set your PoE2 account name yet.")


@bot.tree.command(description="Change your PoE2 Account name")
async def change_account(interaction: discord.Interaction, account_name: str):
    save_account(interaction.user.id, account_name)
    await interaction.response.send_message(f"Your PoE2 account name has been changed to: {account_name}")


@bot.tree.command(description="Get your items listed on the trade site and save them")
@app_commands.describe(league="The league to look in (default: the current main league)")
@app_commands.checks.cooldown(1, 60)
async def fetch_items(interaction: discord.Interaction, league: str | None = None):
    user_id = str(interaction.user.id)
    account = load_json("accounts.json").get(user_id)
    if not account:
        await interaction.response.send_message(
            "Set your PoE2 account name with /set_account first.", ephemeral=True
        )
        return

    # Discord drops the interaction if there's no reply within 3 seconds
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        leagues = await bot.trade.get_leagues()
        league = league or leagues[0]
        if league not in leagues:
            await interaction.followup.send(f"Unknown league. Choose one of: {', '.join(leagues)}")
            return
        items, listings = await bot.trade.get_listings(account, league)
    except TradeError as error:
        await interaction.followup.send(str(error))
        return

    data = load_json("items.json")
    data[user_id] = {
        "account": account,
        "league": league,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "discord_shows_game": data.get(user_id, {}).get("discord_shows_game", False),
        "total_listed": listings.total,
        "buyout_total": listings.buyout_total,
        "items": items,
    }
    save_json("items.json", data)

    in_person_count = sum(map(is_in_person, items))
    buyout_count = len(items) - in_person_count
    message = f"Saved {buyout_count} instant buyout items for {account} in {league}."
    if listings.buyout_total > buyout_count:
        message += f" You have {listings.buyout_total}, but the trade site only returns the cheapest 100."
    if in_person_count:
        message += f" Also saved {in_person_count} in-person listings, to tell when you're online."
    if not items:
        message += " Check the account name (including the # number) and that your items are listed publicly."
    message += " I'll message you privately when an item sells or is no longer listed."
    await interaction.followup.send(message)


@fetch_items.autocomplete("league")
async def league_autocomplete(interaction: discord.Interaction, current: str):
    try:
        leagues = await bot.trade.get_leagues()
    except TradeError:
        return []
    return [
        app_commands.Choice(name=name, value=name)
        for name in leagues
        if current.lower() in name.lower()
    ][:25]


@fetch_items.error
async def fetch_items_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.CommandOnCooldown):
        await interaction.response.send_message(
            f"Please wait {error.retry_after:.0f} seconds before fetching again.", ephemeral=True
        )
        return
    print(f"fetch_items failed: {error!r}")
    message = "Something went wrong while fetching your items."
    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


def format_amount(value):
    if value >= 100:
        return f"{value:,.0f}"
    return f"{value:.1f}" if value >= 10 else f"{value:.3g}"


@bot.tree.command(description="Show what the main currencies are worth")
@app_commands.describe(league="The league to look in (default: the current main league)")
@app_commands.autocomplete(league=league_autocomplete)
async def rates(interaction: discord.Interaction, league: str | None = None):
    league = league or load_json("rates.json").get("default_league")
    if not league:
        await interaction.response.send_message(
            "The rates haven't been loaded yet. Try again in a few minutes.", ephemeral=True
        )
        return
    saved_rates = get_saved_rates(league)
    if not saved_rates:
        await interaction.response.send_message(
            f"There are no recent currency rates for {league}.", ephemeral=True
        )
        return
    values, hour = saved_rates

    lines = [
        f"**{CURRENCY_NAMES.get(name, name)}**: {format_amount(value)} exalted"
        for name, value in sorted(values.items(), key=lambda entry: -entry[1])
        if name != "exalted"
    ]
    # <t:...> renders in the reader's own time zone
    lines.append(f"\nAverage of in-game trades from <t:{hour}:t> to <t:{hour + 3600}:t>")
    await interaction.response.send_message(
        embed=discord.Embed(title=f"Currency rates in {league}", description="\n".join(lines))
    )


def format_item(item):
    # Only rares and uniques have a name of their own
    name = discord.utils.escape_markdown(" ".join(filter(None, [item["name"], item["type"]])))
    stack = f" x{item['stack_size']}" if item["stack_size"] > 1 else ""
    price = item["price"]
    price_text = f"{price['amount']:,.10g} {price['currency']}" if price else "no price"
    in_person = " (in person)" if is_in_person(item) else ""
    return f"**{name}**{stack}: {price_text}{in_person}"


def without_in_person(data):
    return {**data, "items": [item for item in data["items"] if not is_in_person(item)]}


class ItemPages(discord.ui.View):
    def __init__(self, interaction, data):
        super().__init__(timeout=600)
        self.interaction = interaction
        self.data = data
        self.page = 0
        self.last_page = max(0, (len(data["items"]) - 1) // ITEMS_PER_PAGE)
        self.update_buttons()

    def update_buttons(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page == self.last_page

    def embed(self):
        start = self.page * ITEMS_PER_PAGE
        lines = [format_item(item) for item in self.data["items"][start : start + ITEMS_PER_PAGE]]
        fetched_at = int(datetime.fromisoformat(self.data["fetched_at"]).timestamp())
        lines.append(f"\n{len(self.data['items'])} saved items, fetched <t:{fetched_at}:R>")
        embed = discord.Embed(
            title=f"{self.data['account']} in {self.data['league']}", description="\n".join(lines)
        )
        embed.set_footer(text=f"Page {self.page + 1} of {self.last_page + 1}")
        return embed

    async def show_page(self, interaction, page):
        self.page = page
        self.update_buttons()
        await interaction.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(label="Previous")
    async def previous(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.show_page(interaction, self.page - 1)

    @discord.ui.button(label="Next")
    async def next(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.show_page(interaction, self.page + 1)

    async def on_timeout(self):
        try:
            await self.interaction.edit_original_response(view=None)
        except discord.HTTPException:
            pass  # dismissed, or the interaction token expired


@bot.tree.command(description="Show your listed items")
@app_commands.describe(in_person="Also show in-person trade listings (default: no)")
async def show_items(interaction: discord.Interaction, in_person: bool = False):
    user_id = str(interaction.user.id)
    data = load_json("items.json").get(user_id)
    if not data:
        await interaction.response.send_message(
            "You haven't fetched your items yet. Use /fetch_items first.", ephemeral=True
        )
        return

    if not in_person:
        data = without_in_person(data)
    pages = ItemPages(interaction, data)
    if pages.last_page > 0:
        await interaction.response.send_message(embed=pages.embed(), view=pages, ephemeral=True)
    else:
        await interaction.response.send_message(embed=pages.embed(), ephemeral=True)


@bot.tree.command(description="Show your listed items total value (requires /fetch_items to be run first)")
@app_commands.describe(in_person="Also count in-person trade listings (default: no)")
async def total_value(interaction: discord.Interaction, in_person: bool = False):
    data = load_json("items.json").get(str(interaction.user.id))
    if not data:
        await interaction.response.send_message(
            "You haven't fetched your items yet. Use /fetch_items first.", ephemeral=True
        )
        return

    saved_rates = get_saved_rates(data["league"])
    if not saved_rates:
        await interaction.response.send_message(
            f"There are no recent currency rates for {data['league']}.", ephemeral=True
        )
        return
    values, hour = saved_rates

    kind = "saved"
    if not in_person:
        data = without_in_person(data)
        kind = "instant buyout"

    prices = {}  # currency -> (item count, amount)
    unpriced = 0
    for item in data["items"]:
        if item["price"]:
            currency = item["price"]["currency"]
            count, amount = prices.get(currency, (0, 0))
            prices[currency] = (count + 1, amount + item["price"]["amount"])
        else:
            unpriced += 1

    total = 0  # in exalted
    counted = 0
    lines = []
    skipped = []
    for currency, (count, amount) in prices.items():
        name = CURRENCY_NAMES.get(currency, currency)
        if currency in values:
            total += amount * values[currency]
            counted += count
            lines.append(f"{name}: {amount:,.10g} ({count} item{'s' if count != 1 else ''})")
        else:
            skipped.append(f"{count} priced in {name} (no exchange rate)")
    if unpriced:
        skipped.append(f"{unpriced} without a price")

    summary = f"**{format_amount(total)} exalted**"
    if "divine" in values:
        summary = f"**{format_amount(total / values['divine'])} divine** ({format_amount(total)} exalted)"
    lines = [summary, f"Asking prices of {counted} of {len(data['items'])} {kind} items", "", *lines]
    if skipped:
        lines.append(f"Not counted: {', '.join(skipped)}")
    if data.get("buyout_total", 0) > 100:
        lines.append(
            f"You have {data['buyout_total']} instant buyout listings, but only the cheapest 100 are saved."
        )

    fetched_at = int(datetime.fromisoformat(data["fetched_at"]).timestamp())
    lines.append(f"\nItems fetched <t:{fetched_at}:R>, rates from <t:{hour}:t> to <t:{hour + 3600}:t>")
    await interaction.response.send_message(
        embed=discord.Embed(
            title=f"Total value for {data['account']} in {data['league']}",
            description="\n".join(lines),
        ),
        ephemeral=True,
    )


# Admin commands
@bot.tree.command(description="Test sale messages: treat your missing items as sold, even while online (Admin only)")
@app_commands.describe(enabled="Turn the test on or off")
async def test_sales(interaction: discord.Interaction, enabled: bool):
    user_id = str(interaction.user.id)
    if user_id != os.getenv("ADMIN_ID"):
        await interaction.response.send_message("You do not have permission to use this command.", ephemeral=True)
        return

    if not enabled:
        test_until.pop(user_id, None)
        await interaction.response.send_message("Test mode is off.", ephemeral=True)
        return
    if user_id not in load_json("items.json"):
        await interaction.response.send_message("Use /fetch_items first.", ephemeral=True)
        return
    test_until[user_id] = time.time() + TEST_DURATION
    await interaction.response.send_message(
        f"Test mode is on until <t:{int(test_until[user_id])}:t>. Take down an instant buyout item, "
        "and I'll message you as if it sold. It has to be missing in two checks, a minute apart.",
        ephemeral=True,
    )


@bot.tree.command(description="List all users and their PoE2 Account names (Admin only)")
async def list_accounts(interaction: discord.Interaction):
    admin_id = os.getenv("ADMIN_ID")
    if str(interaction.user.id) != admin_id:
        await interaction.response.send_message("You do not have permission to use this command.", ephemeral=True)
        return

    accounts = load_json("accounts.json")

    if not accounts:
        await interaction.response.send_message("No users have set their PoE2 account names yet.")
        return

    account_list = "\n".join([f"<@{user_id}>: {account_name}" for user_id, account_name in accounts.items()])
    await interaction.response.send_message(f"List of users and their PoE2 account names:\n{account_list}")


@bot.tree.command(description="Show online status of a user (Admin only)")
@app_commands.describe(user="The user to check the online status for")
async def check_online_status(interaction: discord.Interaction, user: discord.User):
    admin_id = os.getenv("ADMIN_ID")
    if str(interaction.user.id) != admin_id:
        await interaction.response.send_message("You do not have permission to use this command.", ephemeral=True)
        return

    user_id = str(user.id)
    data = load_json("items.json").get(user_id)

    if not data:
        await interaction.response.send_message(f"{user.mention} has not fetched their items yet.")
        return

    last_online = data.get("last_online", 0)
    offline_since = data.get("offline_since", None)

    if last_online == 0 and not offline_since:
        await interaction.response.send_message(
            f"Online status isn't available for {user.mention}. The trade site hides it on instant "
            "buyout listings, and Discord hasn't shown them playing Path of Exile 2 yet."
        )
        return

    last_online_time = (
        datetime.fromtimestamp(last_online, timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
        if last_online else "not seen online yet"
    )
    offline_since_time = datetime.fromtimestamp(offline_since, timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC') if offline_since else "N/A"

    await interaction.response.send_message(
        f"{user.mention}'s last online time: {last_online_time}\n"
        f"Offline since: {offline_since_time}"
    )


if __name__ == "__main__":
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise SystemExit("DISCORD_TOKEN is missing. Paste your bot token into the .env file.")
    try:
        bot.run(token)
    except discord.PrivilegedIntentsRequired:
        raise SystemExit(
            "Turn on the Presence Intent for this bot: https://discord.com/developers/applications"
            " > your bot > Bot > Privileged Gateway Intents."
        )
