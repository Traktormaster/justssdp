import asyncio
import ipaddress
import random
import re
import socket
import uuid
from contextlib import asynccontextmanager
from typing import Optional, AsyncGenerator, List, Tuple

import asyncio_dgram

from justssdp.utility import (
    pack_upnp_multicast_member_ship_request_value,
    hacky_repeat_igmp_membership,
    get_nice_platform_name,
)

try:
    import ifaddr
except ImportError:
    ifaddr = None


class SSDPServer:
    DEVICE_TYPE_RE = re.compile(r"^urn:[a-z0-9-]+:device:[a-zA-Z0-9-]{1,64}:\d+$")

    def __init__(
        self,
        upnp_udn: str,
        upnp_device_type: str,
        upnp_description_url="http://%s/",
        upnp_mcast_group="239.255.255.250",
        upnp_mcast_port=1900,
        use_hacky_igmp_membership_fix: bool = False,
    ):
        if not self.DEVICE_TYPE_RE.match(upnp_device_type):
            raise ValueError("DeviceType is not valid")
        self.upnp_udn = str(uuid.UUID(upnp_udn))  # verify and normalize this is a valid uuid
        self.upnp_device_type = upnp_device_type
        self.upnp_description_url = upnp_description_url
        self.upnp_mcast_group = upnp_mcast_group
        self.upnp_mcast_port = upnp_mcast_port
        self.use_hacky_igmp_membership_fix = use_hacky_igmp_membership_fix
        # state
        self._task = None

    async def start(self) -> asyncio.Event:
        if self._task is not None:
            raise Exception("already running")
        ready = asyncio.Event()
        self._task = asyncio.create_task(self._upnp_server_task(ready))
        return ready

    async def stop(self):
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None

    @asynccontextmanager
    async def run(self) -> AsyncGenerator[asyncio.Event, None]:
        ready = await self.start()
        try:
            yield ready
        finally:
            await self.stop()

    def _create_upnp_socket(self) -> socket.socket:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("", self.upnp_mcast_port))
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        mreq = pack_upnp_multicast_member_ship_request_value(self.upnp_mcast_group)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        return sock

    async def _upnp_server_task(self, ready: asyncio.Event):
        sock = self._create_upnp_socket()
        stream = await asyncio_dgram.from_socket(sock)
        tasks = set()
        await self._customize_socket_loop(sock, tasks)
        ready.set()
        try:
            while True:
                data, remote_addr = await stream.recv()
                headers = self._looking_for_me(data)
                if headers:
                    presentation_url = await self._get_presentation_url(remote_addr)
                    if presentation_url:
                        t = asyncio.create_task(
                            self._respond_to_upnp_discovery(stream, remote_addr, headers, presentation_url)
                        )
                        t.add_done_callback(lambda t_: tasks.discard(t_))
                        tasks.add(t)
        finally:
            if tasks:
                # wait a little for last responses to be sent if any
                _, leftover = await asyncio.wait(list(tasks), timeout=6, return_when=asyncio.ALL_COMPLETED)
                if leftover:
                    for t in leftover:
                        t.cancel()
                    await asyncio.gather(*leftover, return_exceptions=True)

    async def _customize_socket_loop(self, sock: socket.socket, tasks: set):
        if self.use_hacky_igmp_membership_fix:
            t = asyncio.create_task(
                hacky_repeat_igmp_membership(sock, pack_upnp_multicast_member_ship_request_value(self.upnp_mcast_group))
            )
            t.add_done_callback(lambda t_: tasks.discard(t_))
            tasks.add(t)

    async def _get_presentation_url(self, remote_addr: Tuple[str, int]) -> str:
        if self.upnp_description_url.find("%s") >= 0 and ifaddr is not None:
            ra = ipaddress.IPv4Address(remote_addr[0])
            if ra.is_private:
                for addr, net in self._get_ip_addr_net_list():
                    if ra in net:
                        return self.upnp_description_url.replace("%s", str(addr), 1)
        return self.upnp_description_url

    def _get_ip_addr_net_list(self) -> List[Tuple[ipaddress.IPv4Address, ipaddress.IPv4Network]]:
        ips = []
        adapters = ifaddr.get_adapters()
        for adapter in adapters:
            for ip in adapter.ips:
                if ip.is_IPv4:
                    addr = ipaddress.IPv4Address(ip.ip)
                    if addr.is_private:
                        net = ipaddress.IPv4Network(f"{ip.ip}/{ip.network_prefix}", strict=False)
                        ips.append((addr, net))
        return ips

    def _looking_for_me(self, data: bytes) -> Optional[dict]:
        try:
            headers = self._parse_m_search_headers(data.decode("utf-8"))
            if headers.get("ST") in ("ssdp:all", "upnp:rootdevice", self.upnp_device_type):
                headers["MX"] = max(1, min(int(headers["MX"]), 5))
                return headers
        except Exception:
            pass

    def _parse_m_search_headers(self, raw_request: str) -> dict:
        headers = {}
        lines = raw_request.split("\r\n")
        if lines[0].upper() == "M-SEARCH * HTTP/1.1":
            for line in lines[1:]:
                if line.strip() == "":
                    break
                key, value = line.split(": ", 1)
                headers[key.upper()] = value
        return headers

    async def _respond_to_upnp_discovery(self, stream, remote_addr, headers: dict, location: str):
        await asyncio.sleep(random.random() * headers["MX"])
        data = "\r\n".join(
            [
                "HTTP/1.1 200 OK",
                "CACHE-CONTROL: max-age=1800",
                "EXT: ",
                "LOCATION: " + location,
                f"SERVER: {get_nice_platform_name().title()} UPnP/1.0 JustSSDP/1",
                "ST: " + headers["ST"],
                f"USN: uuid:{self.upnp_udn}::upnp:rootdevice",
                "",
            ]
        ).encode("utf-8")
        await stream.send(data, remote_addr)
