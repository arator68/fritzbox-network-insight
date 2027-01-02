"""Register the integration's Lovelace card resources."""
from __future__ import annotations

import logging
from urllib.parse import urlsplit

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
CARD_URLS = tuple(
    f"/{DOMAIN}/fritz-network-insight-{name}-card.js"
    for name in ("map", "switch", "health", "router")
)


def _path(url: str) -> str:
    """Ignore cache-busting query strings, but not external origins."""
    parts = urlsplit(url)
    return parts.path if not parts.scheme and not parts.netloc else ""


async def async_register_card_resources(hass: HomeAssistant) -> None:
    """Add missing resources without changing existing user entries."""
    try:
        from homeassistant.components.lovelace.const import LOVELACE_DATA
        from homeassistant.components.lovelace.resources import ResourceStorageCollection

        data = hass.data.get(LOVELACE_DATA)
        resources = getattr(data, "resources", None)
        if not isinstance(resources, ResourceStorageCollection):
            return
        await resources.async_get_info()
        store = Store(hass, 1, f"{DOMAIN}.card_resources")
        owned = await store.async_load() or {}
        existing = {_path(item["url"]) for item in resources.async_items()
                    if item.get("type") == "module"}
        for url in CARD_URLS:
            if url in existing:
                continue
            item = await resources.async_create_item({"url": url, "res_type": "module"})
            owned[url] = item["id"]
            await store.async_save(owned)
    except Exception:
        _LOGGER.warning("Could not register Lovelace card resources", exc_info=True)


async def async_remove_card_resources(hass: HomeAssistant) -> None:
    """Remove only resources created by this integration."""
    try:
        from homeassistant.components.lovelace.const import LOVELACE_DATA
        from homeassistant.components.lovelace.resources import ResourceStorageCollection

        data = hass.data.get(LOVELACE_DATA)
        resources = getattr(data, "resources", None)
        if not isinstance(resources, ResourceStorageCollection):
            return
        await resources.async_get_info()
        store = Store(hass, 1, f"{DOMAIN}.card_resources")
        owned = await store.async_load() or {}
        for item in resources.async_items():
            url = _path(item["url"])
            if url in CARD_URLS and owned.get(url) == item["id"] and item.get("type") == "module":
                await resources.async_delete_item(item["id"])
        await store.async_remove()
    except Exception:
        _LOGGER.warning("Could not remove Lovelace card resources", exc_info=True)
