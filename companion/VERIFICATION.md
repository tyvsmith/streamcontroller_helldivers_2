# Verification record

Run on 2026-12-06, against the revisions pinned in the [proposal](PROPOSAL.md).

## Saved HUD and adapter tests

Command: `python -m unittest discover -s companion/tests -v`, using the existing developer Python 3.14 environment with NumPy 2.5.3, OpenCV 5.0.0 and Pillow 12.3.0.

- passed six tests
- recognized Reinforce, SOSBeacon, Resupply, EagleNapalmAirstrike, Autocannon and EMSMortarSentry from the real saved HUD fixture
- omitted one unknown GuardDog row; fixture ground truth remains seven rows, so this is not full recognition parity
- verified all six output IDs use the upstream namespace and no icon media is embedded
- tested missing/disabled lookup and recovery with a small manager double
- rejected stale action registration, malformed manifest objects, invalid sequences, empty/oversized pages and unknown IDs
- tested a temporary upstream copy: added a catalog entry/icon and changed an existing display name; the next read and page generation picked them up without rebuilding the companion
- tested exclusive output creation and both starter bundle requirements
- verified fixture bytes against the supplied SHA-256

The catalog test exercises the runtime adapter. It does not prove recognition of a newly introduced game icon or hot registration of new upstream actions; the UI requests restart when catalog and action registry disagree.

## Actual StreamController checks

Used StreamController's installed Flatpak Python 3.13/runtime dependencies with source trees for:

- release `1.5.0-beta.15`, commit `129bdb58829929ac943b37583ab77c83e8a3dd12`
- main `0f439967a16a8bfdc859439b0ae2b1370185aa06`, self-reported beta.16
- installed beta.16 runtime, Flatpak deployment `af353a16cc986ae1dab8d1c7038b52b490dbb381e03eb7f7d3d78d5eb73f735d`

Separate data directories: `/tmp/hd2-companion-smoke-release`, `/tmp/hd2-companion-smoke-main`, and `/tmp/hd2-companion-smoke`. Each contained unmodified pinned upstream and the companion as separate plugin folders.

- passed real PluginManager discovery, registration and action-index generation on release and main
- resolved every scanner-generated button through the real action index to upstream's `StratagemButton` and upstream plugin object
- constructed the real GTK companion settings and exercised missing upstream, Retry and recovery on both revisions
- passed main's real `PageBundle.read_manifest`, `get_missing_requirements` and `load_bundle` using the starter; confirmed the release has no bundle importer
- passed main's real GTK scan callback through a dedicated Flatpak scanner environment, worker subprocess and GLib completion to a six-button exported page
- verified the sandbox preparation helper creates separate plugin folders from the pinned upstream archive

The missing-plugin GTK check temporarily removes upstream from the real registry, then restores it. It does not uninstall a real plugin. The action check resolves holders; it does not press a button or generate input.

## Limits and test-environment failures

- did not test physical Stream Deck input, in-game execution, rendered upstream button images, live capture or fixed slots
- did not start the full StreamController application; loaded its actual plugin and importer modules in a small harness
- initial prototype did not test the visible import consent dialog, Store download, or persistent import through Pages; the dependency follow-up below adds real Store download coverage
- did not claim a companion Store listing exists
- initially hit a GTK crash because the execution shell lacked a display; supplying `XDG_RUNTIME_DIR=/run/user/1000` and `WAYLAND_DISPLAY=wayland-1` fixed the harness, which now checks display availability
- used `--nodevice=all`; upstream logged unavailable `/dev/uinput`, as expected, and no key execution was attempted
- saw a Flatpak pip warning about pre-existing matplotlib/packaging metadata; scanner dependencies installed into the temporary environment and the full callback test passed
- retained existing feature checkout and installed plugin; changed only new companion/proposal files in the experiment worktree

## Reproduce

See [run instructions](README.md). `tools/smoke.py` accepts `SC_SOURCE` to select a source checkout, `HD2_SMOKE_SCAN=1` to exercise the full scanner callback, and `HD2_SMOKE_WINDOW=1` to display the companion settings. Point `--data` at a fresh sandbox with both plugin directories and `recognized.json` from the fixture scan.

## Dependency integration follow-up

- added automatic first installation after plugin loading, manual Install, native notification fallback, project link and explicit repair guidance
- validated successful backend `None` return through loaded-plugin checks, missing listing, network error, 404 and incompatible result with async Store doubles
- exercised actual GTK callbacks with controlled Store behavior: duplicate prevention, native notification routing, disabled-plugin protection and failed-load file preservation
- the native notification's desktop rendering remains untested; the callable and plugin ID are verified
- passed real Store catalog lookup, upstream download and installation in `/tmp/hd2-live-install`; automatically reached Ready with upstream 2.4.0 and 111 stratagems, Store revision `b1461ec653f74910655821b37a5b583a729a0a21`
- the Store catalog emitted unrelated missing-attribution warnings; upstream installation and loaded-contract verification succeeded
- passed all 12 automated tests after the dependency integration
- verified the Store install hook's environment can scan against Store-installed upstream

## Companion feedback follow-up (0.1.2)

- reproduced the enabled Install control with the previous version, then verified the corrected Installed/Installing states in actual GTK
- passed `tools/ui-smoke.py`: supported-key metadata, action callbacks, missing-capture feedback, retained errors, real scanner execution, completion notifications and persisted export path
- passed expanded install smoke checks for progress/completion notification calls and disabled controls, alongside existing fallback and preservation checks
- retained all 12 passing core/dependency tests
- used label and notification probes; physical key rendering and desktop notification presentation remain untested
