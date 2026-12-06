# Standalone automatic stratagem companion experiment

## Decision to review

- keep the companion responsible for recognition and page generation
- keep the catalog, names, button icons, key settings and key execution in unmodified upstream
- use ordinary upstream actions for the first runnable path; treat fixed automatic slots as a separate API decision
- retain this as a local experiment: the maintainer [preferred an integrated feature](https://github.com/jslay88/streamcontroller_helldivers_2/issues/27#issuecomment-5676906867)

## Pin the evidence

Research date: 2026-12-06. Source revisions were fetched from GitHub, then inspected locally.

| Source | Exact revision | Role |
|---|---|---|
| [upstream main](https://github.com/jslay88/streamcontroller_helldivers_2/tree/e9eaa2e25ae8298342ca2c5adb94c87022c9244e) | `e9eaa2e25ae8298342ca2c5adb94c87022c9244e` | experiment base; plugin 2.4.0 |
| [feature PR #28](https://github.com/jslay88/streamcontroller_helldivers_2/pull/28) | `fc36210e8780cdc24fb15a5fe1ae58dbcd6f2b87` | read-only scanner reference |
| [latest StreamController release](https://github.com/StreamController/StreamController/releases/tag/1.5.0-beta.15) | `129bdb58829929ac943b37583ab77c83e8a3dd12` | peeled commit of tag `1.5.0-beta.15`; tag object `8598f84aa447180fa8c926239b9ffda725fc3f28` |
| [StreamController main](https://github.com/StreamController/StreamController/tree/0f439967a16a8bfdc859439b0ae2b1370185aa06) | `0f439967a16a8bfdc859439b0ae2b1370185aa06` | identifies itself as 1.5.0-beta.16 |

### Manifest and Store

- neither revision implements plugin-to-plugin dependency declarations or dependency version constraints
- `PluginBase.register` reads plugin metadata and checks **StreamController app compatibility**; this is a version check, but not an upstream-plugin version constraint: [release source](https://github.com/StreamController/StreamController/blob/129bdb58829929ac943b37583ab77c83e8a3dd12/src/backend/PluginManager/PluginBase.py), [main source](https://github.com/StreamController/StreamController/blob/0f439967a16a8bfdc859439b0ae2b1370185aa06/src/backend/PluginManager/PluginBase.py#L108-L202)
- `StoreBackend.install_plugin` downloads one selected plugin, runs `__install__.py`, installs `requirements.txt`, and reloads plugins/actions; it does not resolve a dependency graph: [release source](https://github.com/StreamController/StreamController/blob/129bdb58829929ac943b37583ab77c83e8a3dd12/src/backend/Store/StoreBackend.py), [main source](https://github.com/StreamController/StreamController/blob/0f439967a16a8bfdc859439b0ae2b1370185aa06/src/backend/Store/StoreBackend.py#L1068-L1108)
- [dependency request #105](https://github.com/StreamController/StreamController/issues/105) remains open; the implementation evidence above is the basis for this finding

### Lookup and page import

- `PluginBase.get_plugin(id)` delegates to `get_plugin_by_id`; lookup returns a live plugin object or `None`, with no cross-plugin API negotiation: [release manager](https://github.com/StreamController/StreamController/blob/129bdb58829929ac943b37583ab77c83e8a3dd12/src/backend/PluginManager/PluginManager.py), [main manager](https://github.com/StreamController/StreamController/blob/0f439967a16a8bfdc859439b0ae2b1370185aa06/src/backend/PluginManager/PluginManager.py#L231-L241)
- lookup includes disabled plugins by default; this companion explicitly uses `include_disabled=False`
- latest tagged release has no `PageBundle.py` or `.scpage` bundle importer; JSON page import is the released path
- main supports ZIP `.scpage` files with `manifest.json`, `page.json`, format `streamcontroller-page`, version `1`, and a `plugins` map keyed by plugin ID: [bundle implementation](https://github.com/StreamController/StreamController/blob/0f439967a16a8bfdc859439b0ae2b1370185aa06/src/backend/PageManagement/PageBundle.py#L388-L459)
- main's importer prompts before calling `get_plugin_for_id` and `install_plugin` for missing IDs: [prompt integration](https://github.com/StreamController/StreamController/blob/0f439967a16a8bfdc859439b0ae2b1370185aa06/src/windows/PageManager/Importer/Importer.py#L190-L219)
- requirements carry names and IDs, not plugin version ranges; disabled plugins can count as installed because the importer uses default lookup

## Run the current design

The installable plugin is `companion/`, with ID `net_ty_helldivers_2_companion`. The repository root remains the untouched upstream plugin. Copying this whole branch into a single plugin directory would install upstream, not the companion. The fork branch `codex/standalone-companion-install` places the companion at its root for Custom plugins installation. This is not an official Store listing.

1. Open companion settings; check the upstream plugin using the active plugin manager
2. Read `PATH/assets/data/stratagems.json`, `PATH/locales/en_US.json`, and `PATH/assets/icons/<key>.png` on each operation
3. Validate catalog shape, icon presence, and registered upstream action IDs; present install/update/restart/Retry instructions when unavailable or incompatible
4. Launch a dedicated scanner Python process against a saved mission HUD capture
5. Reuse the mission icon recognizer from the pinned feature PR; reload templates from upstream in each fresh process
6. Export a new JSON page under the isolated data directory's `companion-exports`; import it through Pages
7. Let upstream `StratagemButton` render its own labels/icons and execute with upstream's modifier, layout, delay, hold and Hero settings

No key execution, stratagem catalog, display-name catalog, or button icons are copied into the companion. The saved HUD is a test fixture, not a second icon catalog. The scanner's optional curated reference directory is omitted; only installed upstream icons supply templates. `scanner/` retains the PR's matching implementation, with two `ROOT` assignments changed to the process's `HD2_UPSTREAM` environment variable. The fixture manifest preserves its source, expected labels and SHA-256.

### Choose the onboarding path

- **today:** install the companion from the fork's Custom plugins branch; its Store hook prepares the scanner and it attempts to install absent upstream after plugin loading
- **main only:** import `companion/starter.scpage`; it contains a companion scan button and upstream Hero toggle, and declares both IDs
- **custom repository:** register the companion branch first so the Store can resolve its ID; the starter alone cannot discover an unregistered repository
- **recovery:** Retry rechecks upstream without restarting the companion; an upstream update that changes action registration still requires StreamController restart
- **scanner setup:** Store install/update hook creates the scanner environment; no scanner dependencies install during plugin startup or scans
- **generated pages:** ordinary portable action IDs, no absolute icon paths; removing the companion leaves these pages usable while upstream remains installed

A bundled starter is useful on main once both plugins are listed. It is not a formal dependency system and does not replace the companion's compatibility UI.

## Evaluate fixed automatic slots separately

| Approach | Benefit | Cost / risk |
|---|---|---|
| generated upstream buttons, implemented | works on unmodified upstream; settings and execution stay upstream | static scan snapshot; explicit page import |
| rewrite selected page positions to upstream actions | preserves execution ownership | replaces companion slot actions; loses persistent slot/filter identity unless companion adds sidecar state and page lifecycle handling |
| companion-owned dynamic slots | preserves stable slot positions, filters and live reassignment | needs an upstream execution contract; calling action callbacks or mutating their private `stratagem` fields is brittle |

Unmodified upstream's `executing` boolean is shared by its built-in actions but is not an atomic cross-plugin input lock. The integrated PR adds `input_lock` and coordinates capture/execution inside one plugin. A companion-local lock would not protect upstream input. Saved-image scanning sends no input, so the implemented path needs no new lock.

### Smallest upstream API

For generated pages alone, document a versioned read-only catalog interface. For fixed slots, add execution to that same interface:

```python
api = upstream.get_stratagem_api(version=1)  # raise UnsupportedVersion
api.catalog()  # fresh immutable entries: key, name, icon_path, sequence, action_id
api.execute(key)  # accepted / busy / unknown / unavailable
```

- keep key settings and Hero state internal to upstream
- have `execute` acquire one upstream-owned nonblocking lock, then run the existing execution logic with `finally` cleanup
- route ordinary, custom, and companion-triggered stratagem execution through that same lock
- snapshot the chosen key at press time; a rescan must not change a running sequence
- define completion and failure reporting before exposing asynchronous execution; do not let a GTK main-thread call block for a full sequence
- return a fresh catalog; require consumers to discard the API object after upstream reload/uninstall

This is the proposed surface for saved captures plus fixed slots, pending completion and unload semantics. Live capture that presses F12 or holds the stratagem modifier also needs a scoped, exception-safe `input_session()` lease backed by the same lock, with busy/cancellation behavior. Exposing raw key settings and a bare lock is broader and easier to misuse. Keep that addition separate until a live-capture path is selected.

## Bound compatibility and lifecycle risk

- depend on upstream's current file layout and action IDs until it offers a supported API; use capability checks rather than guessing compatible version ranges
- detect fresh catalog additions immediately; if upstream's running action registry has not reloaded, block scanning and request restart
- read English display names for diagnostics; upstream continues to own the rendered button labels
- restart scanner processes per scan to avoid stale icon/template caches; no persistent scanner cache is shared with the integrated plugin
- acknowledge concurrent Store updates: files can change between validation and scanning; this prototype has no atomic catalog snapshot or update lease
- check upstream action registration at scan start; removing/updating upstream after export can still leave unresolved buttons at import time
- reject empty scans and pages above 15 unique matches; omit unknown rows and report their count
- create new exports exclusively; never replace an existing user page
- cap capture size and scanner runtime; the worker runs off the GTK thread
- keep this a local experiment: no uninstall hook, automatic page cleanup, localization or official Store listing

## Compare with the integrated feature

Relative to [PR #28](https://github.com/jslay88/streamcontroller_helldivers_2/pull/28):

- retain saved mission-HUD icon recognition, upstream rendering/execution, and a scanner process boundary
- omit selection-screen recognition, OCR/arrow fallbacks, curated reference crops, Gamescope, screenshot triggers, host transport and HDR-specific capture preparation
- omit persistent fixed slots, category filters, scan/hold/update lifecycle, automatic page switching, page reconciliation and scan animations
- omit automatic dependency provisioning, diagnostic UI and the broader fixture matrix
- preserve unknown results rather than inventing custom stratagem actions

## Verify the experiment

See [verification record](../companion/VERIFICATION.md) and [run instructions](../companion/README.md). No Stream Deck presses or in-game execution were tested. Hardware input was unavailable inside the smoke-test sandbox by design. The installed plugin, original checkout and feature branch were not edited; only the companion experiment branches are published to the fork.
