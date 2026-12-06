# Try the standalone companion

- branch: `codex/standalone-companion`
- proposal: [design and source evidence](../docs/companion-proposal.md)
- plugin directory: `companion/`; upstream files at the repository root are unchanged
- first path: saved mission HUD → new JSON page → upstream actions
- limit: the included HUD yields six recognized buttons and one omitted Guard Dog row

## Run the saved fixture from a terminal

From this worktree:

```bash
python -m venv companion/.venv
companion/.venv/bin/python -m pip install -r companion/scanner-requirements.txt
companion/.venv/bin/python companion/scan.py \
  --upstream "$PWD" \
  --capture companion/fixtures/hud.jpg \
  --output /tmp/HD2-companion-page.json
companion/.venv/bin/python -m unittest discover -s companion/tests -v
```

The output must not exist. Choose another filename for a second scan. Replace `--upstream` with an installed upstream plugin directory to read its current catalog and icons. The CLI checks files; the plugin UI additionally checks loaded action registrations.

Import the JSON with StreamController's Pages importer. Every generated action ID starts with `net_jslay_helldivers_2::`; upstream supplies its settings, labels and icons. Review recognized results before pressing game keys.

## Try two plugins without touching the installed plugin

These commands create a new temporary data directory. Run from the worktree in a desktop terminal with StreamController Flatpak installed. The helper refuses an existing directory.

```bash
HD2_DATA=/tmp/hd2-companion-try
python companion/tools/prepare-sandbox.py --data "$HD2_DATA"
HD2_PLUGIN="$HD2_DATA/plugins/net_ty_helldivers_2_companion"

flatpak run --command=python3 --filesystem="$HD2_DATA" \
  com.core447.StreamController -m venv "$HD2_PLUGIN/.venv"
flatpak run --command="$HD2_PLUGIN/.venv/bin/python" --filesystem="$HD2_DATA" \
  com.core447.StreamController -m pip install -r "$HD2_PLUGIN/scanner-requirements.txt"
flatpak run --command="$HD2_PLUGIN/.venv/bin/python" --filesystem="$HD2_DATA" \
  com.core447.StreamController "$HD2_PLUGIN/scan.py" \
  --upstream "$HD2_DATA/plugins/net_jslay_helldivers_2" \
  --capture "$HD2_PLUGIN/fixtures/hud.jpg" --output "$HD2_DATA/recognized.json"

flatpak run --command=python3 --filesystem="$HD2_DATA" --nodevice=all \
  --env=GSK_RENDERER=cairo --env=HD2_SMOKE_SCAN=1 --env=HD2_SMOKE_WINDOW=1 \
  com.core447.StreamController "$HD2_PLUGIN/tools/smoke.py" \
  --data "$HD2_DATA" --devel
```

- open the real companion settings in a small test window after the smoke checks
- change the saved HUD path or click Generate new page; inspect the output path in status
- find exports under `$HD2_DATA/companion-exports`
- expect an upstream `/dev/uinput` warning: `--nodevice=all` intentionally prevents input and deck access
- use a desktop terminal with `XDG_RUNTIME_DIR` and `WAYLAND_DISPLAY` set; this machine used `/run/user/1000` and `wayland-1`

The harness loads actual StreamController modules and GTK settings, but does not start its application, contact the Store, attach a deck, or press keys. A full application/deck test remains manual. Do not launch a second normal StreamController instance against the same physical deck.

## Use the starter page

- main / installed beta.16 with bundle support: import `starter.scpage`
- latest tagged beta.15: import the generated JSON page; `.scpage` is unavailable
- the starter declares both plugin IDs; its missing-plugin prompt can only install IDs already listed in the Store
- this local companion has no Store listing; copy it into the isolated data directory first
- use companion settings to configure the saved capture and scanner Python; the starter scan button uses those settings

## Scanner provenance

- copied recognition modules from [PR #28](https://github.com/jslay88/streamcontroller_helldivers_2/pull/28), revision `fc36210e8780cdc24fb15a5fe1ae58dbcd6f2b87`
- changed only the upstream-root imports/assignments in `stratagem_detection.py` and `colorless_icons.py`
- omitted curated reference crops, live capture and input modules
- retained the repository license; fixture provenance and expected full labels are in `fixtures/manifest.json`
