# OpenThread Border Router Secondary

Run one additional network RCP alongside the official Home Assistant OpenThread Border Router app. The primary app owns `wpan0` and the Backbone Router service. This app uses `wpan1`, a separate data directory, independent firewall sets and a supervisor-facing REST endpoint on port 8181.

[Setup](DOCS.md) · [Source fork](https://github.com/leoncode-homeassistant/app-openthread-border-router)

## Updating

1. Sync the source fork with Home Assistant. Review upstream changes to s6, firewall names, discovery and the OTBR binaries.
2. In Dockerfile pin the corresponding official image and full fork commit. Verify the SHA-256 of the GitHub archive for that revision and update the checksum.
3. Build the image. The build imports the pinned fork's s6 scripts. The adaptation step rejects missing scripts and incompatible layouts. Test first start, restart and stop alongside a primary router. Check both interfaces, border agent ports, network attachment and firewall sets.
4. Bump config.yaml and update the changelog and catalog. The apps repository builds and publishes the image.

Based on the [Home Assistant OTBR app](https://github.com/home-assistant/app-openthread-border-router), Apache-2.0. LeonCode adaptations are applied by adapt.py at build time.
