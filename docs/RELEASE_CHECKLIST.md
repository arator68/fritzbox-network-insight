# Release checklist – 0.6.0

Status: **candidate preparation, not published** (2026-12-11). [Previous 0.5.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/1934dedab4450dbbe82dd8c435cbaac409feb562/docs/RELEASE_CHECKLIST.md).

## Frozen baseline

- develop 2827e737e05293d4d8cfe4a628dda1366dac24a8; validated feature source 2b7248ba0a93f14e746d71faffaf46230761bf6b (0.6.0-dev.2411). Only documentation differs from that source.
- Main 1934dedab4450dbbe82dd8c435cbaac409feb562 is an ancestor (52 commits ahead, zero behind).
- Develop Validate 48736211163 and HACS Validation 48736211093 successful.
- No new runtime features, dependency changes or entity removal in candidate preparation; manifest version, help links and documentation only. PR #120 excluded, faster WAN refresh deferred.

## Development evidence (11 December)

- [x] Scheduler: 4884.83 s observation; 518/518 started successful; six expired before start (one live-port, five event topology); two missed RMON ticks; 16.43% occupancy; max 29.98/45 s; no pending, overdue, stalled or draining worker. Periodic sources report zero errors.
- [x] Health screenshots: 7/7 infrastructure online, 2/2 FDB, 3 weak WLAN warnings, 54/55 measurement coverage, no topology conflicts, port errors, stability warnings or high RMON utilization reported. Known incomplete SNMP/ICMP observations retained, not treated as success.
- [x] Recorder read-only check: 6288 host status rows in last hour; zero rows with each excluded attribute (wlan_details, ha_registry, registry_identity_sources). Database 10.523 GiB allocated, 690.59 MiB reusable, 9.848 GiB occupied, 24.5 GiB filesystem available. No database changes.
- [x] Filtered core logs: one fritzconnection INFO for unavailable repeater igddesc.xml; no matching errors in supplied output. Not an exhaustive log audit.
- [x] Template reports 1123 integration entity IDs and 1123 expanded states not unavailable; unknown states not separately counted. Complete registry identity comparison and disabled entries not verified.
- [x] Holographic layout, animation/glow, detail fit, status and WAN rates practically tested. WAN rate changes delayed; maintainer accepts existing cadence. WAN disconnect/failure transitions covered by automated tests, not independently reproduced.
- [ ] Exact installed dev tag before candidate installation to be explicitly confirmed; latest tested source is 2411.
- [ ] Separate fresh installation, exhaustive registry comparison and long-duration candidate monitoring not performed; record accepted limitations.

## Candidate gates

- [ ] Verify candidate diff limited to release metadata/help/docs; exact candidate Validate and HACS pass; installable candidate artifact built.
- [ ] Confirm backup and rollback readiness; retain existing integration entry, registry and resources.
- [ ] Install inner candidate ZIP manually and restart; confirm version 0.6.0, scheduler, logs, entity count/availability and Recorder exclusions.
- [ ] Verify Classic and Holographic maps, status/traffic, Switch Monitor resource/history modes, Network Health, help links and preserved configuration.
- [ ] Record practical results and obtain explicit maintainer approval before merging to main.

## Stable publication

1. Merge approved release branch into main; confirm tree matches validated candidate (except documented evidence).
2. Confirm successful Validate and HACS on exact main commit.
3. On main manually run Validate with stable_version = 0.6.0; review draft, immutable tag and installable asset.
4. Publish as regular latest release only after maintainer approval. Confirm Marketplace with pre-releases disabled, installation/restart/log.
5. Preserve rollback assets; never move a published tag.
6. Back-merge stable changes into develop with next manifest base 0.7.0-dev.1 and development help URLs in one atomic ref update.

Catalog inclusion is separate and not claimed before acceptance.
