"""Routage Channels : le canal ``mail`` est consomme par le service ``worker``."""
from channels.routing import ChannelNameRouter, ProtocolTypeRouter

from mails.consumers import MailConsumer

application = ProtocolTypeRouter({
    "channel": ChannelNameRouter({
        "mail": MailConsumer.as_asgi(),
    }),
})
