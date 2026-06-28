import asyncio
import socket
import struct
import sys


def pack_upnp_multicast_member_ship_request_value(upnp_mcast_group: str) -> bytes:
    return struct.pack("4sl", socket.inet_aton(upnp_mcast_group), socket.INADDR_ANY)


async def hacky_repeat_igmp_membership(sock: socket.socket, mreq: bytes):
    """
    In some network setups the IGMP memberships time out and the message routing breaks.
    There are numerous posts about this issue on the internet with various solutions, of which often hardly any
    work in my experience. So, here is this thing that will force re-establishing the membership and thus re-adding
    the missing mdb record that timed out.
    This is not used by default, although there is nothing wrong with doing this... aside from being a barbarian.
    """
    while True:
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_DROP_MEMBERSHIP, mreq)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        await asyncio.sleep(60)


def get_nice_platform_name() -> str:
    platform = sys.platform
    if platform.startswith("win") or platform.startswith("cygwin"):
        platform = "windows"
    elif platform.startswith("darwin"):
        platform = "macos"
    return platform
