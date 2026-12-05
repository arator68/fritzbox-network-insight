import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock
from datetime import datetime, timezone
import importlib
from test_snmp_scheduler import s as scheduler, PKG as SCHEDULER_PKG

dispatch = importlib.import_module(SCHEDULER_PKG + ".snmp_dispatch")
RefreshDiagnostics = importlib.import_module(SCHEDULER_PKG + ".refresh_diagnostics").RefreshDiagnostics

def attach_dispatch(test, coordinator):
    coordinator.snmp_dispatch = dispatch.SnmpDispatch(scheduler.EndpointOwners(),
        clock=lambda: 1000, guard=coordinator._snmp_scan_lock)
    test.addAsyncCleanup(coordinator.snmp_dispatch.close)

def dispatch_namespace(ns):
    ns.update(Job=scheduler.Job, Kind=scheduler.Kind, Status=scheduler.Status,
              async_drained_read=dispatch.async_drained_read, datetime=datetime, timezone=timezone)
    return ns

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"

def extract(path, name, parent):
    tree = ast.parse((ROOT / path).read_text())
    setup = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == parent)
    return next(n for n in setup.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)

class RuntimeTests(unittest.TestCase):
    def test_snmp_change_does_not_reload_but_repeater_change_does(self):
        listener = extract("__init__.py", "options_updated", "async_setup_entry")
        wrapper = ast.parse("def factory(previous_options, previous_data, coordinator):\n    pass\n")
        wrapper.body[0].body = [listener, ast.Return(value=ast.Name(id="options_updated", ctx=ast.Load()))]
        ns = {"HomeAssistant": object, "ConfigEntry": object}
        exec(compile(ast.fix_missing_locations(wrapper), "<listener>", "exec"), ns)
        coordinator = SimpleNamespace(_snmp_last_attempt=123)
        reload = AsyncMock()
        schedule = Mock()
        hass = SimpleNamespace(config_entries=SimpleNamespace(async_reload=reload, async_schedule_reload=schedule))
        callback = ns["factory"]({"snmp_devices":{"mac":{"enabled":True}}}, {"host":"router.example"}, coordinator)
        entry = SimpleNamespace(entry_id="entry", data={"host":"router.example"}, options={"snmp_devices":{"mac":{"enabled":False}}})
        asyncio.run(callback(hass, entry))
        reload.assert_not_awaited()
        self.assertEqual(coordinator._snmp_last_attempt, 0)
        entry.options = {**entry.options, "icmp_devices":["AA:BB:CC:DD:EE:FF"]}
        asyncio.run(callback(hass, entry))
        reload.assert_not_awaited()
        entry.options = {**entry.options, "repeaters":{"host":{}}}
        asyncio.run(callback(hass, entry))
        reload.assert_awaited_once_with("entry")
        schedule.assert_not_called()

    def test_manual_runner_reads_current_options(self):
        runner = extract("button.py", "runner", "async_setup_entry")
        coordinator = object()
        ns = {"ManualDiscoveryRunner":lambda adapters, **kwargs: SimpleNamespace(adapters=adapters, **kwargs),
              "SsdpDiscoveryAdapter":lambda: None, "SnmpDiscoveryAdapter":lambda settings: settings,
              "coordinator": coordinator,
              "entry":SimpleNamespace(options={"snmp_devices":{"mac":{"enabled":True}}})}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[runner], type_ignores=[])), "<runner>", "exec"), ns)
        first = ns["runner"]()
        self.assertTrue(first.adapters[1]["mac"]["enabled"])
        self.assertIs(first.snmp_coordinator, coordinator)
        self.assertIs(first.snmp_devices, first.adapters[1])
        ns["entry"].options = {"snmp_devices":{"mac":{"enabled":False}}}
        second = ns["runner"]()
        self.assertFalse(second.adapters[1]["mac"]["enabled"])
        self.assertTrue(first.snmp_devices["mac"]["enabled"])


class AutomaticIdentityTests(unittest.IsolatedAsyncioTestCase):
    async def test_automatic_identity_and_lldp_reach_shared_recorder_without_fdb(self):
        from unittest.mock import Mock
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "FritzBoxDataUpdateCoordinator")
        fn = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef)
                  and n.name == "_async_refresh_snmp_topology")
        mac = "AA:BB:CC:DD:EE:FF"
        details = {"sys_descr": "Vendor controller Firmware Ver.1.08", "fdb_status": "unavailable"}
        response = object()
        adapter = SimpleNamespace(async_discover=AsyncMock(return_value=object()), results={mac: details}, responses={mac: response})
        import json
        from datetime import datetime, timezone
        import logging
        from typing import Any
        ns = {"asyncio": asyncio, "json": json, "datetime": datetime,
              "timezone": timezone, "Any": Any, "monotonic": lambda: 1000,
              "SnmpDiscoveryAdapter": lambda configured: adapter,
              "_LOGGER": logging.getLogger(__name__),
              "collect_fdb_activity": Mock(),
              "async_log_fdb_cycle": AsyncMock()}
        apply = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef)
                     and n.name == "_async_apply_automatic_snmp")
        dispatch_namespace(ns)
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn, apply], type_ignores=[])),
                     "<automatic identity>", "exec"), ns)
        c = SimpleNamespace(
            entry=SimpleNamespace(options={"snmp_devices": {mac: {"enabled": True}}}),
            _snmp_last_attempt=0, _snmp_scan_lock=asyncio.Lock(),
            refresh_diagnostics=RefreshDiagnostics(), data={}, discovery_results={},
            _record_snmp_identity=Mock(return_value=True),
            _device_status=SimpleNamespace(record_snmp=Mock()),
            _port_status_monitor=SimpleNamespace(record_snapshot=Mock()),
            _topology_refresh=SimpleNamespace(note_attempt=Mock(), resolve_switch=Mock()),
            _async_save_identifications=AsyncMock(),
            async_save_discovery_summary=AsyncMock(),
            async_record_manual_discovery=AsyncMock(return_value=False),
            fdb_observations={mac: [{"existing": "observation"}]})
        c._async_apply_automatic_snmp = ns["_async_apply_automatic_snmp"].__get__(c)
        attach_dispatch(self, c)
        hosts = {mac: {"mac": mac, "ip_address": "192.168.1.2"}}
        await ns["_async_refresh_snmp_topology"](c, hosts)
        c._device_status.record_snmp.assert_called_once_with(mac, response)
        c.async_record_manual_discovery.assert_awaited_once_with(
            mac, status="responded", requested=1, checked=1,
            protocols=("snmp",), details=details, publish=False,
            scan_hosts=hosts)
        c._topology_refresh.resolve_switch.assert_not_called()
        self.assertEqual(c.fdb_observations[mac], [{"existing": "observation"}])
        ns["collect_fdb_activity"].assert_called_once_with(
            [], mac, hosts[mac], adapter, "periodic", "not_accepted", details,
            reason="unavailable", worker_completed=True)
        ns["async_log_fdb_cycle"].assert_awaited_once_with(c, [])



    async def test_parallel_reads_are_bounded_and_application_is_serial(self):
        from typing import Any
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "FritzBoxDataUpdateCoordinator")
        fn = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef)
                  and n.name == "_async_refresh_snmp_topology")
        macs = [f"02:00:00:00:00:{i:02X}" for i in range(1, 5)]
        active = 0
        peak = 0
        adapters = []
        applied = []

        async def read(host):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            try:
                await asyncio.sleep(0)
                if host["mac"] == macs[1]:
                    raise OSError("test failure")
                return host["mac"]
            finally:
                active -= 1

        def factory(configured):
            adapter = SimpleNamespace(async_discover=read)
            adapters.append(adapter)
            return adapter

        async def apply(mac, host, adapter, evidence, error, hosts, *, activity_rows):
            activity_rows.append(mac)
            self.assertEqual(active, 0)
            self.assertEqual(mac, host["mac"])
            self.assertIs(adapter, adapters[len(applied)])
            if mac == macs[1]:
                self.assertIsInstance(error, OSError)
                self.assertIsNone(evidence)
            else:
                self.assertIsNone(error)
                self.assertEqual(evidence, mac)
            applied.append(mac)

        ns = {"Any": Any, "asyncio": asyncio, "monotonic": lambda: 1000,
              "SnmpDiscoveryAdapter": factory, "async_log_fdb_cycle": AsyncMock()}
        dispatch_namespace(ns)
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])),
                     "<parallel automatic discovery>", "exec"), ns)
        c = SimpleNamespace(
            entry=SimpleNamespace(options={"snmp_devices": {mac: {"enabled": True} for mac in macs}}),
            _snmp_last_attempt=0, _snmp_scan_lock=asyncio.Lock(),
            refresh_diagnostics=RefreshDiagnostics(),
            _topology_refresh=SimpleNamespace(note_attempt=Mock()),
            _async_apply_automatic_snmp=apply, discovery_results={})
        attach_dispatch(self, c)
        hosts = {mac: {"mac": mac, "ip_address": f"192.168.1.{i+10}"} for i, mac in enumerate(macs)}
        await ns["_async_refresh_snmp_topology"](c, hosts)
        self.assertEqual(peak, 2)
        self.assertEqual(applied, macs)
        self.assertEqual(len(adapters), 4)
        ns["async_log_fdb_cycle"].assert_awaited_once_with(c, macs)
        self.assertFalse(c._snmp_scan_lock.locked())


    async def test_detached_snmp_discards_changed_address_and_new_manual_result(self):
        from datetime import datetime, timezone
        from typing import Any
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "FritzBoxDataUpdateCoordinator")
        fn = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef)
                  and n.name == "_async_refresh_snmp_topology")
        macs = [f"02:00:00:00:00:{i:02X}" for i in range(1, 5)]
        hosts = {mac: {"mac": mac, "ip_address": f"192.168.1.{i+10}"}
                 for i, mac in enumerate(macs)}
        current = {mac: dict(row) for mac, row in hosts.items()}
        records = {}
        applied = AsyncMock()
        async def read(host):
            # The main lifecycle lock must be free during network I/O.
            self.assertFalse(c._device_lifecycle_lock.locked())
            async with c._device_lifecycle_lock:
                if host["mac"] == macs[0]:
                    current[macs[0]]["ip_address"] = "192.168.1.99"
                if host["mac"] == macs[1]:
                    records[macs[1]] = {"last_run": "new-manual-result"}
                if host["mac"] == macs[2]:
                    current.pop(macs[2])
            return object()
        ns = {"Any": Any, "asyncio": asyncio, "monotonic": lambda: 1000,
              "datetime": datetime, "timezone": timezone,
              "SnmpDiscoveryAdapter": lambda configured: SimpleNamespace(async_discover=read),
              "collect_fdb_activity": Mock(), "async_log_fdb_cycle": AsyncMock()}
        dispatch_namespace(ns)
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])),
                     "<detached discovery>", "exec"), ns)
        c = SimpleNamespace(
            entry=SimpleNamespace(options={"snmp_devices": {mac: {"enabled": True} for mac in macs}}),
            _snmp_last_attempt=0, _snmp_scan_lock=asyncio.Lock(),
            _device_lifecycle_lock=asyncio.Lock(), last_update_success=True,
            data=current, discovery_results=records, fdb_observations={}, refresh_diagnostics=RefreshDiagnostics(),
            _topology_refresh=SimpleNamespace(note_attempt=Mock()),
            _async_apply_automatic_snmp=applied)
        attach_dispatch(self, c)
        await ns["_async_refresh_snmp_topology"](c, hosts, detached=True)
        applied.assert_awaited_once()
        self.assertEqual(applied.await_args.args[0], macs[3])
        self.assertEqual(applied.await_args.kwargs["observed_monotonic"], 1000)
        self.assertFalse(c._snmp_scan_lock.locked())

    async def test_host_cycle_can_read_while_periodic_application_waits_for_lifecycle(self):
        from typing import Any
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "FritzBoxDataUpdateCoordinator")
        fn = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef)
                  and n.name == "_async_refresh_snmp_topology")
        mac = "02:00:00:00:00:01"
        ip = "192.168.1.2"
        hosts = {mac: {"mac": mac, "ip_address": ip}}
        entered, release = asyncio.Event(), asyncio.Event()

        async def read(host):
            self.assertTrue(c._snmp_scan_lock.locked())
            entered.set()
            await release.wait()
            return object()

        applied = AsyncMock()
        ns = dispatch_namespace({"Any": Any, "asyncio": asyncio, "monotonic": lambda: 1000,
              "SnmpDiscoveryAdapter": lambda configured: SimpleNamespace(async_discover=read),
              "collect_fdb_activity": Mock(), "async_log_fdb_cycle": AsyncMock()})
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])),
                     "<lifecycle lock order>", "exec"), ns)
        c = SimpleNamespace(
            entry=SimpleNamespace(options={"snmp_devices": {mac: {"enabled": True}}}),
            _snmp_last_attempt=0, _snmp_scan_lock=asyncio.Lock(),
            _device_lifecycle_lock=asyncio.Lock(), last_update_success=True,
            data=hosts, discovery_results={}, fdb_observations={}, refresh_diagnostics=RefreshDiagnostics(),
            _topology_refresh=SimpleNamespace(note_attempt=Mock()),
            _async_apply_automatic_snmp=applied)
        attach_dispatch(self, c)
        periodic = asyncio.create_task(ns["_async_refresh_snmp_topology"](c, hosts, detached=True))
        try:
            await asyncio.wait_for(entered.wait(), 1)
            async with c._device_lifecycle_lock:
                # The host cycle needs another read while it owns lifecycle.
                live = AsyncMock(return_value="live")
                request = asyncio.create_task(c.snmp_dispatch.submit(scheduler.Job(
                    "live", scheduler.Kind.LIVE_PORT, (ip,), 1000, 6, live, lambda: True)))
                await asyncio.sleep(0)
                release.set()
                result = await asyncio.wait_for(request, 1)
                self.assertEqual(result.value, "live")
                applied.assert_not_awaited()
            await asyncio.wait_for(periodic, 1)
        finally:
            release.set()
            if not periodic.done():
                periodic.cancel()
                await asyncio.gather(periodic, return_exceptions=True)
        applied.assert_awaited_once()
        self.assertFalse(c._snmp_scan_lock.locked())

    async def test_optional_tasks_are_not_duplicated_or_awaited_by_scheduler(self):
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "FritzBoxDataUpdateCoordinator")
        fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef)
                  and n.name == "_schedule_optional_refreshes")
        ns = {"monotonic": lambda: 1000, "DOMAIN": "test"}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])),
                     "<optional schedule>", "exec"), ns)
        created = []
        async def worker(*args):
            pass
        def create(hass, coro, name, **kwargs):
            coro.close()
            created.append(name)
            return SimpleNamespace(done=lambda: False)
        c = SimpleNamespace(entry=SimpleNamespace(options={}, async_create_background_task=create),
            hass=None, _optional_tasks={}, _wlan_last_attempt=0, _tplink_last_attempt=None,
            _repeater_diag_last_attempt=0, _repeater_raw_last_attempt=0,
            _snmp_last_attempt=0, _snmp_scan_lock=asyncio.Lock(),
            _async_optional_wlan=worker, _async_optional_repeaters=worker,
            _async_optional_tplink=worker, _async_optional_snmp=worker, _async_run_optional=worker)
        ns["_schedule_optional_refreshes"](c, {})
        ns["_schedule_optional_refreshes"](c, {})
        self.assertEqual(created, ["test_optional_wlan", "test_optional_tplink"])


class TopologyPriorityTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name == "FritzBoxDataUpdateCoordinator")
        fn = next(node for node in cls.body if isinstance(node, ast.FunctionDef)
                  and node.name == "snmp_topology_pending")
        self.now = 1000
        ns = {"monotonic": lambda: self.now}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<priority>", "exec"), ns)
        self.mac = "00:11:22:33:44:55"
        self.hosts = {self.mac: {"ip_address": "192.168.1.2"}}
        self.c = SimpleNamespace(
            last_update_success=True, data=self.hosts,
            entry=SimpleNamespace(options={"snmp_devices": {self.mac: {"enabled": True}}}),
            _snmp_last_attempt=900, _optional_tasks={},
            _topology_refresh=SimpleNamespace(due_switches=Mock(return_value=[])))
        self.pending = ns[fn.name].__get__(self.c)

    def test_periodic_event_and_pending_task_reserve_slot(self):
        self.assertFalse(self.pending())
        self.c._snmp_last_attempt = 700
        self.assertTrue(self.pending())
        self.c._snmp_last_attempt = 0
        self.assertTrue(self.pending())
        self.c._snmp_last_attempt = 900
        self.c._optional_tasks["snmp_topology"] = SimpleNamespace(done=lambda: False)
        self.assertTrue(self.pending())
        self.c._optional_tasks["snmp_topology"] = SimpleNamespace(done=lambda: True)
        self.assertFalse(self.pending())
        self.c._topology_refresh.due_switches.return_value = [self.mac]
        self.assertTrue(self.pending())

    def test_no_reservation_for_invalid_or_disabled_targets(self):
        self.c._snmp_last_attempt = 0
        self.c.last_update_success = False
        self.assertFalse(self.pending())
        self.c.last_update_success = True
        self.c.entry.options["snmp_devices"][self.mac]["enabled"] = False
        self.assertFalse(self.pending())
        self.c.entry.options["snmp_devices"][self.mac]["enabled"] = True
        self.hosts["other"] = {"ip_address": "192.168.1.2"}
        self.assertFalse(self.pending())
        self.hosts.pop("other")
        self.hosts[self.mac].pop("ip_address")
        self.assertFalse(self.pending())
        self.hosts.clear()
        self.assertFalse(self.pending())


class EventSwitchRefreshTests(unittest.IsolatedAsyncioTestCase):
    async def test_targeted_refresh_updates_fdb_without_replacing_identity_or_global_timer(self):
        import json
        import logging
        from datetime import datetime, timezone
        from unittest.mock import Mock
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "FritzBoxDataUpdateCoordinator")
        fn = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef)
                  and n.name == "_async_refresh_event_switches")
        mac = "02:00:00:00:00:01"
        row = {"mac":"02:00:00:00:00:02","if_index":"7"}
        details = {"fdb_status":"ok","fdb_truncated":"false",
                   "fdb_entries":json.dumps([row]),"port_telemetry_status":"ok",
                   "port_telemetry":json.dumps([{"if_index":7,"interface_name":"port7","reported_speed_mbps":1000}])}
        response = object()
        adapter = SimpleNamespace(async_discover_topology=AsyncMock(return_value=object()),
                                  results={mac:details}, responses={mac:response})
        build = Mock(return_value=[{"target_mac":row["mac"]}])
        from test_port_telemetry import module as port_module
        ns = {"merge_port_telemetry":port_module.merge_port_telemetry,
              "asyncio":asyncio,"json":json,"datetime":datetime,"timezone":timezone,
              "monotonic":lambda:1000,"SnmpDiscoveryAdapter":lambda configured:adapter,
              "build_fdb_observations":build,"merge_port_history":Mock(return_value=[]),
              "_LOGGER":logging.getLogger(__name__),
              "collect_fdb_activity": Mock(),
              "async_log_fdb_cycle": AsyncMock()}
        dispatch_namespace(ns)
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),
                     "<event refresh>","exec"),ns)
        c = SimpleNamespace(
            _snmp_scan_lock=asyncio.Lock(),_topology_save_lock=asyncio.Lock(),
            entry=SimpleNamespace(options={"snmp_devices": {mac: {}}}), retired_macs=set(),
            refresh_diagnostics=RefreshDiagnostics(),
            _topology_refresh=SimpleNamespace(due_switches=Mock(return_value=[mac]),
                                             note_attempt=Mock(),resolve_switch=Mock()),
            _device_status=SimpleNamespace(record_snmp=Mock()),
            _port_status_monitor=SimpleNamespace(record_snapshot=Mock()),
            fdb_observations={mac:[{"old":True}]},port_history=[],
            discovery_results={mac:{"sys_descr":"Identity","last_run":"identity_time","protocols":["snmp"]}},
            port_history_store=SimpleNamespace(async_save=AsyncMock()),
            fdb_topology_store=SimpleNamespace(async_save=AsyncMock()),
            switch_port_telemetry_store=SimpleNamespace(sanitize=Mock(return_value={})),
            _async_save_port_telemetry=AsyncMock(), _snmp_last_attempt=900)
        attach_dispatch(self, c)
        hosts={mac:{"mac":mac,"ip_address":"192.168.1.2"}}
        await ns["_async_refresh_event_switches"](c,hosts,{mac:{}})
        adapter.async_discover_topology.assert_awaited_once_with(hosts[mac])
        self.assertEqual(c.discovery_results[mac]["sys_descr"],"Identity")
        self.assertEqual(c.discovery_results[mac]["last_run"],"identity_time")
        self.assertIn("port_telemetry_observed_at",c.discovery_results[mac])
        self.assertEqual(c._snmp_last_attempt,900)
        c._topology_refresh.resolve_switch.assert_called_once_with(mac,[{"target_mac":row["mac"]}])
        c.fdb_topology_store.async_save.assert_awaited_once()
        ns["collect_fdb_activity"].assert_called_once_with(
            [], mac, hosts[mac], adapter, "event", "success", details,
            reason=None, worker_completed=True)
        ns["async_log_fdb_cycle"].assert_awaited_once_with(c, [])
        ns["collect_fdb_activity"].reset_mock()
        ns["async_log_fdb_cycle"].reset_mock()
        # Failed / truncated read may not overwrite verified topology.
        c._topology_refresh.resolve_switch.reset_mock()
        details["fdb_truncated"]="true"
        await ns["_async_refresh_event_switches"](c,hosts,{mac:{}})
        self.assertEqual(c.fdb_observations[mac],[{"target_mac":row["mac"]}])
        c._topology_refresh.resolve_switch.assert_not_called()
        self.assertEqual(c._async_save_port_telemetry.await_count, 2)
        self.assertEqual(c.discovery_results[mac]["last_run"], "identity_time")
        ns["collect_fdb_activity"].assert_called_once_with(
            [], mac, hosts[mac], adapter, "event", "incomplete", details,
            reason="ok", worker_completed=True)
        ns["async_log_fdb_cycle"].assert_awaited_once_with(c, [])
        # A failed IF-MIB read also retains the previous observation timestamp.
        stamp = c.discovery_results[mac]["port_telemetry_observed_at"]
        details["port_telemetry_status"] = "unavailable"
        details["port_telemetry"] = "[]"
        await ns["_async_refresh_event_switches"](c, hosts, {mac:{}})
        self.assertEqual(c.discovery_results[mac]["port_telemetry_observed_at"], stamp)
        self.assertEqual(c.discovery_results[mac]["port_telemetry_attempt_status"], "unavailable")
        self.assertEqual(c._async_save_port_telemetry.await_count, 2)
