# Setup

Install alongside a working official OpenThread Border Router app. Confirm that Home Assistant has the intended preferred Thread network and credentials before starting. Ensure that wpan1 and port 8181 are free. Only run one secondary instance.

Set **network_device** to the host and TCP port of a dedicated Thread RCP, for example `thread-radio.local:6638`. Match the radio baud rate and flow control. Keep the firewall enabled. Leave NAT64 and beta disabled unless you have tested them. Use a trusted wired network for the serial connection.

Start the app and check the OpenThread Border Router integration. Confirm that both radios appear on the same preferred Thread network. The secondary agent disables its Backbone Router role to avoid sharing the primary UDP socket. A startup warning about UDP 61631 can occur before this setting takes effect. No additional web console is exposed.

If attachment fails, stop this app and check the RCP mode, endpoint and exclusive socket access. Leave the primary app running. Always back up the Home Assistant configuration before changing Thread credentials.

## Optional startup settings

- `mdns_hostname` sets the secondary border router's mDNS host label. Use a unique lowercase DNS label of up to 63 characters, without .local. Keep it distinct from the radio's own hostname. Leave it unset for the generated name.
- `request_router_on_start` defaults to false. When enabled, the app waits up to three minutes for attachment on wpan1. If attached as a child, it requests the router role once and checks for confirmation for up to one minute. An existing router or leader needs no request. Thread controls the final role and may change it later. The app does not change network thresholds or repeat the request on a later role change.

Restart this app after changing settings. To restore the defaults, clear the hostname and disable the request.
