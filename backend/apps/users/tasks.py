import logging

from asgiref.sync import async_to_sync
from celery import shared_task
from channels.layers import get_channel_layer

logger = logging.getLogger(__name__)


@shared_task
def publish_user_event(user_id: int, payload: dict) -> None:
    channel_layer = get_channel_layer()
    if channel_layer is None:
        logger.warning("Channel layer не настроен")
        return
    async_to_sync(channel_layer.group_send)(
        f"user_{user_id}",
        {"type": "user.event", "payload": payload},
    )
