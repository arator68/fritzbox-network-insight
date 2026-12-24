"""Synchronous FRITZ!Box TR-064 adapter.

Blocking library calls must only be invoked from Home Assistant's executor.
"""
from __future__ import annotations

import logging
from threading import Lock
from time import monotonic
from typing import Any

from fritzconnection import FritzConnection
from fritzconnection.core.exceptions import (
    FritzAuthorizationError,
    FritzConnectionException,
    FritzLookUpError,
    FritzSecurityError,
)
from fritzconnection.lib.fritzhosts import FritzHosts

from .device import normalize_host, normalize_mac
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
        self._connection = None
        self._host_scan_lock = Lock()
        self._metrics_connection = None
        self._metrics_lock = Lock()
        self.last_host_scan_phases: dict[str, Any] = {}

    def _discard_connection(self):
        connection, self._connection = self._connection, None
        if connection is not None:
            try:
                connection.session.close()
            except Exception as err:
                # The original failure must retain its error classification.
                _LOGGER.debug("Could not close TR-064 host session (%s)",
                              type(err).__name__)

    def get_hosts(self) -> list[dict[str, Any]]:
        """Reuse the per-router TR-064 client; never reuse an old host list."""
        # Executor cancellation does not stop a running synchronous request.
        # Serialize any subsequent scan on the same connection.
        with self._host_scan_lock:
            phases = {"connection_reused": self._connection is not None}
            def timed(name, operation):
                start = monotonic()
                try:
                    return operation()
                finally:
                    phases[name] = round(monotonic() - start, 3)

            try:
                if self._connection is None:
                    self._connection = timed("connection_setup_seconds", lambda: FritzConnection(
                        address=self.host, user=self.username,
                        password=self.password, timeout=self.timeout,
                    ))
                connection = self._connection
                raw_hosts = timed("host_list_seconds", lambda: FritzHosts(connection).get_hosts_attributes())
                model = getattr(connection, "modelname", None)
                if isinstance(model, str) and model.strip():
                    self.router_model = model.strip()
            except (FritzAuthorizationError, FritzSecurityError) as err:
                self._discard_connection()
                raise FritzBoxAuthenticationError from err
            except (FritzConnectionException, OSError, TimeoutError) as err:
                self._discard_connection()
                raise FritzBoxConnectionError from err
            except Exception:
                self._discard_connection()
                raise
            finally:
                self.last_host_scan_phases = phases

            unique: dict[str, dict[str, Any]] = {}
            for raw in raw_hosts:
                host = normalize_host(raw)
                if host is not None:
                    # MAC address is the stable identity; retain the first record.
                    unique.setdefault(host["mac"], host)
            return sorted(unique.values(), key=lambda item: item["mac"])

    def _discard_metrics_connection(self):
        connection, self._metrics_connection = self._metrics_connection, None
        if connection is not None:
            try:
                connection.session.close()
            except Exception as err:
                _LOGGER.debug("Could not close TR-064 metrics session (%s)",
                              type(err).__name__)

    def get_router_metrics(self) -> dict[str, Any]:
        """Read independent live metrics without taking the host-list lock.

        A dedicated persistent session avoids concurrent access to the host
        connection. Return observations only; publish on the HA event loop.
        """
        with self._metrics_lock:
            try:
                if self._metrics_connection is None:
                    self._metrics_connection = FritzConnection(
                        address=self.host, user=self.username,
                        password=self.password, timeout=self.timeout,
                    )
                result = read_router_metrics(self._metrics_connection)
                if not result:
                    # No valid observation: rebuild on the next regular poll.
                    self._discard_metrics_connection()
                return result
            except Exception:
                self._discard_metrics_connection()
                raise

    def verify_missing_hosts(self, macs, control_mac):
        """Check only missing MACs, with a known host as positive control.

        fritzconnection maps SOAP error 714 (NoSuchEntryInArray) to
        FritzLookUpError. All other errors are inconclusive, including
        FritzArgumentError, authorization and transport errors. Never use
        get_host_status(), which conflates argument and lookup errors.
        """
        candidates = tuple(mac for mac in macs if normalize_mac(mac) == mac and mac != control_mac)
        results = dict.fromkeys(candidates, "unverified")
        if not candidates or normalize_mac(control_mac) != control_mac or not control_mac:
            return results
        try:
            connection = FritzConnection(
                address=self.host, user=self.username, password=self.password,
                timeout=self.timeout,
            )
            fritz_hosts = FritzHosts(connection)

            def control_ok():
                response = fritz_hosts.get_specific_host_entry(control_mac)
                return isinstance(response, dict) and "NewActive" in response

            if not control_ok():
                return results
            for mac in candidates:
                try:
                    fritz_hosts.get_specific_host_entry(mac)
                except FritzLookUpError:
                    results[mac] = "absent"
                except Exception:
                    # Abort the batch on an inconclusive response. Even an
                    # earlier negative cannot be trusted without final control.
                    return dict.fromkeys(candidates, "unverified")
                else:
                    # A returned entry, including inactive, is not absence.
                    results[mac] = "present"
            if control_ok():
                return results
        except Exception:
            _LOGGER.debug("Could not verify missing TR-064 hosts", exc_info=True)
        return dict.fromkeys(candidates, "unverified")
