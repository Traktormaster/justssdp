import os
import random
import subprocess
import sys
import time
import uuid


def test_justssdp_local():
    udn = str(uuid.uuid4())
    name = "x" + os.urandom(3).hex()
    device_type = f"urn:{name}-com:device:{name.title()}:{random.randint(1, 3)}"
    ps = subprocess.Popen([sys.executable, "-m", "justssdp", udn, device_type])
    try:
        time.sleep(1)
        for args in [
            [sys.executable, "-m", "justssdp.search"],
            [sys.executable, "-m", "justssdp.search", "--upnp_st", device_type],
        ]:
            r = subprocess.check_output(args, text=True)
            assert r.find("UPnP/1.0 JustSSDP/1") > 0
            assert r.find(f"USN: uuid:{udn}::upnp:rootdevice") > 0
    finally:
        if ps.poll() is None:
            ps.terminate()
            ps.wait()
