"""Routage Channels. Le consommateur du canal `mail` est fourni par l'app `mails` (0.5)."""
from channels.routing import ChannelNameRouter, ProtocolTypeRouter

application = ProtocolTypeRouter({
    "channel": ChannelNameRouter({}),
})
