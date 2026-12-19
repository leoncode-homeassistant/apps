#!/usr/bin/with-contenv bashio
# shellcheck shell=bash
set -euo pipefail

if bashio::config.false 'ssh_enabled'; then
    if ! bashio::config.true 'remote_control_enabled'; then
        bashio::exit.nok 'Enable SSH or Remote Control.'
    fi
elif ! bashio::config.has_value 'authorized_keys'; then
    bashio::exit.nok 'At least one public SSH key is required.'
fi

install -d -m 0700 /data/ssh
install -d -m 0700 /data/codex
install -d -m 0755 /workspace

rm -f /data/ssh/authorized_keys
while IFS= read -r key; do
    printf '%s\n' "${key}" >> /data/ssh/authorized_keys
done <<< "$(bashio::config 'authorized_keys')"
chmod 0600 /data/ssh/authorized_keys

if [[ ! -e /root/.ssh ]]; then
    ln -s /data/ssh /root/.ssh
fi
if [[ ! -e /root/.codex ]]; then
    ln -s /data/codex /root/.codex
fi

ln -sfn /homeassistant /config
ln -sfn /homeassistant /workspace/homeassistant
ln -sfn /backup /workspace/backup
ln -sfn /share /workspace/share

password="$(head -c 48 /dev/urandom | base64 | tr -d '\n')"
printf 'root:%s\n' "${password}" | chpasswd
unset password

mcp_url="$(bashio::config 'ha_mcp_url')"
codex_provider="$(bashio::config 'codex_provider')"
codex_provider_name="$(bashio::config 'codex_provider_name')"
codex_base_url="$(bashio::config 'codex_base_url')"
codex_model="$(bashio::config 'codex_model')"
codex_approval_policy='default'
codex_sandbox_mode='default'
codex_web_search='default'
codex_model_verbosity='default'
codex_reasoning_summary='default'
codex_reasoning_effort='default'
for option in \
    codex_approval_policy \
    codex_sandbox_mode \
    codex_web_search \
    codex_model_verbosity \
    codex_reasoning_summary \
    codex_reasoning_effort; do
    if bashio::config.has_value "${option}"; then
        printf -v "${option}" '%s' "$(bashio::config "${option}")"
    fi
done
codex_plugins_enabled='true'
if bashio::config.has_value 'codex_plugins_enabled' \
    && ! bashio::config.true 'codex_plugins_enabled'; then
    codex_plugins_enabled='false'
fi
settings=( \
    "${mcp_url}" \
    "${codex_provider}" \
    "${codex_provider_name}" \
    "${codex_base_url}" \
    "${codex_model}" \
    "${codex_approval_policy}" \
    "${codex_sandbox_mode}" \
    "${codex_web_search}" \
    "${codex_model_verbosity}" \
    "${codex_reasoning_summary}" \
    "${codex_reasoning_effort}" \
    "${codex_plugins_enabled}" )
additional_models="$(bashio::addon.config | jq -c '.codex_additional_models // []')"
python3 /usr/local/bin/configure-codex.py "${settings[@]}" false "${additional_models}"
if bashio::config.true 'remote_control_enabled'; then
    install -d -m 0700 /data/remote
    python3 /usr/local/bin/configure-codex.py "${settings[@]}" true "${additional_models}"
fi

if bashio::config.false 'ssh_enabled'; then
    bashio::log.info 'SSH is disabled.'
elif bashio::config.has_value 'codex_api_key'; then
    codex_api_key="$(bashio::config 'codex_api_key')"
    printf '%s' "${codex_api_key}" | CODEX_HOME=/data/codex codex login --with-api-key
    unset codex_api_key
    bashio::log.info 'Codex authentication was updated from the app configuration.'
else
    bashio::log.info 'No API key is stored in the app configuration; authenticate through Codex desktop or the CLI.'
fi

tcp_forwarding='no'
if bashio::config.true 'allow_tcp_forwarding'; then
    tcp_forwarding='yes'
fi

sed "s/@ALLOW_TCP_FORWARDING@/${tcp_forwarding}/" \
    /etc/ssh/sshd_config.template > /etc/ssh/sshd_config
chmod 0600 /etc/ssh/sshd_config

bashio::log.info 'The Codex workspace is ready at /workspace.'
bashio::log.info "Codex runtime defaults: approvals=${codex_approval_policy}, sandbox=${codex_sandbox_mode}, web search=${codex_web_search}."
if [[ "${codex_provider}" == 'custom' ]]; then
    bashio::log.info "Codex model provider: ${codex_provider_name} (${codex_base_url}); app setting codex_model: ${codex_model}."
else
    bashio::log.info "Codex model provider: OpenAI; model: ${codex_model}."
fi
if [[ -n "${mcp_url}" ]]; then
    bashio::log.info 'HA-MCP is enabled in the Codex configuration.'
else
    bashio::log.warning 'HA-MCP is not configured yet.'
fi
