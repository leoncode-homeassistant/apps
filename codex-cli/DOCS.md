# Codex CLI for Home Assistant OS

Codex CLI turns your Home Assistant OS installation into a persistent remote
Codex workspace. Connect over SSH or Remote Control, work
directly with the Home Assistant configuration, and optionally expose Home
Assistant operations to Codex through HA-MCP.

## Before you install

You need:

- Home Assistant OS or Home Assistant Supervised;
- an SSH key pair for SSH, or a ChatGPT account for Remote Control;
- optionally, the [HA-MCP](https://github.com/homeassistant-ai/ha-mcp) app or
  custom component.

The app intentionally does not receive the Docker socket or unrestricted host
access. It does receive read-write access to the Home Assistant configuration,
backups, and shared data.

The image includes the distribution-provided `bubblewrap` executable used by
Codex's Linux sandbox. The actual sandbox also depends on the namespace and
seccomp operations allowed by the Home Assistant host. If the host blocks
nested sandboxing, the app container may not be able to provide Codex's nested
Linux sandbox even though `bubblewrap` is installed.

## Configuration

```yaml
ssh_enabled: true
remote_control_enabled: false
authorized_keys:
  - ssh-ed25519 AAAA... your-name
ha_mcp_url: "http://192.168.1.20:9583/private_YOUR_SECRET_PATH"
codex_provider: openai
codex_provider_name: ""
codex_base_url: ""
codex_model: ""
codex_additional_models: []
codex_api_key: ""
codex_approval_policy: default
codex_sandbox_mode: default
codex_web_search: default
codex_model_verbosity: default
codex_reasoning_summary: default
codex_reasoning_effort: default
codex_plugins_enabled: true
allow_tcp_forwarding: false
```

### Remote Control (experimental)

Remote Control reports the Home Assistant host's hostname (for example,
`homeassistant`), not the Home Assistant instance's display name. The app
shares the host's UTS namespace, so SSH sessions also see this hostname.
There is no separate name setting in the app.

1. Enable `remote_control_enabled`. Keep SSH enabled during migration. For
   remote-only installs, set `ssh_enabled: false`, leave `authorized_keys: []`
   and clear the SSH host port in Network. At least one mode must be enabled.
2. With OpenAI, Remote Control uses your ChatGPT account. For a custom
   provider such as OmniRoute, set its name, base URL, model and masked
   `codex_api_key`. The remote process uses that key via `HA_PROVIDER_API_KEY`
   for model requests, not for signing in to ChatGPT.
3. Restart the app and select **Open Web UI → Sign in with ChatGPT**.
   Enter the device code on the OpenAI login page. Use the same account
   and workspace as your desktop. Enable device code login if required.
4. Select **Generate pairing code** and enter this second code in the
   desktop app's manual pairing dialog. Select `/workspace` on the host.
   Check a read-only request and verify your provider's request log before
   disabling SSH. No public Ingress port or SSH tunnel is needed.

The two modes share workspace files but use separate histories and credentials:
`/data/remote` for Remote Control and `/data/codex` for SSH. Protect backups.
Only trusted administrators should have access to the web UI. Never share
either code. Use **Sign out** to stop the remote daemon and log out. Remove
paired devices separately in your account. Disable Remote Control and restart
the app to prevent automatic startup. A failed start retries after 30 seconds.

### `authorized_keys`

When SSH is enabled, add at least one complete public SSH key. Password authentication is disabled
and cannot be enabled through the app configuration.

Generate a dedicated key if needed:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_homeassistant
cat ~/.ssh/id_ed25519_homeassistant.pub
```

### `ha_mcp_url`

This option is optional. Paste the local connection URL shown by HA-MCP. The
private path is a credential: keep it in the Home Assistant app configuration,
never commit it to Git, and rotate it if it is exposed.

When configured, the app maintains a `home_assistant` MCP server entry in
`/data/codex/config.toml` and, when Remote Control is enabled, in
`/data/remote/config.toml`. Protect both copies and their backups. After
rotating the URL, restart with Remote Control enabled to update both profiles.

### `codex_provider`

Select `custom` to use an OpenAI-compatible Responses API such as OmniRoute.
Select `openai` to use Codex's built-in OpenAI provider directly.

With `openai`, the custom provider name and base URL are ignored. You can sign
in with ChatGPT or enter an OpenAI Platform API key. No proxy is involved.

### `codex_provider_name`

The display name of the custom provider. It is empty by default and ignored
when `codex_provider` is set to `openai`.

### `codex_base_url`

The custom provider's Responses API base URL. It is empty by default and
ignored when `codex_provider` is set to `openai`.

### `codex_model`

This optional model identifier is sent to the selected provider. It is empty
by default so Codex selects its own default. When set, the selected provider
must support the configured model identifier.

### `codex_additional_models`

For custom providers, the app builds a local model list at startup for SSH and
Remote Control. The configured model comes first. Additional IDs are optional:

```yaml
codex_model: "gpt-6.3-astra"
codex_additional_models:
  - "gpt-6.2-sol"
```

Use the exact IDs supported by your provider. The app does not check provider
availability. Known IDs use the CLI's bundled metadata; other IDs use generic
settings. If the bundled lookup fails, all entries use generic settings.
The default is the profile's manual top-level `model`, then `codex_model`,
then the first nonblank additional ID. With no app IDs, normal discovery applies.
A manually configured `model_catalog_json` takes precedence. OpenAI ignores
the additional list.

### `codex_api_key`

For SSH, this optional password field provides a convenient way to authenticate during
app startup. Enter the API key for the selected provider. With `custom`, this
is the custom provider's key; with `openai`, it is an OpenAI Platform API key.

When SSH is enabled and the field is set, the app passes the key to the official
`codex login --with-api-key` command through standard input. Codex stores the
resulting authentication persistently under `/data/codex`. The key is never
written to the generated `config.toml`, container image, repository, or logs.

The password field masks the value in the Home Assistant interface, but the
value remains part of the app configuration and may be included in Home
Assistant backups. Leave it empty if you prefer to authenticate through the
Codex desktop dialog or interactively inside the SSH session.

For SSH only, when this field is empty and Codex desktop asks you to authenticate the remote
CLI, choose **Enter API key** and enter the key belonging to the selected
provider. For OmniRoute, enter your OmniRoute key, not an OpenAI Platform key.
Do not choose **Continue with ChatGPT** when `custom` is selected. ChatGPT
subscription authentication is intended for the direct OpenAI provider.

### Codex runtime defaults

The following options write persistent defaults to Codex's managed section in
`/data/codex/config.toml`. Select `default` to omit a setting and let Codex or
the selected model choose its normal behavior:

- `codex_approval_policy`: `untrusted`, `on-request`, or `never`;
- `codex_sandbox_mode`: `read-only`, `workspace-write`, or
  `danger-full-access`;
- `codex_web_search`: `disabled`, `cached`, `indexed`, or `live`;
- `codex_model_verbosity`: `low`, `medium`, or `high`;
- `codex_reasoning_summary`: `auto`, `concise`, `detailed`, or `none`;
- `codex_reasoning_effort`: `minimal`, `low`, `medium`, `high`, `xhigh`, or
  `ultra`, when supported by the selected model.

`danger-full-access` removes Codex's nested command sandbox, but it does not
escape the Home Assistant app container. It still gives Codex unrestricted
access to all paths and network resources available inside that container,
including the mounted Home Assistant configuration, backups, and shared data.

`never` prevents interactive approval prompts. Use it only when unattended
operation is intentional and the selected sandbox provides sufficient
protection.

The desktop setting that controls which reasoning levels appear in its model
picker is local UI state and is not a Codex CLI runtime default. The app option
therefore configures the reasoning effort actually used by new Codex sessions.

### `codex_plugins_enabled`

When disabled, the app writes a system Codex requirement that blocks installed
plugins. When enabled, it leaves plugin availability unconstrained. This option
does not install, remove, or individually enable plugins.

### `allow_tcp_forwarding`

Keep this disabled unless SSH port forwarding is explicitly required. Enabling
it expands what an authenticated SSH client can reach through the app.

## Start and connect

The default host port is `2222`. The app provides the `root` SSH account only;
your computer's local username will not exist inside the container. After
starting the app, connect with:

```bash
ssh -p 2222 -i ~/.ssh/id_ed25519_homeassistant root@homeassistant.local
```

If the log reports `Invalid user`, explicitly set the SSH user to `root` in
your command or SSH host configuration.

Authenticate Codex once inside the app:

```bash
codex login --with-api-key
```

When connecting through Codex desktop, its authentication dialog performs the
same persistent remote login. You normally do not need to run the command
manually.

Codex authentication and configuration are stored under `/data/codex` and
survive app updates.

## Connect from Codex desktop

Add a host to `~/.ssh/config` on the computer running Codex desktop:

```sshconfig
Host homeassistant-codex
  HostName homeassistant.local
  Port 2222
  User root
  IdentityFile ~/.ssh/id_ed25519_homeassistant
  IdentitiesOnly yes
```

Verify the connection first:

```bash
ssh homeassistant-codex
```

Then add `homeassistant-codex` under **Settings → Connections** in Codex
desktop and open `/workspace` as the remote project.

The project contains `/workspace/AGENTS.md`, which Codex reads automatically.
It explains that the selected project is a Home Assistant app container, lists
the mounted directories, recommends HA-MCP for live operations, and defines
basic safety and validation rules. You therefore do not need to repeat the
workspace layout at the beginning of every conversation.

## Workspace layout

| Path | Purpose |
| --- | --- |
| `/workspace` | Default Codex project directory |
| `/workspace/homeassistant` | Link to the Home Assistant configuration |
| `/homeassistant` | Canonical Home Assistant configuration path |
| `/config` | Compatibility link to `/homeassistant` |
| `/workspace/backup` | Home Assistant backups |
| `/workspace/share` | Home Assistant shared directory |
| `/data/codex` | Persistent Codex authentication and configuration |

## Verify HA-MCP

After changing `ha_mcp_url`, restart the app and run:

```bash
codex mcp list
```

The `home_assistant` server should appear. If HA-MCP rotates its private path,
update the app option and restart the app again.

## Security recommendations

- Never expose port `2222` directly to the public internet.
- Use a trusted LAN, WireGuard, Tailscale, or another VPN for remote access.
- Use a dedicated SSH key for this app.
- Create a current backup before broad configuration changes.
- Review diffs and validate the Home Assistant configuration before restarting.
- Require explicit confirmation for deletion, restoration, restart, and other
  disruptive operations.
- Rotate the HA-MCP private path if it appears in a screenshot or log.

## Updates

Home Assistant detects updates through the version in `config.yaml`. The
repository publishes a matching multi-architecture image for each release.
Codex state under `/data` is retained during normal updates.

A scheduled GitHub Actions workflow checks the stable `@openai/codex` npm
release nightly at approximately 03:00 Europe/Berlin (including daylight saving
time). Delayed runs still check for updates. Manual dispatch is always available. When a newer version
exists, it opens or updates a pull
request that changes the pinned CLI version, increments the Home Assistant app
patch version, and updates the changelog. The workflow then dispatches the app
linter and non-publishing `amd64` and `aarch64` builds for that branch. Images
are published after GitHub auto-merges the pull request into `main`.

Repository administrators must enable auto-merge and configure branch protection
for `main` with up-to-date branches and these required status checks:

- `Lint codex-cli`
- `Build codex-cli / Build codex-cli for amd64`
- `Build codex-cli / Build codex-cli for aarch64`

The updater refuses to enable auto-merge if these requirements are absent. It
only enables auto-merge for the GitHub Actions bot's same-repository
`automation/update-codex-cli` branch. It waits up to 30 minutes for the merge and
then explicitly dispatches the publishing Builder because merges using
`GITHUB_TOKEN` may not trigger push workflows. If a merge occurs after this wait
times out and no publishing run starts, manually dispatch Builder on `main`.

For custom model providers, this workflow updates the Codex client but does not
change the configured provider or model identifier. New models become usable
only after the custom provider offers them and the matching identifier is set
in `codex_model` or `codex_additional_models`.
