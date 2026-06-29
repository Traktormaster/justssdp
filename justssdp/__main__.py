import argparse
import asyncio
import logging
import uuid

from justssdp.server import SSDPServer

logger = logging.getLogger(__name__)


async def _main(args):
    upnp_udn = args.upnp_udn_or_salt
    try:
        uuid.UUID(upnp_udn)
    except ValueError:
        upnp_udn = str(uuid.uuid5(uuid.NAMESPACE_URL, f"http://justssdp.local/{uuid.getnode()}/{upnp_udn}"))
    srv = SSDPServer(
        upnp_udn,
        args.upnp_device_type,
        args.upnp_description_url,
        args.upnp_mcast_group,
        args.upnp_mcast_port,
        args.use_hacky_igmp_membership_fix,
    )
    async with srv.run() as ready:
        await ready.wait()
        logger.info("JustSSDP server running...")
        while True:
            await asyncio.sleep(60)


def _server_main():
    parser = argparse.ArgumentParser("JustSSDP server")
    parser.add_argument(
        "upnp_udn_or_salt",
        help="either a UUID for unique identification of this device advertised with SSDP or "
        "an arbitrary string to be used along with the machine id to generate a unique host-specific UUID",
    )
    parser.add_argument(
        "upnp_device_type",
        help="advertised device type; usable for discovering the device with SSDP search; must have the format "
        "'urn:<vendor-domain>:device:<device-type>:<version>' for example: 'urn:example-com:device:Example:1'",
    )
    parser.add_argument(
        "--upnp_description_url",
        default="http://%s/",
        help="URL to the UPnP XML description of the rootdevice; the '%s' is automatically replaced with the local"
        "private ip address of the system that is in the came network that the request came from; this service does"
        "not provide such description, since it does not serve over HTTP and since there is no actual UPnP service"
        "here, we're just participating in SSDP for host-discovery.",
    )
    parser.add_argument("--upnp_mcast_group", default="239.255.255.250")
    parser.add_argument("--upnp_mcast_port", type=int, default=1900)
    parser.add_argument(
        "--use_hacky_igmp_membership_fix",
        action="store_true",
        help="force multicast group membership refresh by manually re-adding the socket to it",
    )
    args = parser.parse_args()

    try:
        asyncio.run(_main(args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    _server_main()
