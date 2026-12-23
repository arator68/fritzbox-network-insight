"""Bounded XML parsing shared by the optional AVM WLAN readers."""
from __future__ import annotations

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

# Generous ceiling for the WLAN association lists. Raw repeater snapshots
# retain their existing, smaller download limit.
MAX_WLAN_XML_BYTES = 8 * 1024 * 1024
XMLParseError = ElementTree.ParseError


def parse_wlan_xml(xml: str | bytes):
    """Parse WLAN XML without entity declarations or external references."""
    if len(xml) > MAX_WLAN_XML_BYTES or (
        isinstance(xml, str) and len(xml.encode("utf-8")) > MAX_WLAN_XML_BYTES
    ):
        raise XMLParseError("WLAN XML exceeds the size limit")
    try:
        # Keep benign document-type declarations compatible with older devices.
        # Neither entity declarations nor external references are permitted.
        return ElementTree.fromstring(
            xml, forbid_entities=True, forbid_external=True
        )
    except DefusedXmlException as err:
        # Preserve the ParseError contract for existing optional readers.
        raise XMLParseError("Unsafe WLAN XML") from err
