# Verification, 2026-12-06

Version 0.2.1 removes runtime interception; historical 0.2.0 wrapper checks below describe the previous implementation, not the current execution contract.

## Version 0.2.1 direct delegation

- passed 27 companion tests, including real upstream method bodies with recorded input
- passed 291 focused feature tests covering execution, settings, slots, page lifecycle, cancellation and visibility
- verified that companion scans reject companion slot execution while leaving ordinary upstream execution untouched
- verified delegation uses the actual upstream plugin instance and retains its busy flag
- verified rejected stale guards and uncaught exceptions release the companion lock
- documented and tested that swallowed upstream errors provide no execution-success result
- passed real isolated StreamController GTK checks: native upstream action/display methods, registration, missing-plugin recovery, starter import and shutdown
- passed the stdlib import boundary check and independent diff review
- did not repeat unchanged recognition benchmarks or send physical input

Logs: `/tmp/hd2-direct-contracts.log`, `/tmp/hd2-direct-feature.log`, `/tmp/hd2-direct-gtk.log`.

## Version 0.2.0 baseline

- port source: `fc36210e8780cdc24fb15a5fe1ae58dbcd6f2b87`
- upstream baseline: `e9eaa2e25ae8298342ca2c5adb94c87022c9244e` (2.4.0)
- companion contracts: 35 tests passed, covering missing/incompatible dependency, catalog changes, upstream execution delegation, locking, failure cleanup, display refresh and backed-up migration
- original feature regressions: 1,134 tests passed with five opt-in tests skipped; those five passed separately in Flatpak
- import boundary check: 16 stdlib-only files passed
- independent review: fixed generated-page/state/default-page migration and upstream Show Labels refresh

The feature suite uses the original feature checkout's resource catalog through `HD2_UPSTREAM`. Execution tests use recorded input and actual upstream method bodies, without device access.

## Actual StreamController and Flatpak

Isolated data: `/tmp/hd2-full-companion-smoke`. Installed beta.16 runtime, with hardware disabled via `--nodevice=all`.

- loaded both plugins through real PluginManager and built the real action index
- constructed full AutomaticIntegration, four action holders, supported-key metadata and legacy saved-HUD alias
- verified artwork files, GTK settings, action visibility and page/signal lifecycle registration
- exercised missing upstream, retained catalog, Retry recovery and shutdown
- exercised dependency installation progress, success, duplicate prevention, native-notification fallback and existing-file preservation using real GTK with a controlled Store double
- ran the full install hook and verified its Flatpak scanner runtime
- ran the production scan runner against the saved HUD fixture inside that runtime: matched all seven IDs, including GuardDog
- passed the real Flatpak-enter transport ownership/reaping test separately
- passed four real Flatpak lifecycle tests: scanner report to generated page/state, cancellation retaining the input lock until cleanup, transport failure boundaries and host-process cancellation
- verified starter bundle import and resolution of its companion page action and upstream Hero action

The scanner result is `/tmp/hd2-full-companion-smoke/recognized-flatpak.json`. GTK checks are in `tools/full-smoke.py`; dependency checks are in `tools/install-smoke.py`.

The four lifecycle tests used the saved HUD with seven expected IDs. The temporary harness omitted a fixture-specific assertion requiring an expected-null fallback; exact recognition, page/state, lock and cleanup assertions remained active. Their log is `/tmp/hd2-full-companion-smoke/lifecycle-results/lifecycle.log`.

## Boundaries

- no in-game execution or physical Stream Deck rendering claimed
- saved fixture capture does not establish a successful live Gamescope or Steam screenshot capture on the current game session
- ordinary fixture-export buttons resolve to upstream action IDs; full automatic pages use companion slot actions that delegate to upstream execution
- hot disk catalog changes are read without a companion rebuild; registering new upstream actions still requires an upstream reload/restart
- original checkout and upstream plugin files remain untouched
