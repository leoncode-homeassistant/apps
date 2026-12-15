"""Prepare a reviewed update of the secondary OTBR app."""
from pathlib import Path
import re
import sys


def version(value):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value):
        raise ValueError(f"Expected stable release, got {value!r}")
    return tuple(map(int, value.split(".")))


def update(latest):
    app = Path("otbr-secondary")
    docker = app / "Dockerfile"
    config = app / "config.yaml"
    catalog = Path("README.md")
    changes = app / "CHANGELOG.md"
    image = "FROM ghcr.io/home-assistant/app-openthread-border-router:"
    source = docker.read_text()
    current = source.splitlines()[0].removeprefix(image)
    if version(latest) <= version(current):
        print(f"Keeping {current}")
        return
    settings = config.read_text()
    old, = re.findall(r'^version: "([^"]+)"$', settings, re.M)
    major, minor, patch = version(old)
    new = f"{major}.{minor}.{patch + 1}"
    index = catalog.read_text()
    row, = [line for line in index.splitlines() if "](otbr-secondary)" in line]
    log = changes.read_text()
    if f"`{old}`" not in row or not log.startswith("# Changelog\n\n"):
        raise ValueError("Check catalog and changelog layout")
    docker.write_text(source.replace(image + current, image + latest, 1))
    config.write_text(settings.replace(f'version: "{old}"', f'version: "{new}"', 1))
    catalog.write_text(index.replace(row, row.replace(f"`{old}`", f"`{new}`")))
    entry = f"## {new}\n\n- Update the Home Assistant OTBR base image to {latest}.\n\n"
    changes.write_text("# Changelog\n\n" + entry + log.removeprefix("# Changelog\n\n"))


if __name__ == "__main__":
    update(sys.argv[1])
