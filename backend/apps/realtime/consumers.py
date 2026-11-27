from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from apps.users.services.tokens import user_from_access


class UpdatesConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        raw = parse_qs(self.scope.get("query_string", b"").decode()).get("token", [""])[0]
        user = await database_sync_to_async(user_from_access)(raw)
        if user is None:
            await self.close(code=4401)
            return
        self.group_name = f"user_{user.pk}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        group_name = getattr(self, "group_name", None)
        if group_name:
            await self.channel_layer.group_discard(group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("type") == "ping":
            await self.send_json({"type": "pong"})

    async def user_event(self, event):
        await self.send_json(event["payload"])
