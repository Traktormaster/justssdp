import argparse
import asyncio
import socket
import struct
import time
from typing import AsyncGenerator, Tuple

import asyncio_dgram


async def upnp_search_client(
    upnp_st="upnp:rootdevice",
    upnp_mx=2,
    upnp_mcast_group="239.255.255.250",
    upnp_mcast_port=1900,
    timeout=5,
    decode_errors="replace",  # prevent a faulty or malicious device from blocking the discovery with bad response
) -> AsyncGenerator[Tuple[Tuple[str, int], str], None]:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, struct.pack("b", 4))
    stream = await asyncio_dgram.from_socket(sock)
    await stream.send(
        "\r\n".join(
            [
                "M-SEARCH * HTTP/1.1",
                f"HOST: {upnp_mcast_group}:{upnp_mcast_port}",
                'MAN: "ssdp:discover"',
                f"MX: {upnp_mx}",
                f"ST: {upnp_st}",
                "",
            ]
        ).encode("utf-8"),
        (upnp_mcast_group, upnp_mcast_port),
    )
    try:
        while timeout > 0:
            t = time.perf_counter()
            async with asyncio.timeout(timeout):
                data, remote_addr = await stream.recv()
            timeout -= time.perf_counter() - t
            yield remote_addr, data.decode(errors=decode_errors)
    except asyncio.TimeoutError:
        pass
    finally:
        stream.close()


async def _main(args):
    async for remote_addr, data in upnp_search_client(
        args.upnp_st, args.upnp_mx, args.upnp_mcast_group, args.upnp_mcast_port, args.timeout
    ):
        print("=== Host discovered at", remote_addr)
        for line in data.splitlines():
            print("   ", line)


def _search_main():
    parser = argparse.ArgumentParser("JustSSDP search tool")
    parser.add_argument(
        "--upnp_st",
        default="upnp:rootdevice",
        help="search target selects which devices will respond to the discovery request; "
        "examples: 'ssdp:all' 'upnp:rootdevice' 'urn:example-com:device:Example:1'",
    )
    parser.add_argument("--upnp_mx", type=int, default=2, help="how many seconds to delay the response")
    parser.add_argument("--upnp_mcast_group", default="239.255.255.250")
    parser.add_argument("--upnp_mcast_port", type=int, default=1900)
    parser.add_argument("--timeout", type=int, default=5, help="how many seconds to wait for responses")
    args = parser.parse_args()

    asyncio.run(_main(args))


if __name__ == "__main__":
    _search_main()
