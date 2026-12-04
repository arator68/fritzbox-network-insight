"""Opt-in SNMPv3 sysInfo discovery for configured known MAC addresses."""
from __future__ import annotations

import asyncio
import ipaddress
import json
from collections.abc import Mapping
from typing import Any
from time import monotonic

from . import DiscoveryEvidence
from ..device_status import SnmpResponse
from .entity_mib import async_read_entity_identity
from .standard_identity import async_read_standard_identity
from .lldp import async_read_lldp
from .fdb import async_read_fdb
from .port_telemetry import async_read_if_names, async_read_port_telemetry
from .snmp_columns import COLUMN_STATS, JointColumns
from .switch_monitoring import async_monitor_session
from ..switch_monitoring_model import epoch_valid

SYS_DESCR = "1.3.6.1.2.1.1.1.0"
SYS_OBJECT_ID = "1.3.6.1.2.1.1.2.0"
SYS_NAME = "1.3.6.1.2.1.1.5.0"


class SnmpDiscoveryAdapter:
    """Read SNMPv3 system OIDs; never log or expose secrets."""

    name = "snmp"

    def __init__(self, devices: Mapping[str, Mapping[str, str]]) -> None:
        self._devices = devices
        self.results: dict[str, dict[str, str]] = {}
        self.responses: dict[str, SnmpResponse] = {}
        self.progress: dict[str, dict[str, str]] = {}
        self.monitoring_requested = False
        self.monitoring_snapshot = None
        self.scan_diagnostics = {}

    async def async_discover(
        self, host: Mapping[str, Any]
    ) -> DiscoveryEvidence | None:
        """Keep all PySNMP MIB loading away from Home Assistant's event loop."""
        return await asyncio.to_thread(self._discover_in_worker, dict(host))

    async def async_discover_topology(self, host: Mapping[str, Any]) -> DiscoveryEvidence | None:
        """Read only system authentication, FDB and IF-MIB for an affected switch."""
        return await asyncio.to_thread(
            lambda: asyncio.run(self._async_discover_worker(dict(host), topology_only=True))
        )

    def _discover_in_worker(
        self, host: Mapping[str, Any]
    ) -> DiscoveryEvidence | None:
        """Run PySNMP asyncio transport on a private worker event loop."""
        return asyncio.run(self._async_discover_worker(host))

    async def _async_discover_worker(
        self, host: Mapping[str, Any], *, topology_only: bool = False
    ) -> DiscoveryEvidence | None:
        mac = str(host.get("mac") or "").upper()
        stats = {"mode": "joint" if self.monitoring_requested and not topology_only
                 else "event" if topology_only else "topology",
                 "topology_getnext_fallbacks": 0, "monitoring_bulk_fallbacks": 0}
        started = monotonic()
        token = COLUMN_STATS.set(stats)
        try:
            return await self._async_discover_measured(host, topology_only=topology_only, stats=stats)
        finally:
            stats["worker_seconds"] = round(monotonic() - started, 3)
            self.scan_diagnostics[mac] = dict(stats)
            COLUMN_STATS.reset(token)

    async def _async_discover_measured(self, host, *, topology_only, stats):
        mac = str(host.get("mac") or "").upper()
        progress = {"phase": "validation"}
        self.progress[mac] = progress
        self.results.pop(mac, None)
        self.responses.pop(mac, None)
        settings = self._devices.get(mac)
        if not settings or not settings.get("enabled", True):
            progress["reason"] = "disabled"
            return None
        try:
            ip = ipaddress.ip_address(str(host.get("ip_address") or ""))
        except ValueError:
            progress["reason"] = "invalid_address"
            return None
        if not isinstance(ip, ipaddress.IPv4Address) or not ip.is_private:
            progress["reason"] = "invalid_address"
            return None
        try:
            progress["phase"] = "snmp_setup"
            # Import only when used: existing integrations still work without SNMP.
            from pysnmp.hlapi.v3arch.asyncio import (
                ContextData, ObjectIdentity, ObjectType, SnmpEngine,
                UdpTransportTarget, UsmUserData, get_cmd,
                usmDESPrivProtocol, usmHMACSHAAuthProtocol, usmHMACMD5AuthProtocol,
                usmHMAC192SHA256AuthProtocol, usmAesCfb128Protocol,
            )

            user = UsmUserData(
                settings["username"],
                settings["auth_password"],
                settings["priv_password"],
                authProtocol={"MD5": usmHMACMD5AuthProtocol, "SHA-1": usmHMACSHAAuthProtocol, "SHA256": usmHMAC192SHA256AuthProtocol}[settings.get("auth_protocol", "SHA-1")],
                privProtocol={"DES": usmDESPrivProtocol, "AES-128": usmAesCfb128Protocol}[settings.get("priv_protocol", "DES")],
            )
            target = await UdpTransportTarget.create(
                (str(ip), 161), timeout=2, retries=0
            )
            # Lazy MIB loading in get_cmd/walk_cmd is also on this worker.
            engine = SnmpEngine()
            joint = None
            monitor_task = None
            shared_names = None
            try:
                progress["phase"] = "system_oids"
                error_indication, error_status, _, var_binds = await asyncio.wait_for(
                    get_cmd(
                        engine, user, target, ContextData(),
                        ObjectType(ObjectIdentity(SYS_DESCR)),
                        ObjectType(ObjectIdentity(SYS_OBJECT_ID)),
                        ObjectType(ObjectIdentity(SYS_NAME)),
                    ),
                    timeout=4,
                )
                if error_indication or error_status:
                    progress["reason"] = "snmp_indication" if error_indication else "snmp_status"
                    if error_indication:
                        progress["error_type"] = type(error_indication).__name__
                    return None
                values = {str(oid): str(value) for oid, value in var_binds}
                if not values:
                    progress["reason"] = "empty_system_oids"
                    return None
                response = SnmpResponse.observed(str(ip))
                lldp_diagnostics: dict[str, Any] = {}
                progress["phase"] = "topology_walks" if topology_only else "discovery_walks"
                # One fresh ifName walk per authenticated discovery session.
                # Never reuse a previous scan or another switch's identities.
                if self.monitoring_requested and not topology_only:
                    joint = JointColumns()
                    ready = asyncio.Event()

                    async def monitor():
                        monitor_started = monotonic()
                        try:
                            snapshot = await asyncio.wait_for(
                                async_monitor_session(engine, user, target, joint=joint,
                                                      columns_ready=ready), timeout=10)
                            stats["monitoring_result"] = snapshot.get("result")
                            return snapshot
                        except TimeoutError:
                            stats["monitoring_result"] = "timeout"
                            return None
                        except Exception:
                            stats["monitoring_result"] = "failed"
                            return None
                        finally:
                            stats["monitoring_seconds"] = round(monotonic() - monitor_started, 3)
                            ready.set()

                    monitor_task = asyncio.create_task(monitor())
                    # The shared measurements must start after monitoring's
                    # initial uptime sample, within the same measurement epoch.
                    await ready.wait()
                topology_started = monotonic()
                bulk_reader = joint.read if joint is not None else None
                shared_names = asyncio.create_task(
                    async_read_if_names(engine, user, target, bulk_reader=bulk_reader))
                if topology_only:
                    fdb, ports = await asyncio.gather(
                        async_read_fdb(engine, user, target, shared_names=shared_names, bulk_reader=bulk_reader),
                        async_read_port_telemetry(engine, user, target, shared_names=shared_names, bulk_reader=bulk_reader),
                    )
                    neighbors, identity, standard_identity = [], {}, {}
                else:
                    neighbors, fdb, ports, identity, standard_identity = await asyncio.gather(
                        async_read_lldp(engine, user, target, lldp_diagnostics),
                        async_read_fdb(engine, user, target, shared_names=shared_names, bulk_reader=bulk_reader),
                        async_read_port_telemetry(engine, user, target, shared_names=shared_names, bulk_reader=bulk_reader),
                        async_read_entity_identity(engine, user, target),
                        async_read_standard_identity(engine, user, target),
                    )
                stats["topology_walk_seconds"] = round(monotonic() - topology_started, 3)
                if monitor_task is not None:
                    snapshot = await monitor_task
                    if (snapshot is not None and snapshot.get("result") == "ok"
                            and epoch_valid(snapshot)):
                        snapshot["shared_if_mib_columns"] = len(
                            joint.reused & joint.sample_times.keys())
                        self.monitoring_snapshot = snapshot
                    stats["monitoring_snapshot_valid"] = self.monitoring_snapshot is not None
            finally:
                for task in (monitor_task, shared_names):
                    if task is not None and not task.done():
                        task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
                if joint is not None:
                    await joint.close()
                    stats["shared_if_mib_columns"] = len(joint.reused & joint.sample_times.keys())
                    stats["shared_column_attempts"] = len(joint.read_results)
                    stats["shared_column_results"] = dict(joint.read_results)
                    stats["shared_column_read_seconds_sum"] = round(sum(joint.read_durations.values()), 3)
                engine.close_dispatcher()
            progress["phase"] = "encode_results"
            self.results[mac] = {
                **identity,
                **standard_identity,
                "sys_descr": values.get(SYS_DESCR, ""),
                "sys_object_id": values.get(SYS_OBJECT_ID, ""),
                "sys_name": values.get(SYS_NAME, ""),
                "lldp_status": str(lldp_diagnostics.get("status", "not_requested")),
                "lldp_neighbor_count": str(len(neighbors)),
                "lldp_diagnostics": json.dumps(lldp_diagnostics, ensure_ascii=False),
                "lldp_neighbors": json.dumps(neighbors, ensure_ascii=False),
                "fdb_status": fdb["status"],
                "fdb_diagnostics": json.dumps(fdb.get("diagnostics", {})),
                "fdb_source": fdb["source"],
                "fdb_raw_port_count": str(fdb["raw_port_count"]),
                "fdb_raw_status_count": str(fdb["raw_status_count"]),
                "fdb_status_summary": json.dumps(fdb.get("status_summary", {})),
                "fdb_entry_count": str(fdb["count"]),
                "fdb_truncated": str(fdb["truncated"]).lower(),
                "fdb_entries": json.dumps(fdb["entries"], ensure_ascii=False),
                "port_telemetry_status": ports["status"],
                "port_telemetry_reason": ports.get("reason", ""),
                "port_telemetry_columns": json.dumps(ports.get("columns", {})),
                "port_telemetry_count": str(len(ports["ports"])),
                "port_telemetry": json.dumps(ports["ports"], ensure_ascii=False),
            }
            if topology_only:
                self.results[mac] = {key: value for key, value in self.results[mac].items()
                                     if key.startswith(("fdb_", "port_telemetry"))}
            self.responses[mac] = response
            progress["phase"] = "complete"
            return DiscoveryEvidence(source="snmp_v3", protocol="snmp")
        except Exception as err:
            # No secrets or exception text may enter Home Assistant logs.
            progress["error_type"] = type(err).__name__
            progress["reason"] = "worker_exception"
            return None


async def async_test_connection(host, settings):
    """Read only sysDescr, without publishing discovery or topology data."""
    return await asyncio.to_thread(
        lambda: asyncio.run(_test_connection(host, settings))
    )


async def _test_connection(host, settings):
    engine = None
    try:
        ip = ipaddress.ip_address(str(host.get("ip_address") or ""))
        if not isinstance(ip, ipaddress.IPv4Address) or not ip.is_private:
            return "invalid_address"
        from pysnmp.hlapi.v3arch.asyncio import (
            ContextData, ObjectIdentity, ObjectType, SnmpEngine,
            UdpTransportTarget, UsmUserData, get_cmd,
            usmDESPrivProtocol, usmHMACSHAAuthProtocol, usmHMACMD5AuthProtocol,
            usmHMAC192SHA256AuthProtocol, usmAesCfb128Protocol,
        )
        user = UsmUserData(
            settings["username"], settings["auth_password"], settings["priv_password"],
            authProtocol={"MD5": usmHMACMD5AuthProtocol, "SHA-1": usmHMACSHAAuthProtocol, "SHA256": usmHMAC192SHA256AuthProtocol}[settings.get("auth_protocol", "SHA-1")],
            privProtocol={"DES": usmDESPrivProtocol, "AES-128": usmAesCfb128Protocol}[settings.get("priv_protocol", "DES")],
        )
        engine = SnmpEngine()
        target = await UdpTransportTarget.create((str(ip), 161), timeout=3, retries=1)
        indication, status, _, values = await asyncio.wait_for(
            get_cmd(engine, user, target, ContextData(), ObjectType(ObjectIdentity(SYS_DESCR))),
            timeout=10,
        )
        if indication:
            message = str(indication).lower()
            if "digest" in message or "authentication" in message:
                return "authentication"
            if "cipher" in message or "decrypt" in message:
                return "encryption"
            if "unknown" in message and "user" in message:
                return "unknown_user"
            if "timeout" in message or "no snmp response" in message:
                return "timeout"
            return "protocol_error"
        if status or not values:
            return "protocol_error"
        return "ok"
    except TimeoutError:
        return "timeout"
    except Exception:
        return "protocol_error"
    finally:
        if engine is not None:
            engine.close_dispatcher()
