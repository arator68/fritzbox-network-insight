"""Home Assistant integration for FRITZ!Box Network Insight."""
from __future__ import annotations

from pathlib import Path
from homeassistant.components.http import StaticPathConfig

import logging
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant, SupportsResponse
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .card_resources import async_register_card_resources, async_remove_card_resources
from .startup_diagnostics import StartupDiagnostics
from .router_device import migrate_router_device, router_mac, router_display_name
from .coordinator import FritzBoxDataUpdateCoordinator
from .device_diagnostics import device_details_snapshot
from .discovery.switch_monitoring import async_switch_monitoring_diagnostics
from .discovery.rmon import async_rmon_diagnostics
from .discovery.resource_diagnostics import async_resource_diagnostics
from .fritzbox_client import FritzBoxClient
from .dns_monitor_coordinator import DnsMonitoringCoordinator
from .mac_vendor import preload_mac_vendor_registry
from .repeater_raw_diagnostics import repeater_client_raw_snapshot
from .repeater_auth import RepeaterAuthGuard
from .topology.view_model import build_topology_view
from .network_center_view import build_network_center
from .network_center_publication import async_register_network_center
from .network_health_publication import async_register_network_health, HEALTH_HUB
from .rmon_publication import async_register_rmon, RMON_HUB
from .router_monitor_publication import async_register_router_monitor, ROUTER_MONITOR_HUB

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BUTTON]


def _network_center_entries(coordinators):
    """List loaded instances without exposing credentials or scanning the network."""
    entries = []
    for entry_id, coordinator in coordinators.items():
        entry = coordinator.entry
        mac = router_mac(coordinator, entry)
        model = router_display_name(coordinator, entry, mac) if mac else None
        title = entry.title or str(entry.data.get(CONF_HOST) or entry_id)
        label = f"{model} ({title})" if model and model != title else model or title
        entries.append({"entry_id": entry_id, "label": label})
    return sorted(entries, key=lambda item: (item["label"].casefold(), item["entry_id"]))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up the FRITZ!Box connection and its sensor platform."""
    startup = StartupDiagnostics()
    startup.mark("client_and_coordinator")
    client = FritzBoxClient(
        entry.data[CONF_HOST],
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
    )
    coordinator = FritzBoxDataUpdateCoordinator(hass, client, entry)

    coordinator.startup_diagnostics = startup
    startup.mark("load_stored_data")
    await coordinator.async_load_discovery_summaries()
    await coordinator.async_load_identifications()
    await coordinator.async_load_topology()
    await coordinator.async_load_fdb_topology()
    await coordinator.async_load_switch_port_telemetry()
    await coordinator.async_load_port_history()
    await coordinator.repeater_auth.async_sync(entry.options)
    # IEEE vendor CSV must be read outside the HA event loop.
    startup.mark("mac_vendor_registry")
    await hass.async_add_executor_job(preload_mac_vendor_registry)

    startup.mark("first_refresh")
    startup.begin_refresh()
    startup.expect_follow_up()
    coordinator._startup_basis_only = True
    coordinator._startup_needs_full_refresh = True
    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryAuthFailed:
        # Preserve the authentication failure so Home Assistant can start reauth.
        raise
    except Exception as err:
        # DataUpdateCoordinator wraps connection failures as UpdateFailed.
        _LOGGER.warning(
            "Initial FRITZ!Box host scan failed; setup will be retried: %s", err
        )
        raise ConfigEntryNotReady(
            "Could not complete the initial FRITZ!Box host scan"
        ) from err

    finally:
        coordinator._startup_basis_only = False
        startup.end_refresh()

    startup.mark("register_services_and_card")
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    # Serve the standalone, read-only Lovelace cards.
    if not hass.data.get("_fritzbox_network_insight_map_registered"):
        card_path = Path(__file__).parent / "www" / "fritz-network-insight-map-card.js"
        await hass.http.async_register_static_paths([
            StaticPathConfig(
                "/fritzbox_network_insight/fritz-network-insight-map-card.js",
                str(card_path),
                cache_headers=False,
            ),
            StaticPathConfig(
                "/fritzbox_network_insight/fritz-network-insight-switch-card.js",
                str(card_path.parent / "fritz-network-insight-switch-card.js"),
                cache_headers=False,
            ),
            StaticPathConfig(
                "/fritzbox_network_insight/fritz-network-insight-health-card.js",
                str(card_path.parent / "fritz-network-insight-health-card.js"),
                cache_headers=False,
            ),
            StaticPathConfig(
                "/fritzbox_network_insight/fritz-network-insight-router-card.js",
                str(card_path.parent / "fritz-network-insight-router-card.js"),
                cache_headers=False,
            ),
            *[StaticPathConfig(
                f"/fritzbox_network_insight/translations/{language}.js",
                str(card_path.parent / "translations" / f"{language}.js"),
                cache_headers=False,
            ) for language in ("de", "en", "nl", "it", "fr", "pl", "es")],
        ])
        hass.data["_fritzbox_network_insight_map_registered"] = True

    await async_register_card_resources(hass)


    if not hass.services.has_service(DOMAIN, "switch_monitoring_diagnostics"):
        async def async_switch_monitoring(call):
            """Probe one configured SNMP device, independently of topology."""
            return await async_switch_monitoring_diagnostics(
                hass.data.get(DOMAIN, {}), call.data.get("entry_id"), call.data["mac"]
            )

        hass.services.async_register(
            DOMAIN, "switch_monitoring_diagnostics", async_switch_monitoring,
            schema=vol.Schema({
                vol.Optional("entry_id"): str,
                vol.Required("mac"): str,
            }),
            supports_response=SupportsResponse.ONLY,
        )

    if not hass.services.has_service(DOMAIN, "resource_diagnostics"):
        async def async_resource(call):
            """Probe one configured SNMP device, independently of topology."""
            return await async_resource_diagnostics(
                hass.data.get(DOMAIN, {}), call.data.get("entry_id"), call.data["mac"],
                call.data.get("profile", "standard")
            )

        hass.services.async_register(
            DOMAIN, "resource_diagnostics", async_resource,
            schema=vol.Schema({
                vol.Optional("entry_id"): str,
                vol.Required("mac"): str,
                vol.Optional("profile", default="standard"): vol.In(("standard", "vendor")),
            }),
            supports_response=SupportsResponse.ONLY,
        )

    if not hass.services.has_service(DOMAIN, "rmon_diagnostics"):
        async def async_rmon(call):
            return await async_rmon_diagnostics(
                hass.data.get(DOMAIN, {}), call.data.get("entry_id"), call.data["mac"],
                call.data.get("if_index")
            )

        hass.services.async_register(
            DOMAIN, "rmon_diagnostics", async_rmon,
            schema=vol.Schema({
                vol.Optional("entry_id"): str,
                vol.Optional("if_index"): vol.All(int, vol.Range(min=1, max=2147483647)),
                vol.Required("mac"): str,
            }),
            supports_response=SupportsResponse.ONLY,
        )

    if not hass.services.has_service(DOMAIN, "rmon_cached_history"):
        async def async_cached_rmon(call):
            domain_data = hass.data.get(DOMAIN, {})
            requested = call.data.get("entry_id")
            selected = domain_data.get(requested) if requested else (
                next(iter(domain_data.values())) if len(domain_data) == 1 else None)
            cache = getattr(selected, "rmon_cache", None)
            if cache is None:
                return {"result": "invalid_entry"}
            return cache.snapshot(call.data["mac"], call.data.get("if_index"))

        hass.services.async_register(
            DOMAIN, "rmon_cached_history", async_cached_rmon,
            schema=vol.Schema({
                vol.Optional("entry_id"): str,
                vol.Optional("if_index"): vol.All(int, vol.Range(min=1, max=2147483647)),
                vol.Required("mac"): str,
            }),
            supports_response=SupportsResponse.ONLY,
        )

    if not hass.services.has_service(DOMAIN, "device_details_diagnostics"):
        async def async_device_details_diagnostics(call):
            """Return source-tagged details without adding entities."""
            domain_data = hass.data.get(DOMAIN, {})
            requested = call.data.get("entry_id")
            if requested:
                selected = domain_data.get(requested)
            elif len(domain_data) == 1:
                selected = next(iter(domain_data.values()))
            else:
                selected = None
            if selected is None:
                return {"error": "Specify a valid entry_id (required with multiple entries)"}
            return device_details_snapshot(
                selected.device_details, call.data.get("mac")
            )

        hass.services.async_register(
            DOMAIN, "device_details_diagnostics", async_device_details_diagnostics,
            schema=vol.Schema({
                vol.Optional("entry_id"): str,
                vol.Optional("mac"): str,
            }),
            supports_response=SupportsResponse.ONLY,
        )

    if not hass.services.has_service(DOMAIN, "repeater_client_raw_diagnostics"):
        async def async_repeater_client_raw_diagnostics(call):
            """Return all captured TR-064 fields for one MAC, without polling."""
            domain_data = hass.data.get(DOMAIN, {})
            requested = call.data.get("entry_id")
            if requested:
                selected = domain_data.get(requested)
            elif len(domain_data) == 1:
                selected = next(iter(domain_data.values()))
            else:
                selected = None
            if selected is None:
                return {"error": "Specify a valid entry_id (required with multiple entries)"}
            return repeater_client_raw_snapshot(
                selected.repeater_raw_store,
                call.data["mac"],
                call.data.get("host"),
            )

        hass.services.async_register(
            DOMAIN, "repeater_client_raw_diagnostics",
            async_repeater_client_raw_diagnostics,
            schema=vol.Schema({
                vol.Optional("entry_id"): str,
                vol.Required("mac"): str,
                vol.Optional("host"): str,
            }),
            supports_response=SupportsResponse.ONLY,
        )

    if not hass.services.has_service(DOMAIN, "topology_diagnostics"):
        async def async_topology_diagnostics(call):
            """Return read-only diagnostics from the complete internal graph."""
            domain_data = hass.data.get(DOMAIN, {})
            requested = call.data.get("entry_id")
            selected = (
                domain_data.get(requested)
                if requested
                else next(iter(domain_data.values()), None)
            )
            if selected is None:
                return {"error": "No matching FRITZ!Box Network Insight entry"}
            graph = selected.get_internal_topology_graph()
            return {
                "model_version": graph["model_version"],
                "node_count": graph["node_count"],
                "link_count": graph["link_count"],
                "reachability_count": graph["reachability_count"],
                "fdb_port_group_count": graph["fdb_port_group_count"],
                "fdb_port_groups": graph["fdb_port_groups"],
                "network_segment_count": graph["network_segment_count"],
                "network_segments": graph["network_segments"],
                "downstream_branches": graph["downstream_branches"],
                "downstream_branch_count": graph["downstream_branch_count"],
                "graph_branches": graph["graph_branches"],
                "graph_branch_count": graph["graph_branch_count"],
                "lan_port_memberships": graph["lan_port_memberships"],
                "lan_port_membership_count": graph["lan_port_membership_count"],
                "physical_link_candidates": graph["physical_link_candidates"],
                "physical_link_candidate_count": graph["physical_link_candidate_count"],
                "port_history": graph["port_history"],
                "port_history_count": graph["port_history_count"],
                "device_connections": graph["device_connections"],
                "device_connection_count": graph["device_connection_count"],
                "mesh_lan_observation_count": graph["mesh_lan_observation_count"],
                "mesh_lan_observations": graph["mesh_lan_observations"],
                "wlan_attachment_count": graph["wlan_attachment_count"],
                "conflict_count": graph["conflict_count"],
                "links": [
                    {
                        "source_mac": link["source_mac"],
                        "target_mac": link["target_mac"],
                        "medium": link["medium"],
                        "evidence": link["evidence"],
                        "state": link["state"],
                        "source_port": link["details"].get("source_port_id")
                            or link["details"].get("source_interface"),
                        "target_port": link["details"].get("target_port_id")
                            or link["details"].get("target_interface"),
                        "corroborated_by_avm": bool(link.get("corroboration")),
                    }
                    for link in graph["links"]
                ],
                "wlan_attachments": graph["wlan_attachments"],
                "conflicts": graph["conflicts"],
                "note": "Only LLDP confirms direct LAN cables; AVM LAN and FDB are observations.",
            }

        hass.services.async_register(
            DOMAIN, "topology_diagnostics", async_topology_diagnostics,
            supports_response=SupportsResponse.ONLY,
        )
    if not hass.services.has_service(DOMAIN, "network_center_entries"):
        async def async_network_center_entries(call):
            return {"entries": _network_center_entries(hass.data.get(DOMAIN, {}))}

        hass.services.async_register(
            DOMAIN, "network_center_entries", async_network_center_entries,
            schema=vol.Schema({}),
            supports_response=SupportsResponse.ONLY,
        )

    if not hass.services.has_service(DOMAIN, "topology_view"):
        async def async_topology_view(call):
            """Return map-ready nodes and evidence-labeled relations."""
            domain_data = hass.data.get(DOMAIN, {})
            requested = call.data.get("entry_id")
            if requested:
                selected = domain_data.get(requested)
            elif len(domain_data) == 1:
                selected = next(iter(domain_data.values()))
            else:
                selected = None
            if selected is None:
                return {"error": "Specify a valid entry_id (required with multiple entries)"}
            view = build_topology_view(selected.get_internal_topology_graph())
            registry = er.async_get(hass)
            hosts = selected.data or {}
            entity_ids = {
                mac: registry.async_get_entity_id(
                    "sensor", DOMAIN, f"host_{mac.replace(':', '').lower()}_status"
                )
                for mac in hosts
            }
            router = router_mac(selected, selected.entry)
            names = {router: router_display_name(selected, selected.entry, router)} if router else {}
            view["network_center"] = build_network_center(
                hosts, selected.get_combined_topology_snapshot(),
                selected.device_details, selected.mesh_topology,
                entity_ids=entity_ids, router_names=names,
            )
            return view

        hass.services.async_register(
            DOMAIN, "topology_view", async_topology_view,
            schema=vol.Schema({vol.Optional("entry_id"): str}),
            supports_response=SupportsResponse.ONLY,
        )
    _LOGGER.info(
        "FRITZ!Box Network Insight initialized for %s with %d device(s)",
        entry.data[CONF_HOST],
        len(coordinator.data or {}),
    )
    startup.mark("setup_platforms")
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    startup.mark("router_migration_and_listener")
    migrated = migrate_router_device(hass, coordinator, entry)
    if migrated:
        _LOGGER.info("Moved %d central router entities to physical FRITZ!Box device", migrated)
    # Independent optional DNS checks; no network work during entry setup.
    coordinator.dns_monitoring = DnsMonitoringCoordinator(hass, entry)
    async_register_network_center(hass, coordinator)
    async_register_rmon(hass, coordinator)
    async_register_router_monitor(hass, coordinator)
    await async_register_network_health(hass, coordinator)
    entry.async_create_background_task(
        hass, coordinator.dns_monitoring.async_refresh(), f"{DOMAIN}_dns_initial",
        eager_start=False,
    )
    previous_options = dict(entry.options)
    previous_data = dict(entry.data)

    async def options_updated(hass: HomeAssistant, updated_entry: ConfigEntry) -> None:
        nonlocal previous_options, previous_data
        current = dict(updated_entry.options)
        previous = previous_options
        previous_options = current
        data_changed = previous_data != updated_entry.data
        previous_data = dict(updated_entry.data)
        await coordinator.repeater_auth.async_sync(current)
        if data_changed:
            hass.config_entries.async_schedule_reload(updated_entry.entry_id)
            return
        if {k: v for k, v in previous.items() if k not in {"snmp_devices", "icmp_devices", "icmp_mode", "icmp_priority_devices", "icmp_priority_interval", "port_status_devices", "resource_devices"}} != {
            k: v for k, v in current.items() if k not in {"snmp_devices", "icmp_devices", "icmp_mode", "icmp_priority_devices", "icmp_priority_interval", "port_status_devices", "resource_devices"}
        }:
            await hass.config_entries.async_reload(updated_entry.entry_id)
        elif previous.get("snmp_devices") != current.get("snmp_devices"):
            coordinator._snmp_last_attempt = 0.0
            coordinator.snmp_dispatch.request_periodic("topology")
        if (previous.get("icmp_priority_devices") != current.get("icmp_priority_devices")
                or previous.get("icmp_priority_interval") != current.get("icmp_priority_interval")):
            await coordinator.priority_icmp.async_configure()
        if (previous.get("resource_devices") != current.get("resource_devices")
                or previous.get("snmp_devices") != current.get("snmp_devices")):
            resources = getattr(coordinator, "resource_monitoring_coordinator", None)
            if resources is not None:
                resources.targets_changed()

    entry.async_on_unload(entry.add_update_listener(options_updated))
    await coordinator.priority_icmp.async_configure()
    startup.finish()
    _LOGGER.info("FRITZ!Box Network Insight setup timing: %s", startup.snapshot())
    # Config-entry-owned background work does not delay HA startup and is
    # cancelled by HA on unload. Use the normal coordinator refresh path.
    entry.async_create_background_task(
        hass, coordinator.async_refresh(), f"{DOMAIN}_startup_follow_up",
        eager_start=False,
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the configured integration entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)
        if coordinator is not None:
            await coordinator.priority_icmp.async_close()
            await coordinator.snmp_dispatch.close()
        health_hub = hass.data.get(HEALTH_HUB)
        if health_hub is not None:
            await health_hub.async_remove(entry.entry_id)
        hub = hass.data.get("_fritzbox_network_insight_network_center_hub")
        if hub is not None:
            hub.remove(entry.entry_id)
        rmon_hub = hass.data.get(RMON_HUB)
        if rmon_hub is not None:
            rmon_hub.remove(entry.entry_id)
        router_hub = hass.data.get(ROUTER_MONITOR_HUB)
        if router_hub is not None:
            router_hub.remove(entry.entry_id)
        domain_data = hass.data.get(DOMAIN)
        if domain_data is not None:
            domain_data.pop(entry.entry_id, None)
            if not domain_data:
                hass.data.pop(DOMAIN, None)
                hass.services.async_remove(DOMAIN, "device_details_diagnostics")
                hass.services.async_remove(DOMAIN, "switch_monitoring_diagnostics")
                hass.services.async_remove(DOMAIN, "resource_diagnostics")
                hass.services.async_remove(DOMAIN, "rmon_diagnostics")
                hass.services.async_remove(DOMAIN, "rmon_cached_history")
                hass.services.async_remove(DOMAIN, "topology_diagnostics")
                hass.services.async_remove(DOMAIN, "repeater_client_raw_diagnostics")
                hass.services.async_remove(DOMAIN, "topology_view")
                hass.services.async_remove(DOMAIN, "network_center_entries")
    return unload_ok



async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete only persistent data owned by the removed config entry.

    Home Assistant handles the entry's entities and devices. Do not remove
    these stores on unload/reload; each key is scoped to this entry ID.
    """
    from homeassistant.helpers.storage import Store

    await RepeaterAuthGuard(hass, entry.entry_id).async_sync({})
    keys = (
        f"{DOMAIN}.repeater_auth.{entry.entry_id}",
        f"{DOMAIN}.identifications.{entry.entry_id}",
        f"{DOMAIN}.topology.{entry.entry_id}",
        f"{DOMAIN}.fdb.{entry.entry_id}",
        f"{DOMAIN}.port_history.{entry.entry_id}",
        f"{DOMAIN}.discovery_results.{entry.entry_id}",
        f"{DOMAIN}.switch_ports.{entry.entry_id}",
        f"{DOMAIN}.dns_identity.{entry.entry_id}",
        f"{DOMAIN}.health_history.{entry.entry_id}",
    )
    await async_remove_card_resources(hass)
    for key in keys:
        await Store(hass, 1, key).async_remove()
    _LOGGER.info("Removed persistent FRITZ!Box Network Insight data for entry %s", entry.entry_id)
