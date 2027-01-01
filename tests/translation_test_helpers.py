"""Resolve Hassfest-only references for tests of the shipped translations."""

REFERENCE_PREFIX = "[%key:component::fritzbox_network_insight::"


def resolve_source_strings(source):
    """Expand local, single-level references without altering the input catalog."""
    def resolve(value):
        if isinstance(value, dict):
            return {key: resolve(child) for key, child in value.items()}
        if not isinstance(value, str):
            raise ValueError(f"Unexpected translation value: {value!r}")
        if value.startswith(REFERENCE_PREFIX):
            if not value.endswith("%]"):
                raise ValueError(f"Invalid translation reference: {value}")
            target = source
            for key in value[len(REFERENCE_PREFIX):-2].split("::"):
                if not isinstance(target, dict) or key not in target:
                    raise ValueError(f"Unknown translation reference: {value}")
                target = target[key]
            if not isinstance(target, str) or "[%key:" in target:
                raise ValueError(f"Reference must point directly to a literal: {value}")
            return target
        if "[%key:" in value:
            raise ValueError(f"Unsupported translation reference: {value}")
        return value

    return resolve(source)
