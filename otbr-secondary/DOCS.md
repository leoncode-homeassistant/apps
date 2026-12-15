# Setup

Install alongside a working official OpenThread Border Router app. Confirm that Home Assistant has the intended preferred Thread network and credentials before starting. Ensure that wpan1 and port 8181 are free. Only run one secondary instance.

Set **network_device** to the host and TCP port of a dedicated Thread RCP, for example `thread-radio.local:6638`. Match the radio baud rate and flow control. Keep the firewall enabled. Leave NAT64 and beta disabled unless you have tested them. Use a trusted wired network for the serial connection.

Start the app and check the OpenThread Border Router integration. Confirm that both radios appear on the same preferred Thread network. The secondary agent disables its Backbone Router role to avoid sharing the primary UDP socket. A startup warning about UDP 61631 can occur before this setting takes effect. No additional web console is exposed.

If attachment fails, stop this app and check the RCP mode, endpoint and exclusive socket access. Leave the primary app running. Always back up the Home Assistant configuration before changing Thread credentials.
