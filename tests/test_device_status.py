import importlib.util
import logging
from pathlib import Path
import sys
import unittest

path = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/device_status.py"
spec = importlib.util.spec_from_file_location("device_status_test", path)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

MAC = "AA:BB:CC:DD:EE:FF"
OTHER = "AA:BB:CC:DD:EE:01"
IP = "192.168.1.10"
NOW = 1000
STAMP = "2026-11-29T12:00:00+00:00"


class DeviceStatusTests(unittest.TestCase):
    def setUp(self):
        self.resolver = module.DeviceStatusResolver()
        self.hosts = {MAC: {"mac": MAC, "ip_address": IP, "active": False,
                            "tr064_observed_at": STAMP}}
        self.configured = {MAC: {"enabled": True}}

    def apply(self, now=NOW):
        self.resolver.apply(self.hosts, self.configured, now)
        return self.hosts[MAC]

    def record(self, ip=IP, time=NOW):
        self.resolver.record_snmp(MAC, module.SnmpResponse(ip, STAMP, time))

    def test_tr064_fallback_and_unknown(self):
        self.assertEqual(self.apply()["status_active"], False)
        self.assertEqual(self.apply()["status_source"], "tr064")
        self.hosts[MAC]["active"] = True
        self.assertIs(self.apply()["status_active"], True)
        self.hosts[MAC]["active"] = None
        self.assertIsNone(self.apply()["status_active"])
        self.assertIsNone(self.apply()["status_source"])

    def test_snmp_overrides_stale_avm_without_mutation(self):
        self.record()
        host = self.apply()
        self.assertIs(host["status_active"], True)
        self.assertIs(host["active"], False)
        self.assertEqual(host["status_source"], "snmp")
        self.assertEqual(host["status_confidence"], "high")
        self.assertEqual(host["online_observations"]["tr064"], {"active": False, "observed_at": STAMP})
        self.assertEqual(host["online_observations"]["snmp"],
                         {"responded": True, "observed_at": STAMP, "ip_address": IP})

    def test_expiry_returns_to_avm_not_forced_offline(self):
        self.record()
        self.assertTrue(self.apply(NOW + module.SNMP_RESPONSE_TTL - 1)["status_active"])
        self.hosts[MAC]["active"] = True
        host = self.apply(NOW + module.SNMP_RESPONSE_TTL)
        self.assertIs(host["status_active"], True)
        self.assertEqual(host["status_source"], "tr064")
        self.assertNotIn("snmp", host["online_observations"])
        self.hosts[MAC]["active"] = False
        self.assertFalse(self.apply(NOW + module.SNMP_RESPONSE_TTL + 1)["status_active"])

    def test_duplicate_ip_rejected(self):
        self.record()
        self.hosts[OTHER] = {"mac": OTHER, "ip_address": IP, "active": False}
        self.assertFalse(self.apply()["status_active"])
        self.hosts.pop(OTHER)
        self.assertFalse(self.apply()["status_active"])

    def test_ip_change_rejects_old_evidence(self):
        self.record()
        self.hosts[MAC]["ip_address"] = "192.168.1.11"
        self.assertFalse(self.apply()["status_active"])
        self.hosts[MAC]["ip_address"] = IP
        self.assertFalse(self.apply()["status_active"])

    def test_disabled_or_removed_configuration_rejects_evidence(self):
        self.record()
        self.configured[MAC]["enabled"] = False
        self.assertFalse(self.apply()["status_active"])
        self.configured[MAC]["enabled"] = True
        self.assertFalse(self.apply()["status_active"])
        self.record()
        self.configured.clear()
        self.assertFalse(self.apply()["status_active"])

    def test_out_of_order_response_does_not_replace_newer_one(self):
        self.record()
        self.record(ip="192.168.1.11", time=NOW - 10)
        self.assertTrue(self.apply()["status_active"])

    def test_restart_never_restores_old_positive_observation(self):
        self.record()
        self.assertTrue(self.apply()["status_active"])
        self.resolver = module.DeviceStatusResolver()
        self.assertFalse(self.apply()["status_active"])

    def test_missing_host_retires_evidence(self):
        self.record()
        host = self.hosts.pop(MAC)
        self.resolver.apply(self.hosts, self.configured, NOW)
        self.hosts[MAC] = host
        self.assertFalse(self.apply()["status_active"])

    def test_future_monotonic_timestamp_rejected(self):
        self.record(time=NOW + 1)
        self.assertFalse(self.apply()["status_active"])


    def test_newer_avm_offline_supersedes_old_snmp_reply(self):
        self.hosts[MAC]["active"] = True
        self.record()
        self.apply()
        self.hosts[MAC].update(active=False, tr064_observed_monotonic=NOW+60)
        host = self.apply(NOW+60)
        self.assertIs(host["status_active"], False)
        self.assertNotIn("snmp", host["online_observations"])

    def test_snmp_reply_after_avm_offline_observation_can_override(self):
        self.hosts[MAC]["active"] = True
        self.apply()
        self.hosts[MAC].update(active=False, tr064_observed_monotonic=NOW+60)
        self.record(time=NOW+65)
        self.assertIs(self.apply(NOW+66)["status_active"], True)


class ManualStatusTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_successful_per_device_snmp_responses_are_returned(self):
        import ast
        import asyncio
        from dataclasses import dataclass, field
        from types import SimpleNamespace
        from typing import Any
        from unittest.mock import AsyncMock
        tree = ast.parse((path.parent / "discovery" / "manual.py").read_text())
        classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
        from test_snmp_guard import guard as guard_module
        guard = vars(guard_module)
        ns = {"asyncio": asyncio, "dataclass": dataclass, "field": field,
              "Any": Any, "SnmpResponse": module.SnmpResponse,
              "DiscoveryAdapter": object, "SnmpDeferred": guard["SnmpDeferred"],
              "SnmpTargetChanged": guard["SnmpTargetChanged"],
              "async_guarded_snmp": guard["async_guarded_snmp"],
              "_LOGGER": logging.getLogger(__name__)}
        exec(compile(ast.fix_missing_locations(ast.Module(body=classes, type_ignores=[])),
                     "<manual discovery>", "exec"), ns)
        response = module.SnmpResponse(IP, STAMP, NOW)
        # A stale adapter entry for the second device must not count as a reply.
        async def probe(host):
            return SimpleNamespace(protocol="snmp") if host["mac"] == MAC else None
        adapter = SimpleNamespace(name="snmp", async_discover=AsyncMock(side_effect=probe),
                                  responses={MAC: response, OTHER: response}, results={})
        runner = ns["ManualDiscoveryRunner"]((adapter,))
        hosts = {MAC: {"mac": MAC, "ip_address": IP},
                 OTHER: {"mac": OTHER, "ip_address": "192.168.1.11"}}
        result = await runner.async_run(hosts)
        self.assertEqual(result.snmp_responses, {MAC: response})
        result = await runner.async_run(hosts, OTHER)
        self.assertEqual(result.snmp_responses, {})
        self.assertEqual(result.status, "no_response")


class IcmpStatusTests(unittest.TestCase):
    setUp = DeviceStatusTests.setUp
    record = DeviceStatusTests.record
    def apply_icmp(self, now=NOW, selected=(MAC,)):
        self.resolver.apply(self.hosts, self.configured, now, icmp_selected=selected)
        return self.hosts[MAC]

    def test_icmp_positive_and_expiry(self):
        self.resolver.record_icmp(MAC, module.IcmpResponse(IP, STAMP, NOW))
        host = self.apply_icmp()
        self.assertTrue(host["status_active"])
        self.assertEqual(host["status_source"], "icmp")
        self.assertTrue(host["online_observations"]["icmp"]["neighbour_mac_verified"])
        self.assertFalse(self.apply_icmp(NOW + module.ICMP_RESPONSE_TTL)["status_active"])

    def test_snmp_priority_and_raw_avm_preserved(self):
        self.resolver.record_icmp(MAC, module.IcmpResponse(IP, STAMP, NOW))
        self.record()
        host = self.apply_icmp()
        self.assertEqual(host["status_source"], "snmp")
        self.assertFalse(host["active"])
        self.assertIn("icmp", host["online_observations"])

    def test_deselection_or_address_change_invalidates(self):
        self.resolver.record_icmp(MAC, module.IcmpResponse(IP, STAMP, NOW))
        self.assertFalse(self.apply_icmp(selected=())["status_active"])
        self.resolver.record_icmp(MAC, module.IcmpResponse(IP, STAMP, NOW))
        self.hosts[MAC]["ip_address"] = "192.168.1.11"
        self.assertFalse(self.apply_icmp()["status_active"])

    def test_newer_offline_transition_retires_icmp(self):
        self.hosts[MAC]["active"] = True
        self.resolver.record_icmp(MAC, module.IcmpResponse(IP, STAMP, NOW))
        self.apply_icmp()
        self.hosts[MAC].update(active=False, tr064_observed_monotonic=NOW+30)
        self.assertFalse(self.apply_icmp(NOW+30)["status_active"])

    def test_no_response_does_not_override_avm_online(self):
        self.hosts[MAC]["active"] = True
        self.assertTrue(self.apply_icmp()["status_active"])


class PortLossTests(unittest.TestCase):
    setUp = DeviceStatusTests.setUp
    record = DeviceStatusTests.record

    def prepare(self):
        self.hosts[MAC].update(active=True, interface_type="Ethernet")
        self.hosts[OTHER] = {"mac": OTHER, "ip_address": "192.168.1.2", "device_type": "switch"}
        self.configured[OTHER] = {"enabled": True}
        self.hosts[MAC]["_port_loss"] = {
            "switch_mac": OTHER, "if_index": 6, "interface_name": "port6",
            "observed_at": STAMP, "observed_monotonic": NOW+10,
            "loss_monotonic": NOW+10, "oper_status": "down",
        }

    def apply_port(self, now=NOW+10, selected=(MAC,)):
        self.resolver.apply(self.hosts, self.configured, now,
                            port_selected=selected, icmp_selected=selected)
        return self.hosts[MAC]

    def test_down_overrides_stale_avm_and_retires_old_replies(self):
        self.prepare()
        self.record()
        self.resolver.record_icmp(MAC, module.IcmpResponse(IP, STAMP, NOW))
        result = self.apply_port()
        self.assertTrue(result["active"])
        self.assertFalse(result["status_active"])
        self.assertEqual(result["status_source"], "switch_port")
        self.assertNotIn("snmp", result["online_observations"])
        self.assertNotIn("icmp", result["online_observations"])

    def test_new_reply_supersedes_same_down_event_even_after_expiry(self):
        self.prepare()
        self.apply_port()
        self.resolver.record_icmp(MAC, module.IcmpResponse(IP, STAMP, NOW+11))
        self.assertEqual(self.apply_port(NOW+11)["status_source"], "icmp")
        self.hosts[MAC]["_port_loss"]["observed_monotonic"] = NOW+140
        self.assertTrue(self.apply_port(NOW+140)["status_active"])
        self.assertTrue(self.hosts[MAC]["online_observations"]["switch_port"]["superseded"])

    def test_unselected_disabled_expired_or_wifi_loss_is_ignored(self):
        self.prepare()
        self.assertTrue(self.apply_port(selected=())["status_active"])
        self.configured[OTHER]["enabled"] = False
        self.assertTrue(self.apply_port()["status_active"])
        self.configured[OTHER]["enabled"] = True
        self.assertTrue(self.apply_port(NOW+130)["status_active"])
        self.hosts[MAC]["interface_type"] = "802.11"
        self.assertTrue(self.apply_port()["status_active"])

    def test_up_alone_not_positive_but_new_snmp_restores_online(self):
        self.prepare()
        self.apply_port()
        self.hosts[MAC]["_port_loss"].update(oper_status="up", observed_monotonic=NOW+20)
        host = self.apply_port(NOW+20)
        self.assertFalse(host["status_active"])
        self.assertTrue(host["online_observations"]["switch_port"]["recovery_pending"])
        self.record(time=NOW+21)
        self.assertEqual(self.apply_port(NOW+21)["status_source"], "snmp")

    def test_avm_fresh_return_with_up_releases_recovery(self):
        self.prepare()
        self.apply_port()
        self.hosts[MAC]["active"] = False
        self.apply_port(NOW+12)
        self.hosts[MAC].update(active=True, tr064_observed_monotonic=NOW+20)
        self.hosts[MAC]["_port_loss"].update(oper_status="up", observed_monotonic=NOW+21)
        self.assertEqual(self.apply_port(NOW+21)["status_source"], "tr064")

class MonitoringReachabilityTests(unittest.TestCase):
    apply = DeviceStatusTests.apply
    record = DeviceStatusTests.record

    def setUp(self):
        DeviceStatusTests.setUp(self)
        self.hosts[MAC]["device_type"] = "switch"

    def monitor(self, time=NOW, ip=IP):
        self.resolver.record_monitoring_snmp(
            MAC, module.SnmpResponse(ip, STAMP, time), self.configured[MAC])

    def test_recorded_incident_avm_inactive_does_not_discard_recent_monitoring(self):
        # Discovery at 17:37:24; monitoring at 17:43:14;
        # AVM inactive at 17:43:34; published at 17:43:45.
        self.hosts[MAC]["active"] = True
        self.record(time=NOW)
        self.apply(NOW)
        self.monitor(NOW + 350)
        self.hosts[MAC].update(active=False, tr064_observed_monotonic=NOW + 370)
        host = self.apply(NOW + 381)
        self.assertTrue(host["status_active"])
        self.assertEqual(host["status_source"], "snmp")
        self.assertFalse(host["online_observations"]["tr064"]["active"])
        self.assertEqual(host["online_observations"]["snmp"]["evidence"], "switch_monitoring")
        # No renewal without a new positive measurement.
        self.assertTrue(self.apply(NOW + 469)["status_active"])
        self.assertFalse(self.apply(NOW + 470)["status_active"])
        self.assertNotIn("snmp", self.hosts[MAC]["online_observations"])

    def test_latest_valid_response_selected_without_extending_discovery_ttl(self):
        self.record(time=NOW - 30)
        self.monitor()
        self.assertEqual(self.apply()["online_observations"]["snmp"]["evidence"], "switch_monitoring")
        self.record(time=NOW + 10)
        self.assertNotIn("evidence", self.apply(NOW + 10)["online_observations"]["snmp"])
        self.assertTrue(self.apply(NOW + 120)["status_active"])
        self.assertFalse(self.apply(NOW + 370)["status_active"])

    def test_old_monitoring_evidence_never_uses_discovery_ttl(self):
        self.monitor()
        self.assertFalse(self.apply(NOW + module.MONITORING_RESPONSE_TTL)["status_active"])

    def test_settings_change_and_address_ambiguity_retire_monitoring_evidence(self):
        self.monitor()
        self.configured[MAC]["auth_protocol"] = "SHA256"
        self.assertFalse(self.apply()["status_active"])
        self.configured[MAC].pop("auth_protocol")
        self.assertFalse(self.apply()["status_active"])
        self.monitor()
        self.hosts[OTHER] = {"mac": OTHER, "ip_address": IP}
        self.assertFalse(self.apply()["status_active"])
        self.hosts.pop(OTHER)
        self.assertFalse(self.apply()["status_active"])

    def test_disabled_missing_changed_address_or_non_switch_retires_monitoring(self):
        for change in ("disabled", "missing", "address", "non_switch"):
            with self.subTest(change=change):
                self.setUp()
                self.monitor()
                if change == "disabled":
                    self.configured[MAC]["enabled"] = False
                elif change == "missing":
                    host = self.hosts.pop(MAC)
                    self.resolver.apply(self.hosts, self.configured, NOW)
                    self.hosts[MAC] = host
                elif change == "address":
                    self.hosts[MAC]["ip_address"] = "192.168.1.11"
                else:
                    self.hosts[MAC]["device_type"] = "printer"
                self.assertFalse(self.apply()["status_active"])

    def test_monitoring_future_timestamp_and_forget(self):
        self.monitor(NOW+1)
        self.assertFalse(self.apply()["status_active"])
        self.monitor()
        self.resolver.forget_monitoring_snmp({MAC})
        self.assertFalse(self.apply()["status_active"])
        self.monitor()
        self.resolver.forget({MAC})
        self.assertFalse(self.apply()["status_active"])

    def test_monitoring_out_of_order_never_replaces_newer_observation(self):
        self.monitor()
        self.monitor(NOW-1, "192.168.1.11")
        self.assertTrue(self.apply()["status_active"])


class MonitoringPortLossTests(unittest.TestCase):
    setUp = PortLossTests.setUp
    record = PortLossTests.record
    prepare = PortLossTests.prepare
    apply_port = PortLossTests.apply_port

    def test_confirmed_port_loss_retires_both_snmp_sources(self):
        self.prepare()
        self.hosts[MAC]["device_type"] = "switch"
        self.record()
        self.resolver.record_monitoring_snmp(
            MAC, module.SnmpResponse(IP, STAMP, NOW+1), self.configured[MAC])
        self.assertEqual(self.apply_port()["status_source"], "switch_port")
        self.assertNotIn("snmp", self.hosts[MAC]["online_observations"])
        self.resolver.record_monitoring_snmp(
            MAC, module.SnmpResponse(IP, STAMP, NOW+11), self.configured[MAC])
        self.assertEqual(self.apply_port(NOW+11)["status_source"], "snmp")

