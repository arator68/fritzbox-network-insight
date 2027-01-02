## Summary / Zusammenfassung

What changed and why? / Was wurde geändert und warum?

## Related issues / Zugehörige Issues

Link relevant issues (use closing keywords only if the issue is fully resolved).

## Verification / Prüfung

Describe the tests and results. Note any manual or hardware-dependent validation that is still outstanding.

## Checklist

- [ ] The change is focused; unrelated changes are excluded.
- [ ] Relevant tests and regression tests pass, or their limitations are documented.
- [ ] Existing entity/device identities and compatibility are preserved.
- [ ] Topology decisions remain in the backend; the frontend only renders provided data. LLDP, FDB reachability and AVM Mesh evidence are not conflated.
- [ ] No fabricated data, sensitive information, live credentials or private network fixtures are included.
- [ ] Relevant documentation and all supported translations are updated where applicable.
- [ ] CI results have been reviewed before merging.
- [ ] No stable release is published without maintainer approval.

See [contribution guidelines](https://github.com/arator68/fritzbox-network-insight/blob/main/CONTRIBUTING.md) and [code of conduct](https://github.com/arator68/fritzbox-network-insight/blob/main/CODE_OF_CONDUCT.md).
