"""Shared documentation URL for native Home Assistant flow descriptions."""

DOCS_URL = "https://github.com/arator68/fritzbox-network-insight/blob/develop/docs/"


def help_placeholders():
    """Use one identical placeholder in every language."""
    return {"help_base_url": DOCS_URL}


def show_help_form(flow, *, step_id, description_placeholders=None, **kwargs):
    """Keep all native form arguments and existing description placeholders."""
    return flow.async_show_form(
        step_id=step_id,
        description_placeholders={
            **(description_placeholders or {}),
            **help_placeholders(),
        },
        **kwargs,
    )
