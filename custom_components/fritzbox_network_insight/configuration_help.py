"""Contextual documentation links for native Home Assistant flow descriptions."""

from urllib.parse import quote

DOCS_URL = "https://github.com/arator68/fritzbox-network-insight/blob/develop/docs/"
_CHAPTERS = {
    "init": ("", ""),
    "fritzbox": ("fritzbox-verbindung", "fritzbox-connection"),
    "repeaters": ("repeater-verwalten", "manage-repeaters"),
    "snmp": ("snmp-geräte-verwalten", "manage-snmp-devices"),
    "icmp": ("icmp-statusprüfung", "icmp-presence-checks"),
    "port_status": ("lan-port-statusprüfung", "lan-port-presence-checks"),
    "troubleshooting": ("fehlerbehebung", "troubleshooting"),
}
_STEP_CHAPTERS = {
    "user": "fritzbox",
    "init": "init",
    "fritzbox": "fritzbox",
    "repeaters": "repeaters",
    "repeater_edit": "repeaters",
    "repeater_discovery": "repeaters",
    "repeater_target": "repeaters",
    "repeater_test": "repeaters",
    "repeater_test_failed": "troubleshooting",
    "snmp": "snmp",
    "snmp_edit": "snmp",
    "snmp_target": "snmp",
    "snmp_test": "snmp",
    "snmp_test_failed": "troubleshooting",
    "icmp": "icmp",
    "icmp_devices": "icmp",
    "port_status": "port_status",
}


def help_placeholders(step_id):
    """Supply both languages; the frontend's translation selects its own URL."""
    de, en = _CHAPTERS[_STEP_CHAPTERS[step_id]]

    def url(filename, anchor):
        return DOCS_URL + filename + ("#" + quote(anchor, safe="") if anchor else "")

    return {
        "help_url_de": url("CONFIGURATION.de.md", de),
        "help_url_en": url("CONFIGURATION.md", en),
    }


def show_help_form(flow, *, step_id, description_placeholders=None, **kwargs):
    """Keep all native form arguments and existing description placeholders."""
    return flow.async_show_form(
        step_id=step_id,
        description_placeholders={
            **(description_placeholders or {}),
            **help_placeholders(step_id),
        },
        **kwargs,
    )
