# HELLDIVERS 2 Companion

- install from custom repository `https://github.com/tyvsmith/streamcontroller_helldivers_2`, branch `codex/standalone-companion-install`
- keep **HELLDIVERS 2** installed; the companion attempts its Store installation when missing
- open companion settings, enable **Automatic stratagems**, and wait for scanner setup to report ready
- configure capture in companion settings; configure direction keys, modifier, delay, labels and Hero mode in HELLDIVERS 2

## Actions

| Action | Tap | Hold |
| --- | --- | --- |
| Automatic Stratagem Scanner | Scan into the current group | Clear that group |
| Automatic Stratagem | Execute its assignment; scan if empty | Rescan its group |
| Automatic Stratagem Page | Create or reopen its cached page | Regenerate its page |
| Temporary Scan Back | Return to the source page | No alternate action |

- choose Automatic, Gamescope or Screenshot capture per scanner/page action
- use the selection screen or expanded mission HUD; the scanner does not open the menu
- assign fixed slot numbers, automatic positions, groups and color filters in action settings
- generated pages open automatically and retain their assignments across restart
- existing prototype **Scan saved HUD** buttons become live Automatic Stratagem Page buttons
- Back is added to generated pages and hidden from the action chooser

## Dependency and setup recovery

- **Installing** shows Store installation progress; completion or failure produces a notification when notifications are enabled
- **Installed** disables the install button; **Retry upstream check** checks a repaired or updated upstream plugin
- missing Store APIs fall back to StreamController's missing-plugin notification and the upstream project link
- existing broken, disabled or incompatible installations are preserved; repair/update them through the Store, restart, then Retry
- **Run setup** repairs scanner dependencies; enabling the feature and Store updates also prepare them

## Move the integrated feature

Stop StreamController before running:

```sh
python tools/migrate-feature.py --data /path/to/StreamController/data
python tools/migrate-feature.py --data /path/to/StreamController/data --apply
```

The first command previews changes. Migration backs up edited files, preserves action settings and ordinary upstream actions, and copies automatic settings/state without overwriting existing companion preferences. Upstream plugin files and settings stay intact.

## Execution behavior

- delegate slot presses to the real upstream plugin; inherit its key settings, busy flag and error handling
- coordinate scans and slot presses within the companion; ordinary upstream buttons can run during a scan
- retain stale-assignment checks and capture cleanup, with no upstream method interception
- reload the companion page or rescan after changing upstream Show Labels
- treat dispatch as a request: upstream provides no execution-success result

## Updates

- update the companion from the same custom branch; update HELLDIVERS 2 separately
- resource paths resolve from the loaded upstream plugin, with no bundled catalog or stratagem icons
- scans re-read upstream resources; changed resources invalidate recognition caches
- restart after upstream updates so registered actions match its catalog
- use `starter.scpage` on StreamController versions with bundle import support; it contains a live page button and upstream Hero toggle

[Design and compatibility](PROPOSAL.md) · [Verification](VERIFICATION.md)

Full feature source: [PR #28](https://github.com/jslay88/streamcontroller_helldivers_2/pull/28), revision `fc36210e8780cdc24fb15a5fe1ae58dbcd6f2b87`. The source branch is `codex/standalone-companion`; its `companion/` subtree becomes the install branch.
