"""Config flow for FRITZ!Box Network Insight."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers import selector
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .configuration_help import show_help_form
from .icmp_policy import (
    ICMP_MODES, icmp_configured_devices, icmp_mode, icmp_priority_settings,
    PRIORITY_INTERVALS, MAX_PRIORITY_DEVICES,
)
from .discovery.snmp import async_test_connection
from .discovery.snmp_guard import async_guarded_snmp, SnmpDeferred, SnmpTargetChanged
from .snmp_scheduler import Kind
from .wlan_details import fetch_wlan_devices
from .fritzbox_client import (
    FritzBoxAuthenticationError,
    FritzBoxClient,
    FritzBoxConnectionError,
)

_LOGGER = logging.getLogger(__name__)


def _validate_connection(
    host: str, username: str, password: str
) -> None:
    """Perform a real TR-064 host-list request to validate connectivity."""
    FritzBoxClient(host, username, password).get_hosts()


async def _async_validate(
    hass: HomeAssistant, data: dict[str, str]
) -> str | None:
    try:
        await hass.async_add_executor_job(
            _validate_connection,
            data[CONF_HOST],
            data[CONF_USERNAME],
            data[CONF_PASSWORD],
        )
    except FritzBoxAuthenticationError:
        return "invalid_auth"
    except FritzBoxConnectionError:
        return "cannot_connect"
    except Exception:  # Defensive boundary for library/parser failures.
        _LOGGER.exception("Unexpected error while validating FRITZ!Box")
        return "cannot_connect"
    return None


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure one FRITZ!Box connection."""

    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> config_entries.OptionsFlow:
        return SnmpOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            data = {
                CONF_HOST: host,
                CONF_USERNAME: user_input[CONF_USERNAME].strip(),
                CONF_PASSWORD: user_input[CONF_PASSWORD],
            }
            await self.async_set_unique_id(host.casefold())
            self._abort_if_unique_id_configured()

            error = await _async_validate(self.hass, data)
            if error is None:
                return self.async_create_entry(
                    title=host,
                    data=data,
                    options={"icmp_mode": "all"},
                )
            errors["base"] = error

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default="fritz.box"): str,
                vol.Required(CONF_USERNAME): str,
                vol.Required(CONF_PASSWORD): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
            }
        )
        return show_help_form(self,
            step_id="user",
            data_schema=schema,
            errors=errors,
        )


    async def async_step_reauth(self, entry_data: dict[str, Any]):
        """Start native Home Assistant reauthentication for the existing entry."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self._async_update_credentials(
            self._get_reauth_entry(), user_input, reauth=True
        )

    async def async_step_reconfigure(self, user_input=None):
        """Edit credentials without changing router identity or other options."""
        return await self._async_update_credentials(
            self._get_reconfigure_entry(), user_input, reauth=False
        )

    async def _async_update_credentials(self, entry, user_input, *, reauth):
        errors: dict[str, str] = {}
        if user_input is not None:
            updates = {
                CONF_USERNAME: user_input[CONF_USERNAME].strip(),
                CONF_PASSWORD: user_input[CONF_PASSWORD],
            }
            error = await _async_validate(self.hass, {**entry.data, **updates})
            if error is None:
                # Loaded entries have an update listener which owns reloads
                # after data changes. Failed setup/reauth may have no listener.
                # Preserve all unrelated entry data and options.
                if entry.update_listeners:
                    changed = any(entry.data.get(key) != value
                                  for key, value in updates.items())
                    result = self.async_update_and_abort(entry, data_updates=updates)
                    if not changed:
                        # No update notification is emitted for identical data.
                        self.hass.config_entries.async_schedule_reload(entry.entry_id)
                    return result
                return self.async_update_reload_and_abort(entry, data_updates=updates)
            errors["base"] = error

        schema = vol.Schema({
            vol.Required(CONF_USERNAME, default=entry.data.get(CONF_USERNAME, "")): str,
            vol.Required(CONF_PASSWORD): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            ),
        })
        return show_help_form(self,
            step_id="reauth_confirm" if reauth else "reconfigure",
            data_schema=schema,
            errors=errors,
        )


class SnmpOptionsFlow(config_entries.OptionsFlow):
    """Separate management screens for repeater and SNMP settings."""

    def _repeater_name(self, address):
        coordinator = self.hass.data.get(DOMAIN, {}).get(self.config_entry.entry_id)
        if coordinator is not None:
            for device in (coordinator.data or {}).values():
                if address in (device.get("ip"), device.get("ip_address"), device.get("ipv4_address")):
                    return device.get("name") or device.get("hostname") or address
        return address

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return await getattr(self, "async_step_" + user_input["section"])()
        return show_help_form(self,
            step_id="init",
            data_schema=vol.Schema({
                vol.Required("section"): selector.SelectSelector(selector.SelectSelectorConfig(
                    options=["repeaters", "snmp", "icmp", "port_status", "fritzbox"],
                    translation_key="options_section",
                    mode=selector.SelectSelectorMode.LIST,
                )),
            }),
        )

    async def async_step_icmp(self, user_input=None):
        """Configure independent priority targets alongside the existing general policy."""
        hosts = self._snmp_hosts()
        current, interval = icmp_priority_settings(self.config_entry.options)
        choices = sorted(set(hosts) | current)
        mode = icmp_mode(self.config_entry.options)
        devices = sorted(current)
        errors = {}
        if user_input is not None:
            mode = user_input["mode"]
            devices = sorted(set(user_input.get("priority_devices", devices)) & set(choices))
            requested_interval = str(user_input.get("priority_interval", interval))
            if len(devices) > MAX_PRIORITY_DEVICES:
                errors["priority_devices"] = "icmp_priority_limit"
            if requested_interval not in PRIORITY_INTERVALS:
                errors["priority_interval"] = "icmp_priority_interval"
            else:
                interval = int(requested_interval)
            if not errors and mode in ICMP_MODES:
                options = {**self.config_entry.options, "icmp_mode": mode,
                           "icmp_priority_devices": devices, "icmp_priority_interval": interval}
                if mode == "selected":
                    self._icmp_pending_options = options
                    return await self.async_step_icmp_devices()
                return self.async_create_entry(title="", data=options)
        return show_help_form(self,
            step_id="icmp",
            data_schema=vol.Schema({
                vol.Required("mode", default=mode):
                    selector.SelectSelector(selector.SelectSelectorConfig(
                        options=list(ICMP_MODES),
                        translation_key="icmp_mode",
                        mode=selector.SelectSelectorMode.LIST)),
                vol.Required("priority_devices", default=devices):
                    selector.SelectSelector(selector.SelectSelectorConfig(
                        options=[{"value": mac, "label": f"{hosts.get(mac, {}).get('name') or mac} ({mac})"}
                                 for mac in choices],
                        multiple=True, mode=selector.SelectSelectorMode.DROPDOWN)),
                vol.Required("priority_interval", default=str(interval)):
                    selector.SelectSelector(selector.SelectSelectorConfig(
                        options=list(PRIORITY_INTERVALS), translation_key="icmp_priority_interval",
                        mode=selector.SelectSelectorMode.DROPDOWN)),
            }), errors=errors,
        )

    async def async_step_icmp_devices(self, user_input=None):
        """Keep both selections independent; save the two-step form atomically."""
        hosts = self._snmp_hosts()
        current = icmp_configured_devices(self.config_entry.options)
        choices = sorted(set(hosts) | current)
        if user_input is not None:
            devices = sorted(set(user_input.get("devices", [])) & set(choices))
            pending = getattr(self, "_icmp_pending_options", self.config_entry.options)
            return self.async_create_entry(title="", data={
                **pending, "icmp_mode": "selected", "icmp_devices": devices,
            })
        return show_help_form(self,
            step_id="icmp_devices",
            data_schema=vol.Schema({
                vol.Required("devices", default=sorted(current)): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[{"value": mac, "label": f"{hosts.get(mac, {}).get('name') or mac} ({mac})"}
                                 for mac in choices],
                        multiple=True, mode=selector.SelectSelectorMode.DROPDOWN)),
            }),
        )

    async def async_step_port_status(self, user_input=None):
        """Opt in only single-homed wired endpoints for port-loss status."""
        hosts = self._snmp_hosts()
        current = self.config_entry.options.get("port_status_devices", [])
        current = current if isinstance(current, list) else []
        choices = sorted({mac for mac, host in hosts.items()
                          if str(host.get("interface_type") or "").lower() in {"ethernet", "lan"}
                          and host.get("device_type") not in {"switch", "router", "repeater", "access_point"}
                          and host.get("mesh_role") not in {"master", "slave"}} | set(current))
        if user_input is not None:
            devices = sorted(set(user_input.get("devices", [])) & set(choices))
            if devices == sorted(set(current)):
                return self.async_create_entry(title="", data=dict(self.config_entry.options))
            return self.async_create_entry(
                title="", data={**self.config_entry.options, "port_status_devices": devices})
        return show_help_form(self,
            step_id="port_status",
            data_schema=vol.Schema({
                vol.Required("devices", default=current): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[{"value": mac, "label": f"{hosts.get(mac, {}).get('name') or mac} ({mac})"}
                                 for mac in choices],
                        multiple=True, mode=selector.SelectSelectorMode.DROPDOWN)),
            }),
        )

    async def async_step_fritzbox(self, user_input=None):
        """Existing FRITZ!Box credentials remain managed per integration entry."""
        if user_input is not None:
            return await self.async_step_init()
        return show_help_form(self,
            step_id="fritzbox",
            data_schema=vol.Schema({vol.Required("back", default=True): bool}),
        )

    def _repeater_configs(self):
        """Read new options or migrate the existing single-repeater configuration."""
        configs = dict(self.config_entry.options.get("repeaters", {}))
        old = self.config_entry.options.get("repeater_wlan_diagnostics", {})
        if isinstance(old, dict) and old.get("host") and old["host"] not in configs:
            configs[old["host"]] = {
                "host": old["host"],
                "username": old.get("username", "dslf-config"),
                "password": old.get("password", ""),
                "enabled": True,
            }
        return configs

    def _discovered_repeaters(self):
        """Offer plausible Mesh repeaters without automatically trusting credentials.

        Mesh slaves may also be FRITZ!Boxes, so never enroll every slave.
        """
        coordinator = self.hass.data.get(DOMAIN, {}).get(self.config_entry.entry_id)
        candidates = {}
        if coordinator is None:
            return candidates
        for device in (coordinator.data or {}).values():
            name = str(device.get("name") or device.get("hostname") or "")
            kind = str(device.get("device_type") or "").lower()
            role = str(device.get("mesh_role") or "").lower()
            address = device.get("ip_address") or device.get("ipv4_address") or device.get("ip")
            if not address:
                continue
            if kind in ("repeater", "wifi_repeater", "wlan_repeater") or (
                role == "slave" and "repeater" in name.lower()
            ):
                candidates[address] = name or address
        return candidates

    async def async_step_repeater_discovery(self, user_input=None):
        configured = self._repeater_configs()
        candidates = {
            address: name for address, name in self._discovered_repeaters().items()
            if address not in configured
        }
        if not candidates:
            if user_input is not None:
                return await self.async_step_repeaters()
            return show_help_form(self,
                step_id="repeater_discovery",
                data_schema=vol.Schema({vol.Required("back", default=True): bool}),
                errors={"base": "no_repeaters_found"},
            )
        if user_input is not None:
            self._editing_repeater_host = None
            self._discovered_repeater_address = user_input["host"]
            return await self.async_step_repeater_edit()
        return show_help_form(self,
            step_id="repeater_discovery",
            data_schema=vol.Schema({
                vol.Required("host"): vol.In({
                    address: f"{name} ({address})" for address, name in sorted(candidates.items())
                }),
            }),
        )

    async def async_step_repeaters(self, user_input=None):
        configs = self._repeater_configs()
        actions = ["discover", "add"]
        if configs:
            actions.extend(["edit", "test"])
            if any(not config.get("enabled", True) for config in configs.values()):
                actions.append("enable")
            if any(config.get("enabled", True) for config in configs.values()):
                actions.append("disable")
            actions.append("remove")
        actions.append("back")
        if user_input is not None:
            action = user_input["action"]
            if action == "discover":
                return await self.async_step_repeater_discovery()
            if action == "add":
                self._editing_repeater_host = None
                self._discovered_repeater_address = None
                return await self.async_step_repeater_edit()
            if action == "back":
                return await self.async_step_init()
            if action in actions:
                self._repeater_action = action
                return await self.async_step_repeater_target()
        return show_help_form(self,
            step_id="repeaters",
            data_schema=vol.Schema({
                vol.Required("action"): selector.SelectSelector(selector.SelectSelectorConfig(
                    options=actions, translation_key="repeater_action",
                    mode=selector.SelectSelectorMode.LIST)),
            }),
        )

    async def async_step_repeater_target(self, user_input=None):
        configs = self._repeater_configs()
        action = getattr(self, "_repeater_action", None)
        if action not in {"edit", "test", "enable", "disable", "remove"}:
            return await self.async_step_repeaters()
        choices = []
        for host, config in sorted(configs.items()):
            enabled = config.get("enabled", True)
            if (action == "enable" and enabled) or (action == "disable" and not enabled):
                continue
            name = self._repeater_name(host)
            choices.append({"value": host, "label": f"{name} ({host})" if name != host else host})
        if not choices:
            return await self.async_step_repeaters()
        if user_input is not None and user_input["host"] in {item["value"] for item in choices}:
            host = user_input["host"]
            if action == "edit":
                self._discovered_repeater_address = None
                return await self.async_step_repeater_edit(host=host)
            if action == "test":
                return await self.async_step_repeater_test(host=host)
            if action in {"enable", "disable"}:
                configs[host] = {**configs[host], "enabled": action == "enable"}
            elif action == "remove":
                configs.pop(host)
            return self.async_create_entry(
                title="", data={
                    **self.config_entry.options,
                    "repeaters": configs,
                    "repeater_wlan_diagnostics": {},
                },
            )
        return show_help_form(self,
            step_id="repeater_target",
            data_schema=vol.Schema({
                vol.Required("host"): selector.SelectSelector(selector.SelectSelectorConfig(
                    options=choices, mode=selector.SelectSelectorMode.DROPDOWN)),
            }),
        )

    async def async_step_repeater_test(self, user_input=None, host=None):
        """Verify saved credentials by reading the repeater's WLAN client list."""
        if host is not None:
            self._testing_repeater_host = host
        host = getattr(self, "_testing_repeater_host", None)
        config = self._repeater_configs().get(host, {})
        schema = vol.Schema({vol.Required("back", default=True): bool})
        if user_input is not None:
            return await self.async_step_repeaters()
        if not all(config.get(k) for k in ("host", "username", "password")):
            return show_help_form(self,
                step_id="repeater_test_failed", data_schema=schema,
                errors={"base": "required"}, description_placeholders={"host": host or ""})
        try:
            clients = await self.hass.async_add_executor_job(
                fetch_wlan_devices, config["host"], config["username"],
                config["password"], 10,
            )
        except Exception:
            _LOGGER.warning("Repeater connection test failed for %s", host, exc_info=True)
            return show_help_form(self,
                step_id="repeater_test_failed", data_schema=schema,
                errors={"base": "cannot_connect"}, description_placeholders={"host": host or ""})
        return show_help_form(self,
            step_id="repeater_test", data_schema=schema,
            description_placeholders={"host": host, "count": str(len(clients))},
        )

    async def async_step_repeater_test_failed(self, user_input=None):
        return await self.async_step_repeater_test(user_input)

    async def async_step_repeater_edit(self, user_input=None, host=None):
        if host is not None:
            self._editing_repeater_host = host
        host = getattr(self, "_editing_repeater_host", None)
        configs = self._repeater_configs()
        current = configs.get(host, {}) if host else {}
        if user_input is not None:
            address = user_input["host"].strip()
            username = user_input["username"].strip()
            if not address or not username:
                return show_help_form(self,
                    step_id="repeater_edit",
                    data_schema=self._repeater_schema(current, host or getattr(self, "_discovered_repeater_address", None)),
                    errors={"base": "required"},
                )
            password = user_input.get("password") or current.get("password", "")
            if not password:
                return show_help_form(self,
                    step_id="repeater_edit",
                    data_schema=self._repeater_schema(current, host or getattr(self, "_discovered_repeater_address", None)),
                    errors={"base": "required"},
                )
            if host and host != address:
                configs.pop(host, None)
            self._discovered_repeater_address = None
            configs[address] = {
                "host": address,
                "username": username,
                "password": password,
                "enabled": user_input.get("enabled", True),
            }
            return self.async_create_entry(
                title="", data={
                    **self.config_entry.options,
                    "repeaters": configs,
                    "repeater_wlan_diagnostics": {},
                },
            )
        return show_help_form(self,
            step_id="repeater_edit",
            data_schema=self._repeater_schema(current, host or getattr(self, "_discovered_repeater_address", None)),
        )

    @staticmethod
    def _repeater_schema(current, host):
        return vol.Schema({
            vol.Required("host", default=host or ""): str,
            vol.Required("username", default=current.get("username", "dslf-config")): str,
            vol.Optional("password"): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            ),
            vol.Required("enabled", default=current.get("enabled", True)): bool,
        })

    def _snmp_hosts(self):
        coordinator = self.hass.data.get(DOMAIN, {}).get(self.config_entry.entry_id)
        return (coordinator.data or {}) if coordinator is not None else {}

    def _snmp_configs(self):
        return dict(self.config_entry.options.get("snmp_devices", {}))

    def _save_snmp(self, devices, resources=None):
        def normalized(configs):
            return {mac: {"enabled": True, **config} for mac, config in configs.items()}

        options = dict(self.config_entry.options)
        existing = options.get("resource_devices", {})
        requested = existing if resources is None else resources
        requested = {mac: True for mac in devices if requested.get(mac) is True}
        if normalized(devices) != normalized(self._snmp_configs()):
            options["snmp_devices"] = devices
        if requested != existing:
            options["resource_devices"] = requested
        return self.async_create_entry(title="", data=options)

    async def async_step_snmp(self, user_input=None):
        devices = self._snmp_configs()
        actions = ["add"]
        if devices:
            actions.extend(["edit", "test"])
            if any(not config.get("enabled", True) for config in devices.values()):
                actions.append("enable")
            if any(config.get("enabled", True) for config in devices.values()):
                actions.append("disable")
            actions.append("remove")
        actions.append("back")
        if user_input is not None:
            action = user_input["action"]
            if action == "back":
                return await self.async_step_init()
            if action == "add":
                self._editing_snmp_mac = None
                return await self.async_step_snmp_edit()
            if action in actions:
                self._snmp_action = action
                return await self.async_step_snmp_target()
        return show_help_form(self,
            step_id="snmp",
            data_schema=vol.Schema({
                vol.Required("action"): selector.SelectSelector(selector.SelectSelectorConfig(
                    options=actions, translation_key="snmp_action",
                    mode=selector.SelectSelectorMode.LIST)),
            }),
        )

    async def async_step_snmp_target(self, user_input=None):
        devices = self._snmp_configs()
        hosts = self._snmp_hosts()
        action = getattr(self, "_snmp_action", None)
        if action not in {"edit", "test", "enable", "disable", "remove"}:
            return await self.async_step_snmp()
        choices = []
        for mac, config in sorted(devices.items()):
            enabled = config.get("enabled", True)
            if (action == "enable" and enabled) or (action == "disable" and not enabled):
                continue
            name = hosts.get(mac, {}).get("name") or mac
            choices.append({"value": mac, "label": f"{name} ({mac})" if name != mac else mac})
        if not choices:
            return await self.async_step_snmp()
        if user_input is not None and user_input["mac"] in {item["value"] for item in choices}:
            mac = user_input["mac"]
            if action == "edit":
                self._editing_snmp_mac = mac
                return await self.async_step_snmp_edit()
            if action == "test":
                self._testing_snmp_mac = mac
                return await self.async_step_snmp_test()
            if action in {"enable", "disable"}:
                devices[mac] = {**devices[mac], "enabled": action == "enable"}
            elif action == "remove":
                devices.pop(mac)
            return self._save_snmp(devices)
        return show_help_form(self,
            step_id="snmp_target",
            data_schema=vol.Schema({
                vol.Required("mac"): selector.SelectSelector(selector.SelectSelectorConfig(
                    options=choices, mode=selector.SelectSelectorMode.DROPDOWN)),
            }),
        )

    async def async_step_snmp_edit(self, user_input=None):
        devices = self._snmp_configs()
        mac = getattr(self, "_editing_snmp_mac", None)
        current = devices.get(mac, {})
        resources = dict(self.config_entry.options.get("resource_devices", {}))
        choices = {
            key: f"{host.get('name') or key} ({key})"
            for key, host in sorted(self._snmp_hosts().items()) if key not in devices
        }
        if mac:
            choices = {mac: f"{self._snmp_hosts().get(mac, {}).get('name') or mac} ({mac})"}
        if not choices:
            return self.async_abort(reason="no_devices")
        errors = {}
        if user_input is not None:
            target = mac or user_input["mac"]
            username = user_input["snmp_username"].strip()
            auth = user_input.get("auth_password") or current.get("auth_password")
            priv = user_input.get("priv_password") or current.get("priv_password")
            if not all((username, auth, priv)):
                errors["base"] = "required"
            else:
                devices[target] = {
                    **current, "username": username,
                    "auth_protocol": user_input["auth_protocol"],
                    "priv_protocol": user_input["priv_protocol"],
                    "auth_password": auth, "priv_password": priv,
                    "enabled": user_input["enabled"],
                }
                if user_input.get("resource_monitoring", resources.get(target, False)):
                    resources[target] = True
                else:
                    resources.pop(target, None)
                return self._save_snmp(devices, resources)
        password = selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
        )
        fields = {}
        if not mac:
            fields[vol.Required("mac")] = vol.In(choices)
        fields.update({
            vol.Required("snmp_username", default=current.get("username", "")): str,
            vol.Required("auth_protocol", default=current.get("auth_protocol", "SHA-1")): vol.In(["SHA-1", "SHA256", "MD5"]),
            vol.Optional("auth_password"): password,
            vol.Required("priv_protocol", default=current.get("priv_protocol", "DES")): vol.In(["DES", "AES-128"]),
            vol.Optional("priv_password"): password,
            vol.Required("enabled", default=current.get("enabled", True)): bool,
            vol.Optional("resource_monitoring", default=resources.get(mac, False)): bool,
        })
        return show_help_form(self,
            step_id="snmp_edit", data_schema=vol.Schema(fields), errors=errors,
        )

    async def async_step_snmp_test(self, user_input=None):
        if user_input is not None:
            return await self.async_step_snmp()
        mac = self._testing_snmp_mac
        host = self._snmp_hosts().get(mac, {})
        config = self._snmp_configs().get(mac, {})
        coordinator = self.hass.data.get(DOMAIN, {}).get(self.config_entry.entry_id)
        try:
            result = await async_guarded_snmp(
                coordinator, mac, host, config, lambda: async_test_connection(host, config),
                timeout=12, kind=Kind.CONFIG_TEST)
        except SnmpDeferred:
            result = "busy"
        except SnmpTargetChanged:
            result = "target_changed"
        except TimeoutError:
            result = "timeout"
        except Exception:
            result = "protocol_error"
        return show_help_form(self,
            step_id="snmp_test" if result == "ok" else "snmp_test_failed",
            data_schema=vol.Schema({vol.Required("back", default=True): bool}),
            errors={} if result == "ok" else {"base": "snmp_" + result},
            description_placeholders={"device": str(host.get("name") or mac)},
        )

    async def async_step_snmp_test_failed(self, user_input=None):
        return await self.async_step_snmp_test(user_input)
