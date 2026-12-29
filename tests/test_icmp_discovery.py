import importlib.util
import sys
import types
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PACKAGE = "icmp_test_package"
for name, directory in ((PACKAGE, ROOT), (PACKAGE + ".discovery", ROOT / "discovery")):
    package = types.ModuleType(name)
    package.__path__ = [str(directory)]
    sys.modules[name] = package

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

load(PACKAGE + ".device_status", ROOT / "device_status.py")
module = load(PACKAGE + ".discovery.icmp", ROOT / "discovery" / "icmp.py")
MAC = "AA:BB:CC:DD:EE:FF"
OTHER = "AA:BB:CC:DD:EE:01"
IP = "192.168.1.10"
NETWORKS = module.local_networks([{"name": "eth0", "enabled": True,
    "ipv4": [{"address": "192.168.1.2", "network_prefix": 24}]}])
HEADER = "IP address HW type Flags HW address Mask Device\n"


class IcmpDiscoveryTests(unittest.TestCase):
    def targets(self, hosts, selected=(MAC,), attempts=None, now=1000):
        return module.select_targets(hosts, selected, NETWORKS, attempts or {}, now)

    def host(self, ip=IP, **fields):
        return {"mac": MAC, "active": False, "ip_address": ip, **fields}

    def test_only_selected_offline_host(self):
        hosts = {MAC: self.host()}
        self.assertEqual(self.targets(hosts), [(MAC, IP, "eth0")])
        self.assertEqual(self.targets(hosts, selected=()), [])
        hosts[MAC]["active"] = True
        self.assertEqual(self.targets(hosts), [])

    def test_skip_snmp_but_refresh_icmp(self):
        self.assertEqual(self.targets({MAC: self.host(status_source="snmp")}), [])
        self.assertEqual(self.targets({MAC: self.host(status_source="icmp", status_active=True)}),
                         [(MAC, IP, "eth0")])

    def test_port_loss_overrides_raw_avm_for_probe_eligibility(self):
        host = self.host(status_source="switch_port")
        host["active"] = True
        self.assertEqual(self.targets({MAC: host}), [(MAC, IP, "eth0")])

    def test_reject_nonlocal_invalid_and_self(self):
        for ip in ("192.168.2.10", "192.168.1.2", "192.168.1.255",
                   "192.168.1.0", "127.0.0.1", "not-an-ip", None):
            self.assertEqual(self.targets({MAC: self.host(ip)}), [], ip)

    def test_reject_duplicate_ip(self):
        hosts = {MAC: self.host(), OTHER: {"mac": OTHER, "ip_address": IP}}
        self.assertEqual(self.targets(hosts), [])

    def test_bounded_fair_scheduling(self):
        hosts = {f"02:00:00:00:00:{i:02X}": {"mac": f"02:00:00:00:00:{i:02X}",
                  "active": False, "ip_address": f"192.168.1.{10+i}"} for i in range(12)}
        first = self.targets(hosts, hosts)
        self.assertEqual(len(first), 8)
        attempts = {mac: 1000 for mac, _, _ in first}
        second = self.targets(hosts, hosts, attempts, now=1030)
        self.assertEqual(len(second), 4)
        self.assertFalse(set(attempts) & {mac for mac, _, _ in second})

    def test_arp_requires_complete_matching_mac_interface(self):
        row = f"{IP} 0x1 0x2 {MAC.lower()} * eth0\n"
        self.assertTrue(module.neighbour_matches(HEADER + row, IP, MAC, "eth0"))
        self.assertFalse(module.neighbour_matches(HEADER + row.replace("0x2", "0x0"), IP, MAC, "eth0"))
        self.assertFalse(module.neighbour_matches(HEADER + row, IP, MAC, "eth1"))
        self.assertFalse(module.neighbour_matches(HEADER + row.replace(MAC.lower(), OTHER), IP, MAC, "eth0"))
        self.assertFalse(module.neighbour_matches(HEADER + row + row.replace(MAC.lower(), OTHER), IP, MAC, "eth0"))


class IcmpProbeTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_bounded_batch_probes_concurrently_without_negative_evidence(self):
        import asyncio
        from unittest.mock import AsyncMock, Mock, patch

        network = types.SimpleNamespace(async_get_adapters=AsyncMock(return_value=[
            {"name": "eth0", "enabled": True,
             "ipv4": [{"address": "192.168.1.2", "network_prefix": 24}]}]))
        components = types.ModuleType("homeassistant.components")
        components.network = network
        ha = types.ModuleType("homeassistant")
        ha.components = components
        icmplib = types.ModuleType("icmplib")
        icmplib.SocketPermissionError = type("SocketPermissionError", (Exception,), {})
        hosts = {f"02:00:00:00:00:{i:02X}": {
            "mac": f"02:00:00:00:00:{i:02X}", "active": False,
            "ip_address": f"192.168.1.{10+i}"} for i in range(12)}
        entered = []
        all_entered = asyncio.Event()

        async def ping(ip, *, count, timeout, privileged):
            self.assertEqual((count, timeout, privileged), (1, 1, False))
            entered.append(ip)
            if len(entered) == module.MAX_TARGETS:
                all_entered.set()
            await all_entered.wait()
            return types.SimpleNamespace(is_alive=False)

        icmplib.async_ping = AsyncMock(side_effect=ping)
        hass = types.SimpleNamespace(async_add_executor_job=AsyncMock())
        diagnostics = Mock()
        discovery = module.IcmpDiscovery(diagnostics)
        with patch.dict(sys.modules, {"homeassistant": ha, "homeassistant.components": components,
                                     "icmplib": icmplib}):
            # Every selected probe must enter before any can complete.
            # The old four-at-a-time implementation cannot pass this barrier.
            result = await asyncio.wait_for(
                discovery.async_discover(hass, hosts, set(hosts)), timeout=2)
        self.assertEqual(result, {})
        self.assertEqual(len(set(entered)), 8)
        self.assertEqual(len(discovery.attempts), 8)
        self.assertEqual(icmplib.async_ping.await_count, 8)
        self.assertEqual(diagnostics.finish.call_count, 8)
        self.assertTrue(all(call.kwargs == {"result": "no_response"}
                            for call in diagnostics.finish.call_args_list))
        hass.async_add_executor_job.assert_not_awaited()

    async def test_only_reply_with_matching_neighbour_returns_evidence(self):
        from unittest.mock import AsyncMock, patch
        adapters = [{"name": "eth0", "enabled": True,
                     "ipv4": [{"address": "192.168.1.2", "network_prefix": 24}]}]
        network = types.SimpleNamespace(async_get_adapters=AsyncMock(return_value=adapters))
        components = types.ModuleType("homeassistant.components")
        components.network = network
        ha = types.ModuleType("homeassistant")
        ha.components = components
        icmplib = types.ModuleType("icmplib")
        icmplib.SocketPermissionError = type("SocketPermissionError", (Exception,), {})
        icmplib.async_ping = AsyncMock(return_value=types.SimpleNamespace(is_alive=True))
        row = f"{IP} 0x1 0x2 {MAC} * eth0\n"
        hass = types.SimpleNamespace(async_add_executor_job=AsyncMock(return_value=HEADER + row))
        hosts = {MAC: {"mac": MAC, "ip_address": IP, "active": False}}
        with patch.dict(sys.modules, {"homeassistant": ha, "homeassistant.components": components,
                                     "icmplib": icmplib}):
            discovery = module.IcmpDiscovery()
            result = await discovery.async_discover(hass, hosts, {MAC})
            self.assertEqual(set(result), {MAC})
            self.assertEqual(result[MAC].ip, IP)
            icmplib.async_ping.assert_awaited_once_with(IP, count=1, timeout=1, privileged=False)
            # Immediate repeat is throttled.
            self.assertEqual(await discovery.async_discover(hass, hosts, {MAC}), {})
            self.assertEqual(icmplib.async_ping.await_count, 1)
            hass.async_add_executor_job.return_value = HEADER + row.replace(MAC, OTHER)
            self.assertEqual(await module.IcmpDiscovery().async_discover(hass, hosts, {MAC}), {})
            icmplib.async_ping.return_value = types.SimpleNamespace(is_alive=False)
            self.assertEqual(await module.IcmpDiscovery().async_discover(hass, hosts, {MAC}), {})
            icmplib.async_ping.side_effect = icmplib.SocketPermissionError()
            self.assertEqual(await module.IcmpDiscovery().async_discover(hass, hosts, {MAC}), {})


policy = load(PACKAGE + ".icmp_policy", ROOT / "icmp_policy.py")
help_module = load(PACKAGE + ".configuration_help", ROOT / "configuration_help.py")


class IcmpPolicyTests(unittest.TestCase):
    def setUp(self):
        self.hosts = {MAC: {"mac": MAC, "ip_address": IP, "active": False}}

    def test_existing_installations_retain_previous_selection(self):
        self.assertEqual(policy.icmp_mode({}), "off")
        self.assertEqual(policy.icmp_selected_devices({}, self.hosts), set())
        opts = {"icmp_devices": [MAC]}
        self.assertEqual(policy.icmp_mode(opts), "selected")
        self.assertEqual(policy.icmp_selected_devices(opts, self.hosts), {MAC})

    def test_automatic_mode_includes_new_hosts_and_excludes_removed_hosts(self):
        opts = {"icmp_mode": "all", "icmp_devices": [OTHER]}
        self.assertEqual(policy.icmp_selected_devices(opts, self.hosts), {MAC})
        self.hosts[OTHER] = {"mac": OTHER, "ip_address": "192.168.1.11", "active": False}
        self.assertEqual(policy.icmp_selected_devices(opts, self.hosts), {MAC, OTHER})
        self.hosts.pop(MAC)
        self.assertEqual(policy.icmp_selected_devices(opts, self.hosts), {OTHER})

    def test_switch_modes_preserves_saved_devices(self):
        for mode, expected in (("off", set()), ("all", {MAC}), ("selected", {OTHER})):
            opts = {"icmp_mode": mode, "icmp_devices": [OTHER]}
            self.assertEqual(policy.icmp_selected_devices(opts, self.hosts), expected)
            self.assertEqual(policy.icmp_configured_devices(opts), {OTHER})

    def test_automatic_selection_does_not_bypass_probe_filters(self):
        self.hosts[OTHER] = {"mac": OTHER, "ip_address": IP, "active": False}
        opts = {"icmp_mode": "all"}
        self.assertEqual(module.select_targets(self.hosts, policy.icmp_selected_devices(opts, self.hosts),
                                               NETWORKS, {}, 1000), [])
        self.hosts[OTHER].update(ip_address="192.168.1.11", active=True)
        self.assertEqual(module.select_targets(self.hosts, policy.icmp_selected_devices(opts, self.hosts),
                                               NETWORKS, {}, 1000), [(MAC, IP, "eth0")])

    def test_malformed_options_fall_back_to_legacy_behavior(self):
        self.assertEqual(policy.icmp_mode({"icmp_mode": "bad", "icmp_devices": [MAC]}), "selected")
        self.assertEqual(policy.icmp_mode({"icmp_devices": None}), "off")
        self.assertEqual(policy.icmp_mode({"icmp_devices": [None, 42, ""]}), "off")

    def test_coordinator_uses_same_policy_for_discovery_and_status_resolution(self):
        import ast
        from types import SimpleNamespace
        from unittest.mock import Mock
        tree = ast.parse((ROOT / "coordinator.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "FritzBoxDataUpdateCoordinator")
        methods = [n for n in cls.body if isinstance(n, ast.FunctionDef)
                   and n.name in {"_icmp_selected", "_icmp_probe_selected", "_port_selected", "_apply_device_status"}]
        ns = {"icmp_selected_devices": policy.icmp_selected_devices,
              "icmp_priority_settings": policy.icmp_priority_settings, "monotonic": lambda: 1000}
        exec(compile(ast.Module(body=methods, type_ignores=[]), "<coordinator policy>", "exec"), ns)
        coordinator = type("Coordinator", (), {n.name: ns[n.name] for n in methods})()
        coordinator.entry = SimpleNamespace(options={"icmp_mode": "all", "port_status_devices": [OTHER]})
        coordinator._device_status = Mock()
        coordinator._apply_device_status(self.hosts)
        self.assertEqual(coordinator._device_status.apply.call_args.kwargs["icmp_selected"], {MAC, OTHER})
        coordinator.entry.options["icmp_mode"] = "off"
        coordinator._apply_device_status(self.hosts)
        self.assertEqual(coordinator._device_status.apply.call_args.kwargs["icmp_selected"], {OTHER})
        coordinator.entry.options["icmp_priority_devices"] = [MAC, OTHER]
        coordinator._apply_device_status(self.hosts)
        self.assertEqual(coordinator._device_status.apply.call_args.kwargs["icmp_selected"], {MAC, OTHER})
        self.assertEqual(coordinator._icmp_probe_selected(self.hosts), set())
        coordinator.entry.options["icmp_mode"] = "all"
        coordinator.entry.options["icmp_priority_devices"] = [OTHER]
        self.assertEqual(coordinator._icmp_probe_selected(self.hosts), {MAC})
        scan = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "_async_collect_data")
        self.assertTrue(any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                            and n.func.attr == "_icmp_probe_selected" and len(n.args) == 1
                            and isinstance(n.args[0], ast.Name) and n.args[0].id == "indexed"
                            for n in ast.walk(scan)))


class IcmpSelectorTranslationTests(unittest.TestCase):
    def test_static_options_are_localized_by_frontend_not_server_language(self):
        import ast
        import json

        tree = ast.parse((ROOT / "config_flow.py").read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name == "SnmpOptionsFlow")
        methods = {node.name: node for node in cls.body if isinstance(node, ast.AsyncFunctionDef)}
        expected = [
            ("async_step_init", "options_section", ["repeaters", "snmp", "icmp", "port_status", "fritzbox"]),
            ("async_step_icmp", "icmp_mode", list(policy.ICMP_MODES)),
            ("async_step_icmp", "icmp_priority_interval", list(policy.PRIORITY_INTERVALS)),
        ]
        for method, key, options in expected:
            with self.subTest(method=method):
                node = methods[method]
                configs = [call for call in ast.walk(node) if isinstance(call, ast.Call)
                           and isinstance(call.func, ast.Attribute)
                           and call.func.attr == "SelectSelectorConfig"
                           and any(kw.arg == "translation_key" and isinstance(kw.value, ast.Constant)
                                   and kw.value.value == key for kw in call.keywords)]
                self.assertEqual(len(configs), 1)
                keywords = {kw.arg: kw.value for kw in configs[0].keywords}
                self.assertEqual(ast.literal_eval(keywords["translation_key"]), key)
                actual = keywords["options"]
                if isinstance(actual, ast.Call):
                    expected_name = "ICMP_MODES" if key == "icmp_mode" else "PRIORITY_INTERVALS"
                    self.assertEqual(ast.unparse(actual), f"list({expected_name})")
                    self.assertEqual(options, list(getattr(policy, expected_name)))
                else:
                    self.assertEqual(ast.literal_eval(actual), options)
                self.assertFalse(any(isinstance(call, ast.Attribute) and call.attr == "_label"
                                     for call in ast.walk(node)))
                translations = []
                for path in (ROOT / "strings.json", ROOT / "translations" / "en.json",
                             ROOT / "translations" / "de.json"):
                    labels = json.loads(path.read_text(encoding="utf-8"))["selector"][key]["options"]
                    self.assertEqual(set(labels), set(options))
                    self.assertTrue(all(isinstance(label, str) and label for label in labels.values()))
                    translations.append(labels)
                self.assertEqual(translations[0], translations[1])
                self.assertNotEqual(translations[1], translations[2])


class ManagementSelectorTranslationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        import ast
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, Mock

        tree = ast.parse((ROOT / "config_flow.py").read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name == "SnmpOptionsFlow")
        self.cls = cls
        methods = [node for node in cls.body if isinstance(node, ast.AsyncFunctionDef)
                   and node.name in {"async_step_repeaters", "async_step_repeater_target",
                                     "async_step_snmp", "async_step_snmp_target",
                                     "async_step_snmp_test", "async_step_snmp_test_failed"}]
        ns = {
            "vol": SimpleNamespace(Schema=lambda value: value,
                                   Required=lambda name, **kwargs: name),
            "selector": SimpleNamespace(
                SelectSelector=lambda value: value, SelectSelectorConfig=lambda **kwargs: kwargs,
                SelectSelectorMode=SimpleNamespace(LIST="list", DROPDOWN="dropdown")),
            "async_test_connection": AsyncMock(return_value="ok"),
            "DOMAIN": "fritzbox_network_insight",
            "show_help_form": help_module.show_help_form,
        }
        from test_snmp_guard import guard as guard_module, scheduler, dispatch
        guard = vars(guard_module)
        ns["Kind"] = scheduler.Kind
        ns.update({key: guard[key] for key in ("async_guarded_snmp", "SnmpDeferred", "SnmpTargetChanged")})
        exec(compile(ast.Module(body=methods, type_ignores=[]), "<management flow>", "exec"), ns)
        self.flow = type("Flow", (), {node.name: ns[node.name] for node in methods})()
        self.flow.config_entry = SimpleNamespace(entry_id="entry", options={"icmp_mode": "all"})
        self.flow.async_show_form = Mock(side_effect=lambda **kwargs: kwargs)
        self.flow.async_create_entry = Mock(side_effect=lambda **kwargs: kwargs)
        self.flow._repeater_configs = lambda: {
            "192.168.1.3": {"enabled": True, "password": "retained"},
            "192.168.1.4": {"enabled": False}}
        self.flow._repeater_name = lambda host: "Repeater " + host
        self.flow._snmp_configs = lambda: {MAC: {"enabled": True, "username": "retained"},
                                           OTHER: {"enabled": False}}
        self.flow._snmp_hosts = lambda: {MAC: {"name": "Switch", "ip_address": "192.168.1.5"},
                                         OTHER: {"name": "NAS", "ip_address": "192.168.1.6"}}
        coordinator = SimpleNamespace(
            data={mac: {**host, "mac": mac} for mac, host in self.flow._snmp_hosts().items()},
            last_update_success=True,
            entry=SimpleNamespace(options={"snmp_devices": self.flow._snmp_configs()}),
            snmp_topology_pending=Mock(return_value=False),
            _snmp_scan_lock=__import__("asyncio").Lock())
        coordinator.snmp_dispatch = dispatch.SnmpDispatch(scheduler.EndpointOwners(),
            guard=coordinator._snmp_scan_lock)
        self.addAsyncCleanup(coordinator.snmp_dispatch.close)
        self.flow.hass = SimpleNamespace(data={"fritzbox_network_insight": {"entry": coordinator}})
        self.flow._save_snmp = Mock(side_effect=lambda value: value)
        for name in ("init", "repeater_discovery", "repeater_edit", "repeater_test", "snmp_edit"):
            setattr(self.flow, "async_step_" + name, AsyncMock(return_value=name))
        self.probe = ns["async_test_connection"]

    async def test_native_translations_cover_every_management_action(self):
        import ast
        import json

        self.assertFalse(any(isinstance(node, ast.Attribute) and node.attr == "_label"
                             for node in ast.walk(self.cls)))
        for method, key in ((self.flow.async_step_repeaters, "repeater_action"),
                            (self.flow.async_step_snmp, "snmp_action")):
            form = await method()
            config = form["data_schema"]["action"]
            self.assertEqual(config["translation_key"], key)
            for path in (ROOT / "strings.json", ROOT / "translations" / "en.json",
                         ROOT / "translations" / "de.json"):
                labels = json.loads(path.read_text(encoding="utf-8"))["selector"][key]["options"]
                self.assertEqual(set(labels), set(config["options"]))
                self.assertTrue(all(labels.values()))
                for action in labels:
                    self.assertRegex(action, r"^[a-z0-9](?:[a-z0-9_-]*[a-z0-9])?$")

    async def test_repeater_actions_filter_devices_and_preserve_credentials(self):
        form = await self.flow.async_step_repeaters({"action": "disable"})
        self.assertEqual(form["step_id"], "repeater_target")
        self.assertEqual(form["data_schema"]["host"]["options"],
                         [{"value": "192.168.1.3", "label": "Repeater 192.168.1.3 (192.168.1.3)"}])
        result = await self.flow.async_step_repeater_target({"host": "192.168.1.3"})
        self.assertEqual(result["data"]["repeaters"]["192.168.1.3"],
                         {"enabled": False, "password": "retained"})
        self.assertEqual(result["data"]["icmp_mode"], "all")
        form = await self.flow.async_step_repeaters({"action": "enable"})
        self.assertEqual([x["value"] for x in form["data_schema"]["host"]["options"]],
                         ["192.168.1.4"])
        await self.flow.async_step_repeaters({"action": "edit"})
        await self.flow.async_step_repeater_target({"host": "192.168.1.3"})
        self.flow.async_step_repeater_edit.assert_awaited_once_with(host="192.168.1.3")
        await self.flow.async_step_repeaters({"action": "test"})
        await self.flow.async_step_repeater_target({"host": "192.168.1.4"})
        self.flow.async_step_repeater_test.assert_awaited_once_with(host="192.168.1.4")
        await self.flow.async_step_repeaters({"action": "remove"})
        result = await self.flow.async_step_repeater_target({"host": "192.168.1.4"})
        self.assertEqual(set(result["data"]["repeaters"]), {"192.168.1.3"})

    async def test_snmp_actions_filter_devices_and_preserve_credentials(self):
        form = await self.flow.async_step_snmp({"action": "disable"})
        self.assertEqual(form["step_id"], "snmp_target")
        self.assertEqual(form["data_schema"]["mac"]["options"],
                         [{"value": MAC, "label": f"Switch ({MAC})"}])
        result = await self.flow.async_step_snmp_target({"mac": MAC})
        self.assertEqual(result[MAC], {"enabled": False, "username": "retained"})
        form = await self.flow.async_step_snmp({"action": "enable"})
        self.assertEqual([x["value"] for x in form["data_schema"]["mac"]["options"]], [OTHER])
        await self.flow.async_step_snmp({"action": "edit"})
        await self.flow.async_step_snmp_target({"mac": MAC})
        self.assertEqual(self.flow._editing_snmp_mac, MAC)
        self.flow.async_step_snmp_edit.assert_awaited_once()
        await self.flow.async_step_snmp({"action": "remove"})
        self.assertEqual(set(await self.flow.async_step_snmp_target({"mac": OTHER})), {MAC})

    async def test_snmp_result_uses_translated_success_and_failure_steps(self):
        import json
        await self.flow.async_step_snmp({"action": "test"})
        success = await self.flow.async_step_snmp_target({"mac": MAC})
        self.assertEqual(success["step_id"], "snmp_test")
        self.assertEqual(success["description_placeholders"],
                         {"device": "Switch", **help_module.help_placeholders()})
        self.probe.return_value = "timeout"
        failure = await self.flow.async_step_snmp_test()
        self.assertEqual(failure["step_id"], "snmp_test_failed")
        self.assertEqual(failure["errors"], {"base": "snmp_timeout"})
        self.assertEqual(failure["description_placeholders"],
                         {"device": "Switch", **help_module.help_placeholders()})
        for path in (ROOT / "strings.json", ROOT / "translations" / "en.json",
                     ROOT / "translations" / "de.json"):
            steps = json.loads(path.read_text(encoding="utf-8"))["options"]["step"]
            for key in ("snmp_test", "snmp_test_failed"):
                self.assertIn("{device}", steps[key]["description"])
                self.assertNotIn("{result}", steps[key]["description"])
            self.assertIn("{host}", steps["repeater_test_failed"]["description"])
            self.assertIn("host", steps["repeater_target"]["data"])
            self.assertIn("mac", steps["snmp_target"]["data"])
        back = await self.flow.async_step_snmp_test_failed({"back": True})
        self.assertEqual(back["step_id"], "snmp")
