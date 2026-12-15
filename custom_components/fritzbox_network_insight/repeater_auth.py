"""Stop background repeater polling after rejected credentials.

Only host addresses are persisted. Credentials stay in the config entry;
the update listener compares settings in memory before reloading the entry.
"""
from __future__ import annotations

import asyncio
from hashlib import sha256
from inspect import signature

from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store

from .const import DOMAIN


def _active_credentials(options):
    """Index enabled repeater credentials by endpoint, including legacy options."""
    configs = list(options.get("repeaters", {}).values())
    legacy = options.get("repeater_wlan_diagnostics", {})
    if isinstance(legacy, dict) and legacy.get("target_mac"):
        configs.append(legacy)
    active = {}
    for config in configs:
        if not isinstance(config, dict) or not config.get("enabled", True):
            continue
        if not all(config.get(key) for key in ("host", "username", "password")):
            continue
        active.setdefault(config["host"], set()).add(
            (config["username"], config["password"]))
    return active


class RepeaterAuthGuard:
    """Entry-scoped, persistent authentication suspension and repair issues."""

    def __init__(self, hass, entry_id):
        self.hass = hass
        self.entry_id = entry_id
        self._store = Store(hass, 1, f"{DOMAIN}.repeater_auth.{entry_id}")
        self._blocked = set()
        self._active = None
        self._lock = asyncio.Lock()

    def _issue_id(self, host):
        return f"{self.entry_id}_repeater_auth_{sha256(host.encode()).hexdigest()}"

    def _create_issue(self, host):
        # Newer HA versions can surface repairs directly on the config entry.
        # Keep the global repair working on versions without that argument.
        entry_link = ({"config_entry_id": self.entry_id}
                      if "config_entry_id" in signature(ir.async_create_issue).parameters
                      else {})
        ir.async_create_issue(
            self.hass, DOMAIN, self._issue_id(host),
            is_fixable=False, is_persistent=True,
            severity=ir.IssueSeverity.ERROR,
            translation_key="repeater_authentication_failed",
            translation_placeholders={"host": host},
            **entry_link,
        )

    def _delete_issue(self, host):
        ir.async_delete_issue(self.hass, DOMAIN, self._issue_id(host))

    async def _async_save(self):
        await self._store.async_save({"blocked_hosts": sorted(self._blocked)})

    async def _async_sync(self, options):
        active = _active_credentials(options)
        initial = self._active is None
        if initial:
            saved = await self._store.async_load() or {}
            self._blocked = set(saved.get("blocked_hosts", []))
        clear = {
            host for host in self._blocked
            if host not in active or (
                not initial and self._active.get(host) != active.get(host)
            )
        }
        self._active = active
        self._blocked.difference_update(clear)
        for host in clear:
            self._delete_issue(host)
        if initial:
            for host in self._blocked:
                self._create_issue(host)
        if clear:
            await self._async_save()

    async def async_sync(self, options):
        """Keep suspension across reloads; clear only changed/removed settings."""
        async with self._lock:
            await self._async_sync(options)

    def blocked(self, settings):
        return settings.get("host") in self._blocked

    async def async_block(self, settings, options):
        """Suspend the endpoint unless the rejected settings are now obsolete."""
        async with self._lock:
            await self._async_sync(options)
            host = settings["host"]
            credentials = (settings["username"], settings["password"])
            if credentials not in self._active.get(host, set()) or host in self._blocked:
                return
            self._blocked.add(host)
            self._create_issue(host)
            await self._async_save()
