"""Regression tests for bounded AVM WLAN XML on a standalone Python runner."""
from contextlib import nullcontext
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

# Load the real parser before patching module imports for the AVM client.
from defusedxml import ElementTree  # noqa: F401

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_fni_xml_security_tests"
MAC = "00:11:22:33:44:55"
WLAN_XML = """<?xml version="1.0" encoding="UTF-8"?>
<WLANDeviceList xmlns="urn:avm:fixture">
  <Item>
    <AssociatedDeviceMACAddress>00:11:22:33:44:55</AssociatedDeviceMACAddress>
    <X_AVM-DE_Speed>433</X_AVM-DE_Speed>
    <X_AVM-DE_SpeedRX>216</X_AVM-DE_SpeedRX>
    <X_AVM-DE_FrequencyBand>5000</X_AVM-DE_FrequencyBand>
    <AssociatedDeviceChannel>104</AssociatedDeviceChannel>
    <X_AVM-DE_ChannelWidth>80</X_AVM-DE_ChannelWidth>
    <AssociatedDeviceGuest>0</AssociatedDeviceGuest>
    <HostName>Gerät &amp; Test</HostName>
  </Item>
  <Item>
    <AssociatedDeviceMACAddress>AA:BB:CC:DD:EE:FF</AssociatedDeviceMACAddress>
    <X_AVM-DE_Speed>invalid</X_AVM-DE_Speed>
    <AssociatedDeviceChannel>0</AssociatedDeviceChannel>
  </Item>
</WLANDeviceList>"""
ENTITY_XML = '<!DOCTYPE List [<!ENTITY fixture "not allowed">]><List>&fixture;</List>'


class WlanXmlSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        package = types.ModuleType(PKG)
        package.__path__ = [str(ROOT)]
        fritz = types.ModuleType("fritzconnection")
        fritz.FritzConnection = Mock()
        core = types.ModuleType("fritzconnection.core")
        exceptions = types.ModuleType("fritzconnection.core.exceptions")
        exceptions.FritzAuthorizationError = type("FritzAuthorizationError", (Exception,), {})
        exceptions.FritzSecurityError = type("FritzSecurityError", (Exception,), {})
        with patch.dict(sys.modules, {
            PKG: package,
            "fritzconnection": fritz,
            "fritzconnection.core": core,
            "fritzconnection.core.exceptions": exceptions,
        }):
            cls.xml = importlib.import_module(f"{PKG}.wlan_xml")
            cls.wlan = importlib.import_module(f"{PKG}.wlan_details")
            cls.raw = importlib.import_module(f"{PKG}.repeater_raw_store")
            cls.diagnostics = importlib.import_module(f"{PKG}.repeater_raw_diagnostics")

    def test_existing_namespaced_wlan_values_unchanged(self):
        expected = {
            MAC: {
                "wifi_speed_mbps": 433,
                "wifi_speed_rx_mbps": 216,
                "wifi_frequency_band_mhz": 5000,
                "wifi_channel": 104,
                "wifi_channel_width": 80,
                "wifi_guest": False,
            },
        }
        for payload in (WLAN_XML, WLAN_XML.encode("utf-8")):
            with self.subTest(payload_type=type(payload)):
                self.assertEqual(self.wlan.parse_wlan_list(payload), expected)

    def test_empty_wlan_list(self):
        self.assertEqual(self.wlan.parse_wlan_list("<List/>"), {})

    def test_benign_doctype_remains_compatible(self):
        self.assertEqual(self.wlan.parse_wlan_list("<!DOCTYPE List><List/>"), {})

    def test_malformed_xml_retains_parse_error(self):
        with self.assertRaises(self.xml.XMLParseError):
            self.wlan.parse_wlan_list("<List>")

    def test_entity_declaration_is_rejected(self):
        with self.assertRaises(self.xml.XMLParseError):
            self.wlan.parse_wlan_list(ENTITY_XML)

    def test_external_entity_declaration_is_rejected(self):
        xml = '<!DOCTYPE List [<!ENTITY fixture SYSTEM "file:///nonexistent-fixture">]><List>&fixture;</List>'
        with self.assertRaises(self.xml.XMLParseError):
            self.wlan.parse_wlan_list(xml)

    def test_length_limit_for_bytes_and_text(self):
        with patch.object(self.xml, "MAX_WLAN_XML_BYTES", 32):
            for payload in (b" " * 33, " " * 33, "ä" * 17):
                with self.subTest(payload_type=type(payload)):
                    with self.assertRaises(self.xml.XMLParseError):
                        self.xml.parse_wlan_xml(payload)
            self.assertEqual(self.xml.parse_wlan_xml("<List/>").tag, "List")

    def test_diagnostics_preserve_association_when_xml_is_unsafe(self):
        store = self.raw.RepeaterRawStore()
        association = {"NewAssociatedDeviceMACAddress": MAC, "NewX_AVM-DE_Speed": 433}
        store.update("router", {"observed_at": "fixture", "services": {
            "WLANConfiguration1": {
                "GetGenericAssociatedDeviceInfo": [association],
                "WLANDeviceListXML": ENTITY_XML,
            },
            "WLANConfiguration2": {"WLANDeviceListXML": WLAN_XML},
        }})
        snapshot = self.diagnostics.repeater_client_raw_snapshot(store, MAC)
        services = snapshot["repeaters"]["router"]["services"]
        self.assertEqual(services["WLANConfiguration1"], [{
            "source": "GetGenericAssociatedDeviceInfo", "fields": association,
        }])
        self.assertEqual(len(services["WLANConfiguration2"]), 1)
        self.assertEqual(services["WLANConfiguration2"][0]["fields"]["HostName"], "Gerät & Test")
        with self.assertLogs(self.raw.__name__, level="DEBUG") as log:
            self.assertEqual(store.client_values()["router"][MAC]["repeater_tr064_wifi_speed_mbps"], 433)
        self.assertTrue(any("Cached repeater WLAN device list rejected" in message
                            for message in log.output))
        self.assertFalse(any("not allowed" in message for message in log.output))

    def test_oversized_download_does_not_break_next_wlan_instance(self):
        connection = Mock()
        def action(service, operation, **kwargs):
            if operation == "GetInfo":
                return {}
            if operation == "GetTotalAssociations":
                return {"NewTotalAssociations": 0}
            if operation == "X_AVM-DE_GetWLANDeviceListPath" and service in (
                "WLANConfiguration1", "WLANConfiguration2"
            ):
                return {"NewX_AVM-DE_WLANDeviceListPath": "/" + service}
            return {}
        connection.call_action.side_effect = action
        limit = len(WLAN_XML.encode("utf-8")) + 16
        oversized = Mock()
        oversized.read.return_value = b" " * (limit + 1)
        valid = Mock()
        valid.read.return_value = WLAN_XML.encode("utf-8")
        opener = Mock()
        opener.open.side_effect = [nullcontext(oversized), nullcontext(valid)]
        with patch.object(self.wlan, "FritzConnection", return_value=connection), \
             patch.object(self.wlan, "build_opener", return_value=opener), \
             patch.object(self.wlan, "MAX_WLAN_XML_BYTES", limit), \
             patch.object(self.xml, "MAX_WLAN_XML_BYTES", limit):
            result = self.wlan.fetch_wlan_devices("router", "fixture", "fixture")
        oversized.read.assert_called_once_with(limit + 1)
        valid.read.assert_called_once_with(limit + 1)
        self.assertNotIn("wlan_configuration_1", result[MAC])
        self.assertEqual(result[MAC]["wlan_configuration_2"]["wifi_speed_mbps"], 433)

    def test_wlan_authentication_errors_still_propagate(self):
        connection = Mock()
        def action(service, operation, **kwargs):
            if operation == "X_AVM-DE_GetWLANDeviceListPath":
                return {"NewX_AVM-DE_WLANDeviceListPath": "/fixture"}
            return {}
        connection.call_action.side_effect = action
        opener = Mock()
        opener.open.side_effect = HTTPError("http://router/fixture", 401, "Rejected", None, None)
        with patch.object(self.wlan, "FritzConnection", return_value=connection), \
             patch.object(self.wlan, "build_opener", return_value=opener):
            with self.assertRaises(self.wlan.FritzAuthorizationError):
                self.wlan.fetch_wlan_devices("router", "fixture", "fixture")
        opener.open.assert_called_once()


if __name__ == "__main__":
    unittest.main()
