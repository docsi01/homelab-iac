"""Uses Discord activity to tell if someone is in game.

Needs the presence intent and a server shared with the user.
"""

import asyncio
import time

import discord

# Exact match, PoE1 shows up as just "Path of Exile"
GAME_NAME = "Path of Exile 2"


def is_playing(activities):
    return any(activity.name == GAME_NAME for activity in activities)


class GameActivity:
    def __init__(self):
        self.playing = set()
        self.last_playing = {}  # user ID -> timestamp

    def presence_changed(self, user_id, activities):
        # Events also catch sessions that start and end between two sale checks
        playing = is_playing(activities)
        if playing or user_id in self.playing:
            self.last_playing[user_id] = time.time()
        if playing:
            self.playing.add(user_id)
        else:
            self.playing.discard(user_id)

    async def check(self, client, user_id):
        """True if they're playing, False if not, None if we can't tell."""
        for guild in client.guilds:
            try:
                members = await guild.query_members(user_ids=[user_id], presences=True)
            except asyncio.TimeoutError:
                continue
            if not members:
                continue
            self.presence_changed(user_id, members[0].activities)
            if is_playing(members[0].activities):
                return True
            # Only the desktop client detects games, so web or mobile proves nothing.
            # Invisible users show up as offline, so that's no proof either.
            if members[0].desktop_status is not discord.Status.offline:
                return False
            return None
        return None
