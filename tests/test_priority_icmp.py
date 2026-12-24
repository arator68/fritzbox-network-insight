"""Regression tests for independent, positive-only ICMP priority checks."""
import asyncio
import ast
import importlib
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

from test_icmp_discovery import ROOT, PACKAGE, module as icmp, policy, NETWORKS, MAC, OTHER, IP, HEADER

status = importlib.import_module(PACKAGE + ".device_status")
monitor = importlib.import_module(PACKAGE + ".priority_icmp")
NS = types.SimpleNamespace
STAMP = "2026-12-24T10:00:00+00:00"


def host(mac=MAC, ip=IP, active=False, **fields):
    return {"mac": mac, "ip_address": ip, "active": active, **fields}


class PriorityPolicyTests(unittest.TestCase):
    def test_default_and_invalid_interval(self):
        self.assertEqual(policy.icmp_priority_settings({}), (frozenset(), 5))
        self.assertEqual(policy.icmp_priority_settings(
            {"icmp_mode": "off", "icmp_priority_devices": [MAC, MAC, 1, None],
             "icmp_priority_interval": 2}), (frozenset({MAC}), 2))
        for bad in (0, -1, 1, 3, 300, None, True, {}):
            self.assertEqual(policy.icmp_priority_settings(
                {"icmp_priority_devices": [MAC], "icmp_priority_interval": bad}), (frozenset({MAC}), 5))

    def test_priority_probes_online_and_snmp_but_preserves_address_guards(self):
        rows = {MAC: host(active=True, status_source="snmp")}
        self.assertEqual(icmp.select_targets(rows, {MAC}, NETWORKS, {MAC: 1000}, 1002), [])
        self.assertEqual(icmp.select_targets(rows, {MAC}, NETWORKS, {MAC: 1000}, 1002,
                         priority=True), [(MAC, IP, "eth0")])
        for bad in ("192.168.2.1", "192.168.1.2", "192.168.1.255", None):
            self.assertEqual(icmp.select_targets({MAC: host(ip=bad)}, {MAC}, NETWORKS, {}, 1000,
                             priority=True), [])
        rows[OTHER] = host(mac=OTHER)
        self.assertEqual(icmp.select_targets(rows, {MAC}, NETWORKS, {}, 1000, priority=True), [])
        self.assertEqual(icmp.select_targets(rows, set(), NETWORKS, {}, 1000, priority=True), [])

    def test_priority_batch_bound_and_fairness(self):
        rows = {f"02:00:00:00:00:{i:02X}": host(f"02:00:00:00:00:{i:02X}",
                f"192.168.1.{i+10}", active=True) for i in range(12)}
        first = icmp.select_targets(rows, rows, NETWORKS, {}, 1000, priority=True)
        self.assertEqual(len(first), 8)
        second = icmp.select_targets(rows, rows, NETWORKS, {mac:1000 for mac,_,_ in first},
                                    1005, priority=True)
        self.assertEqual(len(second), 8)
        self.assertEqual(len({mac for mac,_,_ in first+second}), 12)


class PriorityProbeTests(unittest.IsolatedAsyncioTestCase):
    async def test_success_callback_does_not_wait_for_other_timeout(self):
        ha = types.ModuleType("homeassistant")
        components = types.ModuleType("homeassistant.components")
        components.network = NS(async_get_adapters=AsyncMock(return_value=[
            {"name":"eth0", "enabled":True, "ipv4":[{"address":"192.168.1.2","network_prefix":24}]}]))
        ha.components = components
        lib = types.ModuleType("icmplib")
        lib.SocketPermissionError = type("SocketPermissionError", (Exception,), {})
        release = asyncio.Event()
        called = asyncio.Event()
        seen = []
        async def ping(ip, **kwargs):
            if ip != IP:
                await release.wait()
            return NS(is_alive=ip == IP)
        lib.async_ping = AsyncMock(side_effect=ping)
        def publish(mac, response):
            seen.append((mac, response.ip))
            called.set()
        hass = NS(async_add_executor_job=AsyncMock(return_value=HEADER+f"{IP} 0x1 0x2 {MAC} * eth0\n"))
        rows = {MAC:host(active=True), OTHER:host(OTHER, "192.168.1.11")}
        with patch.dict(sys.modules, {"homeassistant":ha,"homeassistant.components":components,"icmplib":lib}):
            discovery = icmp.IcmpDiscovery()
            task = asyncio.create_task(discovery.async_discover(hass, rows, set(rows),
                priority=True, on_response=publish))
            try:
                await asyncio.wait_for(called.wait(), 1)
                self.assertFalse(task.done())
                self.assertEqual(seen, [(MAC, IP)])
            finally:
                release.set()
                results = await task
            self.assertEqual(set(results), {MAC})
            hass.async_add_executor_job.return_value = HEADER+f"{IP} 0x1 0x2 {OTHER} * eth0\n"
            self.assertEqual(await discovery.async_discover(hass, rows, {MAC},
                priority=True,on_response=publish), {})
            self.assertEqual(seen, [(MAC, IP)])


class PriorityMonitorTests(unittest.IsolatedAsyncioTestCase):
    async def test_opt_in_reconfigure_cancel_and_unload(self):
        tasks = []
        def create_task(hass, coro, name, **kwargs):
            task = asyncio.create_task(coro, name=name)
            tasks.append(task)
            return task
        entry = NS(options={}, async_create_background_task=create_task)
        entered = asyncio.Queue()
        cancelled = []
        async def probe(devices, interval):
            await entered.put((devices, interval))
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.append(interval)
        loop = monitor.PriorityIcmpMonitor(object(), entry, probe)
        self.addAsyncCleanup(loop.async_close)
        await loop.async_configure()
        self.assertEqual(tasks, [])
        entry.options = {"icmp_mode":"off", "icmp_priority_devices":[MAC], "icmp_priority_interval":2}
        await loop.async_configure()
        self.assertEqual(await asyncio.wait_for(entered.get(), 1), ({MAC}, 2))
        await loop.async_configure()
        self.assertEqual(len(tasks), 1)
        entry.options["icmp_priority_interval"] = 10
        await loop.async_configure()
        self.assertEqual(await asyncio.wait_for(entered.get(), 1), ({MAC}, 10))
        self.assertTrue(tasks[0].done())
        self.assertEqual(cancelled, [2])
        entry.options["icmp_priority_devices"] = []
        await loop.async_configure()
        self.assertTrue(tasks[1].done())
        self.assertEqual(cancelled, [2,10])
        entry.options["icmp_priority_devices"] = [MAC]
        await loop.async_configure()
        await asyncio.wait_for(entered.get(), 1)
        await loop.async_close()
        self.assertTrue(tasks[-1].done())
        await loop.async_configure()
        self.assertEqual(len(tasks), 3)

    async def test_non_overlapping_rounds_use_interval_and_recover_from_error(self):
        entry = NS(options={"icmp_priority_devices":[MAC], "icmp_priority_interval":5})
        calls = []
        async def probe(devices, interval):
            calls.append(interval)
            if len(calls) == 1:
                raise RuntimeError("simulated temporary error")
            entry.options["icmp_priority_devices"] = []
        loop = monitor.PriorityIcmpMonitor(object(), entry, probe)
        # No wall-clock wait: advance the simulated start and end times.
        with patch.object(monitor, "monotonic", side_effect=[1000,1001,1005,1006]), \
             patch.object(monitor.asyncio, "sleep", new_callable=AsyncMock) as sleep:
            await loop._run(policy.icmp_priority_settings(entry.options))
        self.assertEqual(calls, [5,5])
        self.assertEqual([call.args for call in sleep.await_args_list], [(4,), (4,)])


class StubCoordinator:
    @classmethod
    def __class_getitem__(cls, _item):
        return cls


class StubConfigFlow:
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()


def import_with_stubbed_dependencies(filename, *, real_dependencies, replacements):
    """Import the production module normally, substituting only unused dependencies.

    HA and protocol libraries are intentionally not installed by the unit-test
    workflow. Explicitly supply the collaborators exercised by these tests and
    stub import-only collaborators; no extracted or generated code is executed.
    """
    name = PACKAGE + "." + filename.removesuffix(".py") + "_priority_test"
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    tested = importlib.util.module_from_spec(spec)
    stubs = {}
    tree = ast.parse((ROOT / filename).read_text())
    for imported in (item for item in tree.body if isinstance(item, ast.ImportFrom)):
        package = importlib.util.resolve_name("." * imported.level + (imported.module or ""), PACKAGE) if imported.level else imported.module
        if package in real_dependencies:
            continue
        if not imported.level and not package.startswith(("homeassistant", "fritzconnection")):
            continue
        stub = stubs.setdefault(package, types.ModuleType(package))
        for symbol in imported.names:
            setattr(stub, symbol.name, replacements.get((package, symbol.name), Mock(name=symbol.name)))
    stubs.update({module_name: module for module_name, module in replacements.items()
                  if isinstance(module_name, str)})
    with patch.dict(sys.modules, stubs):
        spec.loader.exec_module(tested)
    return tested


def imported_coordinator():
    tested = import_with_stubbed_dependencies("coordinator.py",
        real_dependencies={PACKAGE+".icmp_policy",PACKAGE+".device_status",
                           PACKAGE+".priority_icmp",PACKAGE+".discovery.icmp"},
        replacements={("homeassistant.helpers.update_coordinator","DataUpdateCoordinator"):StubCoordinator})
    tested.monotonic=lambda: 1000
    return tested, tested.FritzBoxDataUpdateCoordinator.__new__(tested.FritzBoxDataUpdateCoordinator)


class PriorityPublicationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.module, self.c = imported_coordinator()
        c = self.c
        c.entry = NS(options={"icmp_mode":"off","icmp_priority_devices":[MAC],"icmp_priority_interval":5})
        c.data = {MAC:host(tr064_observed_monotonic=990),OTHER:host(OTHER,"192.168.1.11")}
        c._priority_scan_hosts = None
        c._priority_icmp_pending = False
        c._device_status = status.DeviceStatusResolver()
        c._apply_device_status(c.data)
        c.retired_macs = set()
        c.last_update_success = True
        c.async_update_listeners = Mock()
        c._topology_refresh = Mock()
        c.fdb_observations = {}
        c.hass = object()
        c._priority_icmp_discovery = NS(async_discover=AsyncMock())
        c._device_lifecycle_lock = asyncio.Lock()
        self.settings = policy.icmp_priority_settings(c.entry.options)
        self.reply = status.IcmpResponse(IP,STAMP,999)

    async def test_reply_updates_existing_host_without_waiting_for_host_scan(self):
        c = self.c
        async def probe(hass, rows, targets, *, priority, on_response):
            self.assertTrue(priority)
            self.assertEqual(targets, {MAC})
            self.assertFalse(rows is c.data)
            on_response(MAC, self.reply)
        c._priority_icmp_discovery.async_discover.side_effect = probe
        async with c._device_lifecycle_lock:
            await asyncio.wait_for(c._async_priority_icmp_cycle(*self.settings), 1)
        self.assertTrue(c.data[MAC]["status_active"])
        self.assertFalse(c.data[MAC]["active"])
        self.assertEqual(c.data[MAC]["status_source"], "icmp")
        self.assertTrue(c.data[MAC]["online_observations"]["icmp"]["neighbour_mac_verified"])
        self.assertFalse(c.data[OTHER]["status_active"])
        c.async_update_listeners.assert_called_once_with()
        c._topology_refresh.record.assert_called_once()
        self.assertTrue(c._priority_icmp_pending)
        # New normal host publication must retain evidence, even with general ICMP off.
        scanned = {MAC:host(tr064_observed_monotonic=998)}
        c._apply_device_status(scanned)
        self.assertTrue(scanned[MAC]["status_active"])

    async def test_no_response_is_not_offline_and_no_write_for_already_online(self):
        c = self.c
        c._publish_priority_icmp(MAC,self.reply,self.settings)
        c.async_update_listeners.reset_mock()
        c._topology_refresh.reset_mock()
        await c._async_priority_icmp_cycle(*self.settings)  # mock returns no response
        self.assertTrue(c.data[MAC]["status_active"])
        c._publish_priority_icmp(MAC,status.IcmpResponse(IP,STAMP,1000),self.settings)
        c.async_update_listeners.assert_not_called()
        c._topology_refresh.record.assert_not_called()
        # The existing positive-evidence lifetime still applies on normal scan.
        c._device_status.apply(c.data,{},1000+status.ICMP_RESPONSE_TTL,icmp_selected={MAC})
        self.assertFalse(c.data[MAC]["status_active"])
        self.assertEqual(c.data[MAC]["status_source"],"tr064")

    async def test_changed_selection_ip_duplicate_retired_and_newer_raw_reject(self):
        c = self.c
        cases = [
            lambda: setattr(c,"last_update_success",False),
            lambda: c.retired_macs.add(MAC),
            lambda: c.entry.options.update(icmp_priority_devices=[]),
            lambda: c.entry.options.update(icmp_priority_interval=2),
            lambda: c.data[MAC].update(ip_address="192.168.1.12"),
            lambda: c.data[OTHER].update(ip_address=IP),
            lambda: setattr(c,"_priority_scan_hosts",{MAC:host(ip="192.168.1.12")}),
            lambda: setattr(c,"_priority_scan_hosts",{}),
            lambda: setattr(c,"_priority_scan_hosts",{MAC:host(tr064_observed_monotonic=1000)}),
            lambda: c.data[MAC].update(_port_loss={"loss_monotonic":1000}),
            lambda: setattr(c,"_priority_scan_hosts",{MAC:host(),OTHER:host(OTHER)}),
        ]
        for change in cases:
            # Call setup with a fresh coordinator for each case.
            change()
            c._publish_priority_icmp(MAC,self.reply,self.settings)
            self.assertFalse(c.data[MAC]["status_active"])
            c.async_update_listeners.assert_not_called()
            # restore the original object referenced by the closures
            c.last_update_success=True
            c.retired_macs.clear()
            c.entry.options.update(icmp_priority_devices=[MAC],icmp_priority_interval=5)
            c.data[MAC]=host(status_active=False,tr064_observed_monotonic=990)
            c.data[OTHER]=host(OTHER,"192.168.1.11")
            c._priority_scan_hosts=None
        self.assertFalse(c._priority_icmp_pending)

    async def test_reply_during_cleanup_is_included_in_final_normal_publication(self):
        c = self.c
        c._priority_scan_hosts = {MAC:host(tr064_observed_monotonic=998)}
        c._apply_device_status(c._priority_scan_hosts)
        c._async_collect_data = AsyncMock(return_value=c._priority_scan_hosts)
        c._publish_connection_views = Mock()
        c._schedule_optional_refreshes = Mock()
        c.refresh_diagnostics = Mock()
        c._missing_devices = Mock()
        async def cleanup(coordinator, indexed):
            self.assertTrue(c._device_lifecycle_lock.locked())
            self.assertFalse(indexed[MAC]["status_active"])
            c._publish_priority_icmp(MAC,self.reply,self.settings)
            self.assertTrue(c.data[MAC]["status_active"])
        with patch.object(self.module,"async_cleanup_missing_devices",cleanup):
            result=await c._async_update_data()
        self.assertTrue(result[MAC]["status_active"])
        self.assertEqual(result[MAC]["status_source"],"icmp")
        self.assertFalse(result[MAC]["active"])
        self.assertFalse(c._priority_icmp_pending)
        c._publish_connection_views.assert_called_once_with(result)
        c.async_update_listeners.assert_called_once()

    async def test_newer_avm_offline_transition_still_supersedes_priority_evidence(self):
        c = self.c
        c.data[MAC].update(active=True)
        c._apply_device_status(c.data)
        c._publish_priority_icmp(MAC,self.reply,self.settings)
        c.data[MAC].update(active=False,tr064_observed_monotonic=1000)
        c._apply_device_status(c.data)
        self.assertFalse(c.data[MAC]["status_active"])
        self.assertEqual(c.data[MAC]["status_source"],"tr064")
        self.assertNotIn("icmp",c.data[MAC]["online_observations"])

    async def test_existing_online_evidence_does_not_trigger_extra_notification(self):
        c=self.c
        c.data[MAC].update(active=True,status_active=True,status_source="tr064")
        c._publish_priority_icmp(MAC,self.reply,self.settings)
        c.async_update_listeners.assert_not_called()
        c._apply_device_status(c.data)
        self.assertEqual(c.data[MAC]["status_source"],"icmp")


class PriorityFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        vol=types.ModuleType("voluptuous")
        vol.Schema=lambda x:x
        vol.Required=lambda key,**kwargs:key
        selector=NS(SelectSelector=lambda x:x,SelectSelectorConfig=lambda **kwargs:kwargs,
                    SelectSelectorMode=NS(LIST="list",DROPDOWN="dropdown"))
        config_entries=NS(ConfigFlow=StubConfigFlow,OptionsFlow=object)
        tested=import_with_stubbed_dependencies("config_flow.py",
            real_dependencies={PACKAGE+".icmp_policy",PACKAGE+".configuration_help"},
            replacements={"voluptuous":vol,("homeassistant","config_entries"):config_entries,
                ("homeassistant.helpers","selector"):selector,
                (PACKAGE+".const","DOMAIN"):"fritzbox_network_insight"})
        self.flow=tested.SnmpOptionsFlow()
        self.flow.config_entry=NS(options={"icmp_mode":"all","icmp_devices":[OTHER],"other":"keep"})
        self.flow._snmp_hosts=lambda:{MAC:host(name="Phone"),OTHER:host(OTHER,"192.168.1.11",name="NAS")}
        self.flow.async_show_form=Mock(side_effect=lambda **kwargs:kwargs)
        self.flow.async_create_entry=Mock(side_effect=lambda **kwargs:kwargs)

    async def test_priority_independent_of_general_mode_and_clearable(self):
        form=await self.flow.async_step_icmp()
        self.assertEqual(set(form["data_schema"]),{"mode","priority_devices","priority_interval"})
        self.assertEqual(form["data_schema"]["priority_interval"]["options"],["2","5","10","15"])
        result=await self.flow.async_step_icmp({"mode":"off","priority_devices":[MAC],"priority_interval":"2"})
        self.assertEqual(result["data"],{"icmp_mode":"off","icmp_devices":[OTHER],"other":"keep",
                                       "icmp_priority_devices":[MAC],"icmp_priority_interval":2})
        self.flow.config_entry.options=result["data"]
        result=await self.flow.async_step_icmp({"mode":"all","priority_devices":[],"priority_interval":"5"})
        self.assertEqual(result["data"]["icmp_priority_devices"],[])
        self.assertEqual(result["data"]["icmp_devices"],[OTHER])

    async def test_selected_mode_keeps_pending_priority_settings(self):
        form=await self.flow.async_step_icmp({"mode":"selected","priority_devices":[MAC],"priority_interval":"10"})
        self.assertEqual(form["step_id"],"icmp_devices")
        self.flow.async_create_entry.assert_not_called()
        result=await self.flow.async_step_icmp_devices({"devices":[OTHER]})
        self.assertEqual(result["data"]["icmp_devices"],[OTHER])
        self.assertEqual(result["data"]["icmp_priority_devices"],[MAC])
        self.assertEqual(result["data"]["icmp_priority_interval"],10)

    async def test_limit_and_invalid_interval_are_rejected(self):
        rows={f"02:00:00:00:00:{i:02X}":host() for i in range(9)}
        self.flow._snmp_hosts=lambda:rows
        form=await self.flow.async_step_icmp({"mode":"all","priority_devices":list(rows),"priority_interval":"1"})
        self.assertEqual(form["errors"],{"priority_devices":"icmp_priority_limit",
                                         "priority_interval":"icmp_priority_interval"})
        self.flow.async_create_entry.assert_not_called()
