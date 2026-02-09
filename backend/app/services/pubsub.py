"""Compatibility re-export for app.services.pubsub"""
from app.infrastructure.messaging.pubsub import (
    PubSubService,
    get_pubsub,
    close_pubsub,
)

__all__ = ["PubSubService", "get_pubsub", "close_pubsub"]
