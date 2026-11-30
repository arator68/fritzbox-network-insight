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
