# OpenThread Border Router Secondary

Run one additional network RCP alongside the official Home Assistant OpenThread Border Router app. The primary app owns `wpan0` and the Backbone Router service. This app uses `wpan1`, a separate data directory, independent firewall sets and a supervisor-facing REST endpoint on port 8181.

[Setup](DOCS.md) · [Upstream](https://github.com/home-assistant/app-openthread-border-router)

## Updating

The Update OTBR Secondary workflow checks stable upstream releases daily at 03:25 Europe/Berlin. It opens or updates a pull request and dispatches lint and unpublished builds for both architectures. Review and merge manually. To check on demand, run the workflow on main.

The Dockerfile pins the official Home Assistant OTBR image. The build applies adapt.py to the scripts included in that image. No separate source archive or fork is needed.

Review upstream changes to s6, firewall rules, discovery and the OTBR binaries. Test start, restart and stop alongside a primary router. Check both interfaces, border agent ports, network attachment and firewall sets. Merging into main publishes the image. Installation is separate.

Based on the [Home Assistant OTBR app](https://github.com/home-assistant/app-openthread-border-router), Apache-2.0. LeonCode adaptations are applied by adapt.py at build time.
