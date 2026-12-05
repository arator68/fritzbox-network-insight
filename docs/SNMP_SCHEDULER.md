# Central SNMP scheduler / Zentraler SNMP-Scheduler

Status: Phase 4 — automatic RMON cache reads connected to dispatch; code CI green, practical validation pending.
Scope: FRITZ!Box Network Insight, development branch. Existing public behavior and evidence rules remain authoritative. PR #98 (switch monitoring reachability) and PR #99 (clear health history) are independent; integrate their approved changes before final scheduler testing.

## Motivation / Ausgangslage

Independent periodic topology, switch-monitoring and RMON callers share a lock. A monitoring cycle may be deferred even when the lock is free because topology is due. In the practical observation on 5 December 2026, both monitored switches had 126 observed updates and 8 deferred_snmp_busy updates each (8 common deferred cycles, approximately 6% of recorded updates). Most consecutive deferrals were approximately five minutes apart. Exact lock occupancy during those events was not measured.

Recorded sample (seconds, anonymized):
- Four configured topology targets: 0.585, 2.573 (failed), 2.766 and 5.787. Sequential total 11.711; two fixed batches of two, estimated 8.360 excluding application overhead.
- Two monitoring targets: 5.525 and 4.049; parallel estimated 5.525, sequential 9.574.
- RMON batch: 9 of 9 jobs completed in 5.820; 14 cached port histories existed, not all were due in this sample.
- Illustrative combined workload: 19.705 s with existing two-target concurrency, 27.105 s if all targets sequential. These are sums of different observed runs, not measured end-to-end scheduler times or worst-case guarantees.
- One topology target had Q-BRIDGE column timeouts followed by successful alternative FDB reads. Do not change FDB acceptance or timeout policy to hide scheduling problems.

## Scope and invariants / Geltungsbereich und Grundregeln

One dispatcher per active configuration entry owns scheduled SNMP execution. One logical operation group at a time; at most two distinct eligible targets within a group, and no competing operations for the same target. Cross-entry duplicate SNMP endpoints must also be serialized (or explicitly rejected) through a shared endpoint ownership guard; do not assume configuration entries are mutually exclusive. Preserve target validation, credential separation, MAC identity, unique current address checks, existing port and topology evidence, raw observations, counter continuity, status resolution, entities, translations and stored data. No hardcoded device types, links or local addresses. AVM Mesh remains the topology foundation. No browser-triggered periodic I/O or frontend calculations. TR-064, router metrics, DNS, ICMP and non-SNMP discovery retain independent scheduling and existing semantics.

Keep existing shared lock and worker protections through migration. Remove redundant inter-module locks only after every caller has been routed and cancellation/reload tests demonstrate no overlapping transport activity. A defensive ownership guard can remain.

## Work inventory and due policy

| Job | Existing cadence retained | Existing per-target read budget |
| --- | --- | --- |
| Switch monitoring | 60 s | 30 s |
| Periodic SNMP discovery / LLDP / FDB | 300 s | 15 s |
| Event topology refresh | Existing event eligibility, 60 s minimum retry interval, 300 s retry window | 12 s |
| RMON controls | 900 s | 12 s |
| RMON port history | 300 s per active mapped port | 14 s |
| Live-port presence verification | Existing eligibility and cadence | Existing limits |
| Explicit discovery, diagnostics and RMON reads | On request | Existing limits |

The dispatcher must inventory actual call sites before migration, including startup joint discovery/monitoring paths, coordinator event refreshes, live-port probes, guarded manual discovery and service actions, RMON cache and diagnostics, and configuration-flow connection tests. Configuration tests before an entry exists need a shared target guard or explicit scheduler routing. Do not treat cached projections as I/O jobs.

Preserve the live-port-before-ICMP dependency: the host cycle may await a bounded result where required, without deadlocking the dispatcher. Do not hold the lifecycle lock or SNMP guard while waiting for an operation that needs it. If work cannot be serviced in time, preserve existing unavailable/unknown semantics; never fabricate offline or success.

## Scheduling design / Ablauf

- Monotonic time for due dates, deadlines, durations and scheduling; UTC wall time only for actual evidence/publication timestamps. Fixed-rate 60 s target cadence rather than sleep 60 s after completion. No catch-up storm after overshoot or downtime.
- At each minute anchor, enqueue due monitoring first, then eligible event topology, regular topology, RMON controls/history, subject to urgent live-port/manual requests and age-based fairness. Dependency ordering and actual deadlines take precedence over a rigid list. The event-before-monitoring order is intentionally not mandatory when monitoring is due: both must receive service, and live-port prerequisites must be honored.
- Initial soft work window 45 s, 15 s reserve. Do not start a lower-priority job if its known upper budget will consume the next monitoring opportunity; defer until feasible. A started operation is never interrupted just to satisfy the nominal window. If high-priority work overruns, wait for real termination, record overrun and start the next eligible cycle without overlapping. 45/15 is a provisional policy, not a hard throughput guarantee.
- Split topology into bounded target batches and RMON into bounded individual reads so long lists cannot indefinitely monopolize dispatch. Within an admitted group, separate adapters and at most two distinct targets; RMON can remain sequential at first. Reevaluate due work between groups, not between individual SNMP packets.
- Deduplicate by entry, job kind, stable MAC, interface where applicable, and target generation. A due job remains pending until dispatched or explicitly invalidated; one pending occurrence per key. A failed real attempt respects existing retry interval; no immediate infinite retry. Queue capacity bounded by current valid targets and bounded explicit requests. Return a clear busy/timeout response when an explicit request cannot be admitted; cancel pending requester work on unload. Queue time is not network time.
- Fairness: oldest due among comparable jobs, waiting age and bounded service opportunities for lower-priority jobs, explicit overdue diagnostics. When offered load exceeds capacity, report overload and delayed work, not an unconditional promise of a 60-second cadence. Avoid starving topology, manual probes or RMON. Select final fairness limits using regression tests and practical load observations.
- Recheck active entry, current MAC/IP, unique endpoint, enabled settings and generation immediately before starting and before applying results. Discard changed/retired targets. Do not mark attempts when only enqueued or deferred. Preserve accepted FDB, monitoring and RMON data ages and semantics. Reuse shared IF-MIB columns only within a genuinely common fresh session, never by presenting stale data as fresh. Joint startup/periodic behavior must be audited and tested before any removal or replacement.

## Cancellation and worker lifetime

The existing guarded explicit reader drains shielded operations on timeout/cancellation. In contrast, some automatic topology paths use wait_for on a to_thread-backed adapter and can return before the underlying thread finishes. The dispatcher must own the real transport-worker lifetime, not just its awaiting coroutine. Apply protocol timeouts inside the worker, shield/drain actual completion before releasing ownership, and discard results after deadline or generation invalidation. Do not release a slot on coroutine cancellation alone. Shutdown/reload stops admission, invalidates pending work, drains running work and prevents old-generation publication. If the transport fails to terminate, report a stalled worker and do not start a conflicting reader. No indefinite shutdown guarantee is claimed; investigate finite worker bounds. Other entries with independent endpoints must remain isolated.

## Diagnostics

Extend existing backend diagnostics, without new entities in the initial migration. Publish a compact bounded snapshot: actual cycle start/end and duration, monotonic start interval, active job kind (sanitized target), pending count and oldest wait, per-kind last due/dispatch/completion and actual elapsed time, last/max bounded-cycle duration, successful/failed/discarded/deferred counts, deadline misses, overrun and stalled-worker status. Separate actual network attempts from queue waits; preserve existing snmp_activity and source diagnostics. Occupancy = actual dispatcher busy duration / observation window, not simply arbitrary sample elapsed time divided by 60; describe denominator. No credentials in diagnostics. A scheduled wait is not an SNMP failure, offline evidence, or fresh measurement. No new health warning categories until separately agreed.

## Migration and acceptance

1. Documentation (completed).
2. Standalone scheduler core and deterministic tests with fake clock/controlled async workers (CI green). Validate deduplication, priority/fairness, bounds, fixed cadence, overrun, cancellation/draining, generation changes and overload.
3. Route monitoring and periodic/event topology, including startup and live-port dependency audit (3a monitoring and 3b periodic/event topology and live-port connected; CI green). Preserve old guards while transitioning; no dual scheduling, no unguarded bypass. Regression coverage for offline evidence fix from PR #98 when integrated.
4. Route RMON controls/ports and preserve cache freshness, per-port cadence, and failed-read limits (automatic cache connected; code CI green).
5. Route explicit diagnostics, discovery and configuration probes; inventory every SNMP transport entry point, including reload and multi-entry overlap.
6. Remove only redundant priority/lock logic after all callers are covered. Keep defensive ownership guarantees. No changes to polling intervals or evidence policy in the same migration.
7. Validate full suite, HACS/Hassfest and candidate on real HA. Compare actual cycle duration distribution, queue delay, deadline misses, sample gaps, SNMP/FDB outcomes, RMON coverage, health history and host-scan duration against baseline. Verify startup, disabled/changed target, manual diagnosis, unreachable device, timeout, reload and multiple-entry isolation. Confirm no loss of diagnostic detail, no spurious offline warnings, no counter interpolation and no duplicate polls. At least one representative normal-load period plus fault testing before merge. No stable release or merge without explicit review.

## DE — Zusammenfassung

Ein zentraler Scheduler koordiniert alle SNMP-Abfragewege; zunächst bleiben die bestehenden Intervalle und fachlichen Regeln unverändert. Monitoring erhält bei regulärer Fälligkeit den ersten Slot, Ereignis-/Live-Port-Abhängigkeiten und faire Bedienung anderer Aufträge bleiben berücksichtigt. Das 45-s-Arbeitsfenster mit 15-s-Reserve ist ein zu prüfender Entwurf. Aufträge bleiben bei Kapazitätsmangel vorgemerkt; nur echte Messungen ändern Zeitstempel und Erreichbarkeitsnachweise. Laufende Worker werden vollständig beendet, bevor eine konkurrierende Abfrage beginnt. Die TR-064-Abfragen bleiben unabhängig. Die Implementierung erfolgt schrittweise, mit isolierten Tests und anschließender Praxismessung. Kein Eingriff in die aktuell installierte Version in Phase 1.


## Phase 2 implementation boundary / Implementierungsstand

`snmp_scheduler.py` is standalone (standard library only). It exposes a fixed-rate monotonic due tracker, bounded queue (initial cap 256 pending groups plus one active group), explicit enqueue/invalidate/close, one-group dispatch, shared loop-local endpoint ownership and bounded diagnostic snapshots. The same key coalesces pending and active requests; callers receive separate cancellation-shielded receipts. A job supplies one or two distinct canonical endpoints, a worker budget, an eligibility callback and optionally a latest-start deadline. The callback must be read-only and revalidate the current generation. The operation must await actual worker termination; do not wrap an executor read in a detached or independently cancelling timeout. Worker completion is not an SNMP-success assertion: domain-specific outcome validation and publication remain with the existing readers.

Initial scheduling policy: due monitoring first, live-port second, then non-urgent jobs waiting at least 120 s (oldest due first), then event topology, periodic topology, manual, RMON controls/history and config tests. Only monitoring/live-port may start in the reserved part of a frame; other work must fit its declared budget before second 45. An already admitted operation may overrun; diagnostics count overruns and retain ownership until completion. Latest-start expiry rejects work without a network attempt. These initial limits and urgency choices are provisional. A sustained stream of urgent work can exceed capacity; no fairness guarantee under overload. Real deadline selection and dynamic target-derived admission limits will be refined with the driver.

The core deliberately does not own timers or generate network jobs. In the next migration phase the driver must supply due work, retry refused periodic admission rather than silently dropping it, wake on ownership release/queue changes and the next due/window, ensure common endpoint canonicalization across entries, and route all real SNMP calls. Cycle-level duration/max and published HA diagnostics are not wired yet; the isolated snapshot currently exposes pending/overdue work, active/draining/stalled state, per-kind last execution, counts and lifetime occupancy. No new entities. Existing scheduler, shared lock, topology, status and RMON behavior are unchanged until the routing phase.

Tests cover fixed cadence/coalescing, pending and active deduplication, separate receipts, queue saturation and expiry, priority/aging, work-window admission, target invalidation before/during operation, cross-entry ownership, actual executor-thread drain after timeout, repeated cancellation, close/reload behavior, failure handling and diagnostics. Actual transport cancellation and overload with real devices still require later tests.


## Phase 3a: transitional driver and monitoring transport

`snmp_dispatch.py` adds an entry-owned, on-demand dispatcher pump. The pump runs only with queued work; its 250 ms fallback wake checks a pending queue, not the network. A shared endpoint registry is stored in HA data. Monitoring reads now submit groups of at most two targets to the dispatcher. Target identity/revision is validated at dispatch and result delivery; existing counter processing remains outside. The driver's 32 s group budget gives the existing 30 s per-target transport limit time for setup/cleanup. It does not change SNMP protocol timeouts. A cancelled request drains the worker before releasing the legacy guard; unload closes the queue and waits for ownership release. Existing TR-064 diagnostic attributes additionally expose `snmp_scheduler` (currently monitoring-only occupancy and execution counts).

**Deliberate migration boundary:** the caller still acquires the legacy shared lock and respects the existing topology priority. Do not mix callers that acquire this lock before submitting with jobs that acquire it inside the pump: that would deadlock. In the next subphase, transfer lock ownership to the dispatch boundary and route periodic/event topology transport and live-port probes; keep topology application/persistence outside the dispatcher. A host cycle holds the lifecycle lock while waiting for event/live-port data, so a dispatcher operation must not await that lifecycle lock. Other SNMP paths and fixed-rate cadence are not yet migrated; the old topology-priority deferrals can still occur. The shared endpoint registry currently protects migrated groups only. No installation candidate until the remaining paths and the separately approved reachability fix are integrated and verified. Existing RMON and manual readers remain unchanged. The scheduler is not yet a complete global SNMP serialization guarantee.

Tests exercise the actual monitoring coordinator with the dispatcher, legacy priority/deferral behavior, automatic wake after contention, cancellation retaining the old guard, and close/drain. CI pending.


## Phase 3b: periodic/event topology and live-port transport

The dispatcher now acquires the legacy per-entry transport lock before dispatching one group and releases it after the real worker drains. Monitoring, periodic discovery, event FDB and live-port transport use this boundary; callers no longer acquire the lock before submitting. Monitoring no longer returns a deferred snapshot merely because topology is due. Queue admission expiry is distinct from transport timeout: monitoring 15 s, event topology 15 s, live-port 5 s; an expired queued operation records no network attempt. Running operations still drain. Periodic topology batches remain queued until feasible or invalidated. The old 300 s due check and coordinator timers/startup fast phase remain; fixed-rate job production is not yet connected.

Existing 15/12 s topology target timeouts now shield/drain actual workers; group budgets are 18/15 s to allow cleanup. Periodic groups contain at most two targets, event and live-port jobs one target at a time. Live-port retains the original protocol timeout with a 6 s group budget. A group that exceeds its budget discards the group result and records the actual per-target outcome without declaring healthy peers failed. Bounded queue expiry can still defer reads under real contention; no fabricated timestamps or reachability evidence.

The dispatcher must never await the device lifecycle lock. Periodic topology uses current target/settings checks at dispatch, releases transport ownership, then validates latest observation generation and diagnostic attempt before applying results under lifecycle ownership. Event and live-port callers may hold lifecycle ownership while awaiting raw reads; the dispatcher does not acquire it. Live-port remains before ICMP, and existing FDB/port acceptance and presence rules remain unchanged. Unit tests cover the lock-order scenario, expiration while another worker drains, and real driver integration. Legacy RMON and manual paths still use the shared lock and old topology-priority checks; multi-entry endpoint ownership covers migrated paths only. The driver is not yet a complete global SNMP scheduler. In particular, actual cadence, overload behavior, legacy reader migration and PR #98/#99 integration must be tested before a candidate release.


## Phase 4: automatic RMON cache

RMON controls and port history each submit one transport group via the same dispatcher as monitoring and topology. The old per-source topology-priority and lock-busy checks are removed from the cache; the dispatcher owns the shared transport guard. The cache retains its existing startup gating (successful monitoring observation after startup), 60 s batch admission interval, 900 s control interval, 300 s per-port interval and 1800 s cache expiry. A batch offers one due key at a time, never repeats a visited key in that pass, and can span work windows while other jobs are served. Only actual execution consumes an attempt. A failed transport read stops the batch as before. No polling is triggered by a card or cache-only service.

The transport limits remain 12 s for controls and 14 s for history, with scheduler group budgets of 14/16 s respectively. If the remaining 45 s work window is insufficient, the queued read stays pending. Current MAC/IP/settings, active port-control mapping and cache validity are checked at dispatch and delivery. A deferred, invalidated or unsuccessful request does not replace valid history or renew its timestamp. The original observation payload is untouched; cache age uses actual completion, not queue admission. Diagnostics distinguish queue and transport seconds, with batch attempts counted only on real execution. The original batch elapsed time now includes waiting across work windows; it is not pure network runtime.

Regression tests exercise the real dispatcher, monitoring/topology priority between RMON reads, contention, next-window admission, unchanged cached timestamps, changed target, cancellation, per-port due intervals and failure retention. All four checks on code commit 0442b32f passed. Manual live RMON diagnostics remain on the old guard until phase 5; cached-history service remains read-only. Fixed-rate job production, cross-entry protection of unmigrated readers, complete cycle metrics and practical load tests are still outstanding. Do not install or merge this intermediate branch.
