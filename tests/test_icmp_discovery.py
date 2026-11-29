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
