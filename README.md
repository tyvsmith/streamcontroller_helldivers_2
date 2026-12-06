# HELLDIVERS 2 Companion experiment

Generate upstream stratagem buttons from a saved mission HUD capture.

## Install from this branch

1. Open StreamController **Settings → Store → Custom plugins** and enable custom plugins
2. Add repository `https://github.com/tyvsmith/streamcontroller_helldivers_2` with branch `codex/standalone-companion-install`
3. Refresh/open the Store and install **HELLDIVERS 2 Companion (experiment)**
4. Open **Settings → Plugins → HELLDIVERS 2 Companion → Settings**

The Store install hook prepares the scanner environment. After plugin loading finishes, the companion attempts to install missing HELLDIVERS 2 through the Store. Existing upstream installations are preserved, including the integrated feature version.

- use **Install HELLDIVERS 2** to retry a failed first installation; it becomes disabled **Installed** when ready
- watch installation progress in settings and on the scan key; completion and failures also produce desktop notifications when enabled
- use **Retry upstream check** after installing/updating through the Store
- use **Open project** for upstream documentation
- if direct installation is unavailable, the native missing-plugin notification offers an Install button; settings remain usable when notifications are disabled
- disabled, incompatible or failed-to-load upstream installations require repair/update in the Store and a restart
- if scanner setup fails, reinstall/update the companion; dependencies are installed only by its Store hook

No upstream manifest dependencies are declared: this is companion-managed installation using StreamController's existing Store API.

## Try the saved HUD

1. Keep the bundled capture and scanner Python paths, or select another saved mission HUD image
2. Click **Generate new page**
3. Watch the key change from **Scanning** to **Page saved** or **Scan failed**; settings show full details
4. Copy the path from **Latest generated page**, which remains available after reopening settings
5. Import the exported JSON through StreamController's Pages importer

The included capture produces six buttons; one Guard Dog row remains unknown and is omitted. Exports are new files under the StreamController data directory's `companion-exports`. Existing pages are never overwritten.

Upstream owns button icons, labels, key layout, modifier, delay and Hero mode. Configure those in the original HELLDIVERS 2 settings. Removing the companion leaves exported pages usable while upstream remains installed.

This prototype uses saved mission captures. Live capture, fixed automatic slots and automatic page switching are not implemented.

## Starter and updates

- main / beta.16 with bundle support: import `starter.scpage` for a scan button and upstream Hero toggle
- tagged beta.15: import generated JSON; `.scpage` is unavailable
- keep this custom repository pinned to `codex/standalone-companion-install`; its root is the companion, while the fork's other branches may contain the original plugin
- update the companion through the Store; its hook refreshes scanner dependencies
- update upstream separately; each scan reloads its catalog/icons, but new action registration can require restarting StreamController

[Design proposal](PROPOSAL.md) · [Verification and limitations](VERIFICATION.md)

## Development and provenance

The full experiment source branch is `codex/standalone-companion`; the install branch contains its `companion/` directory at the repository root. Run the development tests from the full experiment worktree with `python -m unittest discover -s companion/tests -v` in an environment containing `scanner-requirements.txt`.

Recognition code comes from [PR #28](https://github.com/jslay88/streamcontroller_helldivers_2/pull/28), revision `fc36210e8780cdc24fb15a5fe1ae58dbcd6f2b87`. Only upstream-root imports/assignments changed in the copied recognizer. Catalogs, display-name catalogs and button icons remain in upstream. Fixture provenance and ground truth are in `fixtures/manifest.json`; the repository license is included.
