import os
import shutil
from collections import defaultdict

from setuptools import setup, find_packages

HERE = os.path.abspath(os.path.dirname(__file__))
VERSION = "0.1.0"

with open(os.path.join(HERE, "README.md"), encoding="utf-8") as f:
    long_description = f.read()

requirements = defaultdict(list)
for name in os.listdir(os.path.join(HERE, "requirements")):
    if name not in ("base.in", "ifaddr.in"):
        continue
    reqs = requirements[name.rpartition(".")[0]]
    with open(os.path.join(HERE, "requirements", name)) as f:
        for line in f:
            line = line.strip()
            if line.startswith("#") or line.startswith("-r"):
                continue
            reqs.append(line)
install_requirements = requirements.pop("base")


# Manually cleaning before build is required.
for p in [os.path.join(HERE, "build"), os.path.join(HERE, "dist"), os.path.join(HERE, "justssdp.egg-info")]:
    if os.path.exists(p):
        shutil.rmtree(p)

setup(
    name="justssdp",
    version=VERSION,
    description="SSDP without other UPnP silliness.",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/Traktormaster/justssdp",
    author="Nándor Mátravölgyi",
    author_email="nandor.matra@gmail.com",
    license="MIT",
    classifiers=[
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: Implementation :: CPython",
        "Intended Audience :: Developers",
    ],
    packages=[p for p in find_packages(where=HERE, include=["justssdp*"]) if not p.startswith("justssdp_")],
    # package_data=package_data,
    install_requires=install_requirements,
    extras_require=dict(requirements),
    python_requires=">=3.11",
)
