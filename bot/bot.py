"""Homelab Discord bot: read-only status commands.

Commands: /ping, /status, /backups, /jellyfin

Setup: put these in a .env file next to this script (never commit it):
    DISCORD_TOKEN=...
    GUILD_ID=...
    ALLOWED_USER_IDS=123456789012345678
    JELLYFIN_URL=http://192.168.88.123:30096
    JELLYFIN_API_KEY=...
Kubernetes access comes from the kubeconfig named in KUBECONFIG (default ~/.kube/config).
Run:   python bot.py
"""
import asyncio
import logging
import os
from datetime import datetime, timezone

import discord
import httpx # type: ignore
from discord import app_commands
from dotenv import load_dotenv
from kubernetes import client as k8s # type: ignore
from kubernetes import config as k8s_config # type: ignore

load_dotenv()

TOKEN = os.environ["DISCORD_TOKEN"]
GUILD = discord.Object(id=int(os.environ["GUILD_ID"]))
ALLOWED_USER_IDS = {
    int(part) for part in os.environ.get("ALLOWED_USER_IDS", "").split(",") if part.strip()
}
JELLYFIN_URL = os.environ.get("JELLYFIN_URL", "").rstrip("/")
JELLYFIN_API_KEY = os.environ.get("JELLYFIN_API_KEY", "")

BACKUP_MAX_AGE_HOURS = 26  # nightly jobs: one missed run is flagged about 2 hours later
MAX_LIST_ITEMS = 15        # keep embeds short
K8S_TIMEOUT = (5, 15)      # seconds to connect and to read

log = logging.getLogger("homelab-bot")

core_api: k8s.CoreV1Api | None = None
batch_api: k8s.BatchV1Api | None = None


# ---------------------------------------------------------------- helpers
def ago(moment: datetime | None) -> str:
    """'3h 12m ago' for a timestamp, or 'never'."""
    if moment is None:
        return "never"
    seconds = int((datetime.now(timezone.utc) - moment).total_seconds())
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    if days:
        return f"{days}d {hours}h ago"
    if hours:
        return f"{hours}h {minutes}m ago"
    return f"{minutes}m ago"


def clip(lines: list[str], limit: int = MAX_LIST_ITEMS) -> str:
    """Join lines for an embed field, cut to the list limit and Discord's 1024 chars."""
    shown = lines[:limit]
    if len(lines) > limit:
        shown.append(f"... and {len(lines) - limit} more")
    text = "\n".join(shown) or "-"
    return text if len(text) <= 1000 else text[:997] + "..."


# ---------------------------------------------------------------- Kubernetes (blocking; run in a thread)
def collect_status() -> discord.Embed:
    bad_nodes: list[str] = []
    good_nodes: list[str] = []
    for node in core_api.list_node(_request_timeout=K8S_TIMEOUT).items:
        conditions = {c.type: c.status for c in node.status.conditions}
        pressure = [
            t for t in ("MemoryPressure", "DiskPressure", "PIDPressure") if conditions.get(t) == "True"
        ]
        ready = conditions.get("Ready") == "True"
        if ready and not pressure:
            good_nodes.append(f"✅ {node.metadata.name}")
        else:
            detail = "NotReady" if not ready else ", ".join(pressure)
            bad_nodes.append(f"❌ {node.metadata.name} ({detail})")

    pod_lines: list[str] = []
    for pod in core_api.list_pod_for_all_namespaces(_request_timeout=K8S_TIMEOUT).items:
        phase = pod.status.phase
        if phase == "Succeeded":  # finished jobs are fine
            continue
        statuses = pod.status.container_statuses or []
        all_statuses = (pod.status.init_container_statuses or []) + statuses
        waiting = [
            cs.state.waiting.reason for cs in all_statuses if cs.state and cs.state.waiting and cs.state.waiting.reason
        ]
        waiting = [reason for reason in waiting if reason != "PodInitializing"] or waiting
        waiting = list(dict.fromkeys(waiting))  # drop duplicates
        restarts = sum(cs.restart_count for cs in all_statuses)
        if phase != "Running" or waiting or not all(cs.ready for cs in statuses):
            reason = ", ".join(waiting) or pod.status.reason or phase
            pod_lines.append(
                f"{pod.metadata.namespace}/{pod.metadata.name}: {reason} (restarts: {restarts})"
            )
    problems = len(bad_nodes) + len(pod_lines)

    embed = discord.Embed(
        title="Cluster status",
        colour=discord.Colour.green() if problems == 0 else discord.Colour.red(),
    )
    embed.add_field(name="Nodes", value=clip(bad_nodes + good_nodes, 10), inline=False)
    embed.add_field(
        name="Pods with problems",
        value=clip(pod_lines) if pod_lines else "None",
        inline=False,
    )
    return embed


def collect_backups() -> discord.Embed:
    bad: list[str] = []
    good: list[str] = []
    for cj in batch_api.list_cron_job_for_all_namespaces(_request_timeout=K8S_TIMEOUT).items:
        name = f"{cj.metadata.namespace}/{cj.metadata.name}"
        last_ok = cj.status.last_successful_time
        flag = "✅"
        if cj.spec.suspend:
            flag = "⏸️"
        elif last_ok is None:
            flag = "⚠️"
        elif (datetime.now(timezone.utc) - last_ok).total_seconds() > BACKUP_MAX_AGE_HOURS * 3600:
            flag = "⚠️"
        (good if flag == "✅" else bad).append(f"{flag} {name}: last success {ago(last_ok)}")
    if not bad and not good:
        bad.append("⚠️ No CronJobs found")

    embed = discord.Embed(
        title="CronJobs and backups",
        colour=discord.Colour.orange() if bad else discord.Colour.green(),
    )
    embed.add_field(
        name=f"Warning after {BACKUP_MAX_AGE_HOURS}h without success",
        value=clip(bad + good),
        inline=False,
    )
    return embed


# ---------------------------------------------------------------- Jellyfin
async def collect_jellyfin() -> discord.Embed:
    if not JELLYFIN_URL or not JELLYFIN_API_KEY:
        return discord.Embed(
            title="Jellyfin",
            description="JELLYFIN_URL or JELLYFIN_API_KEY is missing in .env.",
            colour=discord.Colour.orange(),
        )
    async with httpx.AsyncClient(timeout=10) as http:
        response = await http.get(
            f"{JELLYFIN_URL}/Sessions",
            headers={"Authorization": f'MediaBrowser Token="{JELLYFIN_API_KEY}"'},
        )
        response.raise_for_status()
        sessions = response.json()

    playing = [s for s in sessions if s.get("NowPlayingItem")]
    embed = discord.Embed(title="Jellyfin", colour=discord.Colour.blue())
    if not playing:
        embed.description = "Nobody is watching right now."
        return embed

    for s in playing:
        item = s["NowPlayingItem"]
        title = item.get("Name", "?")
        if item.get("SeriesName"):
            title = f"{item['SeriesName']} - {title}"
        method = (s.get("PlayState") or {}).get("PlayMethod", "?")
        detail = f"{s.get('UserName', '?')} on {s.get('DeviceName', '?')} ({s.get('Client', '?')})\n{method}"
        transcoding = s.get("TranscodingInfo")
        if transcoding:
            if transcoding.get("IsVideoDirect"):
                detail += ", video: direct (not transcoded)"
            else:
                accel = transcoding.get("HardwareAccelerationType") or "none"
                codec = transcoding.get("VideoCodec", "?")
                detail += f", video: {codec}, configured acceleration: {accel}"
        embed.add_field(name=title[:250], value=detail[:1000], inline=False)
    return embed


# ---------------------------------------------------------------- bot
class AllowlistTree(app_commands.CommandTree):
    """Runs before EVERY slash command; rejects anyone not on the allowlist."""

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id in ALLOWED_USER_IDS:
            return True
        log.warning("Blocked %s (%s)", interaction.user, interaction.user.id)
        await interaction.response.send_message("You are not allowed to use this bot.", ephemeral=True)
        return False


class HomelabBot(discord.Client):
    def __init__(self) -> None:
        super().__init__(intents=discord.Intents.default())  # slash commands need no extra intents
        self.tree = AllowlistTree(self)

    async def setup_hook(self) -> None:
        global core_api, batch_api
        try:
            if os.environ.get("KUBERNETES_SERVICE_HOST"):
                k8s_config.load_incluster_config()  # running in a pod: use its ServiceAccount
            else:
                k8s_config.load_kube_config()  # on a PC: honours the KUBECONFIG environment variable
            core_api = k8s.CoreV1Api()
            batch_api = k8s.BatchV1Api()
        except Exception:
            log.exception("Could not load the kubeconfig; /status and /backups will not work")
        self.tree.copy_global_to(guild=GUILD)
        await self.tree.sync(guild=GUILD)

    async def on_ready(self) -> None:
        log.info("Logged in as %s (id %s)", self.user, self.user.id)
        if not ALLOWED_USER_IDS:
            log.warning("ALLOWED_USER_IDS is empty: every command will be rejected")


bot = HomelabBot()


@bot.tree.command(description="Check that the bot is alive")
async def ping(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(f"Pong! {round(bot.latency * 1000)} ms", ephemeral=True)


@bot.tree.command(description="Nodes and unhealthy pods")
async def status(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True, ephemeral=True)  # Discord wants a reply within 3 seconds
    if core_api is None:
        await interaction.followup.send("No Kubernetes access (kubeconfig not loaded).", ephemeral=True)
        return
    embed = await asyncio.to_thread(collect_status)  # the kubernetes client blocks, so use a thread
    await interaction.followup.send(embed=embed, ephemeral=True)


@bot.tree.command(description="When did the backup CronJobs last succeed?")
async def backups(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True, ephemeral=True)
    if batch_api is None:
        await interaction.followup.send("No Kubernetes access (kubeconfig not loaded).", ephemeral=True)
        return
    embed = await asyncio.to_thread(collect_backups)
    await interaction.followup.send(embed=embed, ephemeral=True)


@bot.tree.command(description="Who is watching Jellyfin, and is the GPU transcoding?")
async def jellyfin(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True, ephemeral=True)
    embed = await collect_jellyfin()
    await interaction.followup.send(embed=embed, ephemeral=True)


@bot.tree.error
async def on_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
    log.exception("Command failed", exc_info=error)
    message = "Something went wrong. Check the bot's console."
    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


if __name__ == "__main__":
    discord.utils.setup_logging(level=logging.INFO)
    bot.run(TOKEN, log_handler=None)
