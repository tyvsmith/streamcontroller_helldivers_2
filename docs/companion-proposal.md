# Standalone automatic stratagem companion

## Implemented

- port the full automatic feature from [PR #28](https://github.com/jslay88/streamcontroller_helldivers_2/pull/28), revision `fc36210e8780cdc24fb15a5fe1ae58dbcd6f2b87`
- retain scanner/update, fixed slots, create/reopen/regenerate page, Back, groups, filters, artwork, capture backends, runtime provisioning and cancellation/page lifecycle
- own those actions under `net_ty_helldivers_2_companion`
- resolve catalog, names, icons, key settings and Hero state from loaded `net_jslay_helldivers_2`
- execute through upstream's registered action methods, with no upstream source edits

The saved-HUD export was the first experiment. Version 0.2 replaces its deck action with the full live page workflow; the CLI remains available for fixture replay.

## Install experience

- use the fork's `codex/standalone-companion-install` custom branch
- attempt missing upstream installation through StoreBackend; verify the active registry after installation
- show installation status, repair guidance, Retry and an upstream project link in settings
- fall back to StreamController's missing-plugin notification when direct installation is unavailable
- preserve existing upstream directories, including source symlinks
- enable automatic stratagems in companion settings to provision the runtime and show the three public actions
- import `starter.scpage` where supported to add the live page action and upstream Hero toggle

StreamController has no formal manifest plugin dependencies or plugin-version negotiation in the inspected revisions. Store installation and notifications are companion-managed. The bundle importer can identify missing plugin IDs and prompt for installation.

Source revisions: [main `0f43996`](https://github.com/StreamController/StreamController/tree/0f439967a16a8bfdc859439b0ae2b1370185aa06), [beta.15 `129bdb5`](https://github.com/StreamController/StreamController/tree/129bdb58829929ac943b37583ab77c83e8a3dd12). Bundle support exists in inspected main/installed beta.16, but not tagged beta.15. See [dependency request #105](https://github.com/StreamController/StreamController/issues/105) and [original discussion](https://github.com/jslay88/streamcontroller_helldivers_2/issues/27#issuecomment-5655973039). This remains an independent experiment; the maintainer preferred integration.

Inspected implementations: [manifest registration and lookup](https://github.com/StreamController/StreamController/blob/0f439967a16a8bfdc859439b0ae2b1370185aa06/src/backend/PluginManager/PluginBase.py), [Store installer](https://github.com/StreamController/StreamController/blob/0f439967a16a8bfdc859439b0ae2b1370185aa06/src/backend/Store/StoreBackend.py), [page bundle requirements](https://github.com/StreamController/StreamController/blob/0f439967a16a8bfdc859439b0ae2b1370185aa06/src/backend/PageManagement/PageBundle.py).

## Runtime separation and risks

- read upstream resources before scanning; use its loaded locale manager for button labels
- pass upstream resource paths only into scanner child environments; keep runtime files and recognition references companion-owned
- validate upstream action/resource contracts and report incompatibility before scanning or execution
- preserve cached assignments when upstream temporarily disappears
- rebind after upstream replacement without changing upstream methods or state

Version 0.2.1 delegates automatic slots directly through upstream's registered action method using the real upstream plugin instance. A companion-local lock coordinates its scans and slot presses. Ordinary upstream buttons do not participate and can execute while scanning.

Upstream owns its busy flag, settings reads, input errors and key cleanup. It catches input errors and exposes no success result, so the companion can report dispatch or rejection but cannot confirm execution. Separate callbacks retain upstream's existing check/set concurrency limitation. Companion stale-assignment checks and scanner cancellation/cleanup remain intact.

No runtime monkey-patching remains. Upstream label changes appear on companion buttons after a page reload or rescan; there is no intercepted display callback. Capture may overlap ordinary upstream execution, including a screenshot hotkey while a stratagem modifier is held. Recognition of an already saved image can overlap ordinary execution too.

Store updates replace plugin folders and can disrupt a running companion. Restart after updates. StreamController's existing custom-repository symlink update/uninstall bugs are outside this port; avoid Store replacement of source-checkout symlinks.

## Parity and migration

- retain original automatic behavior and scanner implementation, including unknown/unconfirmed results and per-source cached pages
- migrate old automatic IDs, feature settings and scan state with a backed-up tool; leave ordinary stratagem IDs upstream-owned
- keep exported ordinary-action pages usable independently of the companion
- retain default-off enablement on fresh installations
- verify hardware rendering, live capture and in-game execution separately; fixture and GTK tests do not prove them

## Smallest upstream improvement

Expose a stable API owned by upstream:

```python
plugin.input_lock  # shared nonblocking threading.Lock
plugin.execute_stratagem(key, sequence=None, *, guard=None) -> bool
```

All upstream ordinary/custom actions must use that lock and executor. Evaluate `guard` after acquiring the lock, snapshot settings/Hero state, release pressed keys on failure, and return success. Catalog/action lookup can remain as today. A display-settings-changed callback would allow immediate companion label refresh. This optional API would allow stronger cross-plugin exclusion and reliable execution reporting without changing the direct-delegation design.
