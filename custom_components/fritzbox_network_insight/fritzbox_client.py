"""Synchronous FRITZ!Box TR-064 adapter.

Blocking library calls must only be invoked from Home Assistant's executor.
"""
from __future__ import annotations

import logging
from typing import Any

from fritzconnection import FritzConnection
from fritzconnection.core.exceptions import (
    FritzAuthorizationError,
    FritzConnectionException,
    FritzSecurityError,
)
from fritzconnection.lib.fritzhosts import FritzHosts

from .device import normalize_host
from .device_cleanup import complete_host_list
from .router_monitoring import read_router_metrics


_LOGGER = logging.getLogger(__name__)


class FritzBoxAuthenticationError(Exception):
    """The FRITZ!Box rejected the supplied credentials."""


class FritzBoxConnectionError(Exception):
    """The FRITZ!Box could not be reached or queried."""


class FritzBoxClient:
    """Read the FRITZ!Box host list through the TR-064 host service."""

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        timeout: int = 10,
    ) -> None:
        self.host = host
        self.username = username
        self.password = password
        self.timeout = timeout
        self.router_metrics: dict[str, Any] = {}
        self.router_model: str | None = None
        self.last_host_scan_complete = False

    def get_hosts(self) -> list[dict[str, Any]]:
        """Connect and return normalized hosts."""
        self.last_host_scan_complete = False
        try:
            connection = FritzConnection(
                address=self.host,
                user=self.username,
                password=self.password,
                timeout=self.timeout,
            )
            fritz_hosts = FritzHosts(connection)
            before = self._host_count(fritz_hosts)
            raw_hosts = fritz_hosts.get_hosts_attributes()
            after = self._host_count(fritz_hosts) if before is not None else None
            model = getattr(connection, "modelname", None)
            if isinstance(model, str) and model.strip():
                self.router_model = model.strip()
            # Optional read-only monitoring; failures must not affect host scans.
            self.router_metrics = read_router_metrics(connection)
        except (FritzAuthorizationError, FritzSecurityError) as err:
            raise FritzBoxAuthenticationError from err
        except (FritzConnectionException, OSError, TimeoutError) as err:
            raise FritzBoxConnectionError from err

        unique: dict[str, dict[str, Any]] = {}
        for raw in raw_hosts:
            _LOGGER.debug("TR-064 raw host: router=%s row=%r", self.host, raw)
            host = normalize_host(raw)
            if host is not None:
                # MAC address is the stable identity; retain the first record.
                unique.setdefault(host["mac"], host)
        self.last_host_scan_complete = complete_host_list(before, after, len(raw_hosts), len(unique))
        if not self.last_host_scan_complete:
            _LOGGER.debug("Host scan not verified complete; automatic cleanup suspended")
        return sorted(unique.values(), key=lambda item: item["mac"])

    @staticmethod
    def _host_count(fritz_hosts):
        """A missing count never turns a normal host scan into a failed scan."""
        try:
            return fritz_hosts.host_numbers
        except Exception:
            _LOGGER.debug("TR-064 host count unavailable", exc_info=True)
            return None
