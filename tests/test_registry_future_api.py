"""Regression coverage for HA's single-owner device registry after legacy API removal."""
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_registry_future_api_test"
package = types.ModuleType(PKG)
package.__path__ = [str(ROOT)]
sys.modules[PKG] = package
cleanup = importlib.import_module(PKG + ".device_cleanup")
registry_helpers = importlib.import_module(PKG + ".discovery.ha_registry")
NS = types.SimpleNamespace
DOMAIN = cleanup.DOMAIN
ENTRY = "network-insight"
MAC = "D8:3A:DD:BA:FD:84"
IDENTIFIER = (DOMAIN, MAC)
CONNECTION = ("mac", MAC)


class ModernRegistryLookupTests(unittest.TestCase):
    def test_identifier_without_legacy_method(self):
        registry = NS(async_get_device_by_identifier=Mock(return_value="owned"))
        self.assertEqual(registry_helpers.own_device(registry, ENTRY, identifier=IDENTIFIER), "owned")
        registry.async_get_device_by_identifier.assert_called_once_with(IDENTIFIER, ENTRY)

    def test_connection_without_legacy_method(self):
        registry = NS(async_get_device_by_connection=Mock(return_value="owned"))
        self.assertEqual(registry_helpers.own_device(registry, ENTRY, connection=CONNECTION), "owned")
        registry.async_get_device_by_connection.assert_called_once_with(CONNECTION, ENTRY)

    def test_modern_not_found_does_not_fall_back_unscoped(self):
        registry = NS(async_get_device_by_identifier=Mock(return_value=None),
                      async_get_device_by_connection=Mock(return_value=None))
        self.assertIsNone(registry_helpers.own_device(registry, ENTRY, identifier=IDENTIFIER))
        self.assertIsNone(registry_helpers.own_device(registry, ENTRY, connection=CONNECTION))

    def test_legacy_identifier_and_connection_remain_supported(self):
        registry = NS(async_get_device=Mock(return_value="legacy"))
        self.assertEqual(registry_helpers.own_device(registry, ENTRY, identifier=IDENTIFIER), "legacy")
        registry.async_get_device.assert_called_once_with(identifiers={IDENTIFIER})
        registry.async_get_device.reset_mock()
        self.assertEqual(registry_helpers.own_device(registry, ENTRY, connection=CONNECTION), "legacy")
        registry.async_get_device.assert_called_once_with(connections={CONNECTION})


class ModernDevice:
    """Single-owner device exposing no legacy ownership set."""
    id = "modern-device"
    identifiers = {IDENTIFIER}

    def __init__(self, owner=ENTRY, *, composite=False):
        self.config_entry_id = owner
        self.is_composite_device = composite


class ModernRegistryCleanupTests(unittest.TestCase):
    def run_cleanup(self, device, rows=(), children=()):
        rows = list(rows)
        entity_registry = NS(async_remove=Mock(
            side_effect=lambda entity_id: rows.__setitem__(
                slice(None), [row for row in rows if row.entity_id != entity_id])))
        # Deliberately omit the deprecated mutation path entirely.
        device_registry = NS(async_get=lambda device_id: device,
                             async_remove_device=Mock())
        er = NS(async_get=lambda hass: entity_registry,
                async_entries_for_config_entry=lambda reg, entry: [
                    row for row in rows if row.config_entry_id == entry],
                async_entries_for_device=lambda reg, device_id, **kwargs: [
                    row for row in rows if row.device_id == device_id])
        dr = NS(async_get=lambda hass: device_registry,
                async_entries_for_config_entry=lambda reg, entry: [device],
                async_entries_for_parent_device=lambda reg, device_id: list(children))
        helpers = types.ModuleType("homeassistant.helpers")
        helpers.entity_registry, helpers.device_registry = er, dr
        with patch.dict(sys.modules, {"homeassistant": types.ModuleType("homeassistant"),
                                      "homeassistant.helpers": helpers}):
            cleanup.remove_owned_registry_entries(None, ENTRY, {MAC})
        return entity_registry, device_registry, rows

    def test_owned_device_can_be_removed_without_legacy_mutation(self):
        owned = NS(platform=DOMAIN, config_entry_id=ENTRY, device_id=ModernDevice.id,
                   unique_id="host_d83addbafd84_status", entity_id="sensor.owned")
        entities, devices, rows = self.run_cleanup(ModernDevice(), [owned])
        entities.async_remove.assert_called_once_with("sensor.owned")
        devices.async_remove_device.assert_called_once_with(ModernDevice.id)
        self.assertEqual(rows, [])

    def test_foreign_owner_is_not_removed(self):
        entities, devices, _ = self.run_cleanup(ModernDevice("other-integration"))
        entities.async_remove.assert_not_called()
        devices.async_remove_device.assert_not_called()

    def test_composite_is_not_removed(self):
        _, devices, _ = self.run_cleanup(ModernDevice(composite=True))
        devices.async_remove_device.assert_not_called()

    def test_device_with_remaining_foreign_entity_is_not_removed(self):
        foreign = NS(platform="other", config_entry_id="other-integration",
                     device_id=ModernDevice.id, unique_id="external", entity_id="sensor.foreign")
        entities, devices, rows = self.run_cleanup(ModernDevice(), [foreign])
        entities.async_remove.assert_not_called()
        devices.async_remove_device.assert_not_called()
        self.assertEqual(rows, [foreign])

    def test_device_with_child_is_not_removed(self):
        _, devices, _ = self.run_cleanup(ModernDevice(), children=[NS(id="child")])
        devices.async_remove_device.assert_not_called()


if __name__ == "__main__":
    unittest.main()
