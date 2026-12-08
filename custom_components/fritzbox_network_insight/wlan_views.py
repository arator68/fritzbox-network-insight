"""Published WLAN sensor observations, built once per host snapshot.

No I/O, no new measurement rules, and no topology inference beyond the
existing source-aware WLAN projection helpers.
"""
from .wlan_device_attributes import wlan_details_attribute
from .wlan_metric_sensors import WLAN_METRICS, metric_observation
from .wlan_connection_metadata import connection_metadata


class PublishedWlanViews:
    def __init__(self):
        self._published = (None, None, None, {})

    def publish(self, hosts, details_by_mac, mesh_topology):
        views = {}
        for mac, host in hosts.items():
            details = details_by_mac.get(mac)
            rows = wlan_details_attribute(details, host.get("interface_type"))
            if not rows and details is None:
                continue
            metrics = {}
            if host.get("active") is True:
                metrics = {key: observation for key in WLAN_METRICS
                           if (observation := metric_observation(rows, key)) is not None}
            metadata = connection_metadata(mac, host, details, hosts, mesh_topology)
            views[mac] = {"rows": rows, "metrics": metrics, "metadata": metadata}
        # Replace the entire projection, including removed/changed MACs.
        self._published = (hosts, details_by_mac, mesh_topology, views)

    def view(self, mac):
        return self._published[3].get(mac, {})

    def for_snapshot(self, hosts, details_by_mac, mesh_topology):
        """Return views only for the exact successfully published input batch."""
        published_hosts, published_details, published_mesh, views = self._published
        if (hosts is published_hosts and details_by_mac is published_details
                and mesh_topology is published_mesh):
            return views
        return None
