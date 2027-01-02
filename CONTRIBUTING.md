# Contributing to FRITZ!Box Network Insight

Thank you for helping improve this Home Assistant integration. Bug reports, reproducible diagnostics, translations, documentation and tests are welcome in English or German.

## Workflow

1. Check existing issues and use the relevant [issue template](https://github.com/arator68/fritzbox-network-insight/issues/new/choose).
2. For functional changes, start from `develop` using a focused `feature/*` or `fix/*` branch. Open a pull request against `develop`; review and test before merging.
3. Keep `main` for stable releases. Stable releases require explicit maintainer approval. Documentation-only changes needed on the default branch may be reviewed separately against `main`.
4. Explain changes, link related issues and document test results. Never publish a stable release simply to test a change.

## Architecture and data integrity

- MAC address is the primary stable device identifier; IP addresses and names may change. Preserve existing entity IDs and device identities on updates and migrations.
- Keep discovery, evidence processing, topology resolution, entity management and UI presentation separate.
- Resolve network topology centrally in the integration. Cards must render backend data and must not invent connections or perform independent topology inference.
- Distinguish direct LLDP neighbours, FDB reachability through a port, and AVM Mesh observations. Keep the evidence source visible, handle incomplete or conflicting data conservatively, and do not present reachability as confirmed direct cabling.
- Do not invent missing values, declare unknown devices offline from a single missing observation, or use switch-port rates for WLAN clients.
- Add regression coverage for corrected issues, including incomplete discovery, cascaded switches, wired repeaters, identity matching and topology stability.
- Keep internal state values language-independent. Maintain the seven supported languages (de, en, nl, it, fr, pl, es) for relevant UI and entity changes.
- Use synthetic fixtures only. Do not publish real network identifiers, credentials or private logs.

## Validation

Use Python 3.12 for the repository's standalone test suite:

```sh
python -m pip install defusedxml==0.7.1
python -m unittest discover -s tests -v
```

Check changed JavaScript with `node --check path/to/file.js`. Review the repository's GitHub Actions validation results and relevant HACS/security checks. For hardware-dependent or UI changes, test on a real Home Assistant installation where practical and state which cases were verified and which remain untested.

## Community

Read the [code of conduct](CODE_OF_CONDUCT.md), [security policy](SECURITY.md) and [accessibility statement](ACCESSIBILITY.md). For security issues, use private vulnerability reporting, not public issues.

## Deutsch

Funktionsänderungen bitte über einen Feature- oder Fix-Branch auf Basis von `develop` vorbereiten, mit Regressionstests absichern und per Pull Request prüfen. Die Topologie stammt ausschließlich aus der Integration; Karten visualisieren die gelieferten Daten. Keine erfundenen Daten, keine echten Zugangsdaten in Tests und keine stabile Veröffentlichung ohne ausdrückliche Freigabe.
