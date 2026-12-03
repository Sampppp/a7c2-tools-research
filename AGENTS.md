# AGENTS.md

Research workspace for "User LUT in photo mode" on Sony A7C II (ILCE-7CM2, firmware 2.01). All product code lives in the `a7c2-tools/` git submodule (upstream `QAQLeonard/a7c2-tools`); this root repo tracks the submodule pointer plus research artifacts.

## Read first

- `a7c2-tools/AGENTS.md` and `a7c2-tools/docs/en/development.md` before changing any code.
- `docs/user-lut-photo-mode-plan.md` before any research/camera work. It is plan only; no research or camera writes have happened yet.

## Repo map

- `a7c2-tools/` - submodule with the app, firmware tooling, tests. Work on code here.
- `docs/user-lut-photo-mode-plan.md` - staged research plan and safety rules (moved from root; root git still shows the old path deleted).
- `LUTs/`, `LUTs-a7look/` - local research inputs, untracked; never commit firmware/backups/photos.
- `A7C2Tools/` - built app, gitignored.

## Commands (run inside `a7c2-tools/`, Python 3.11)

```text
git checkout feature/user-lut-photo
python -m pip install --no-build-isolation -r desktop-requirements.txt pyinstaller==6.16.0 pytest==8.3.5
python -m pytest dev/desktop dev/shutter_sound/tests dev/vertical -q
python -m unittest discover -s src/looks/tests
python -m unittest discover -s src/fl23/tests
python -m unittest discover -s src/camera_runtime/tests
python -m unittest discover -s dev/usb/tests
python desktop.py
```

Root has no Python environment or tests. CI matrix is in `a7c2-tools/.github/workflows/desktop-preview.yml`.

## Testing quirks

- GUI tests need `QT_QPA_PLATFORM=offscreen`.
- `conftest.py` blocks physical USB enumeration in every test; supply fakes.
- Optional private fixtures use `A7C2_RESEARCH_FIXTURES`; missing ones skip.
- CI's focused subset is in `desktop-preview.yml`.

## Research constraints

- READ-ONLY until the written GO decision (checkpoint CP-3): no firmware writes, no look/sound/settings writes, no driver changes, no card flashing.
- Freshness before every write; one write at a time; full readback + verification after each.
- Unknown result (timeout/disconnect/unclear state) = STOP: preserve diagnostics, do not retry, do not power-cycle repeatedly.
- No feature stacking in the first physical candidate; unaccepted combinations need separate acceptance.
- Physical acceptance is recorded separately from offline/CI checks.

## Safety and privacy

- Never commit firmware bytes, body backups/calibration, photos, credentials, private paths or derived manifests.
- Only explicit device actions open USB; doctor/offline commands and app startup never do.
- One service session at a time; run offline validation before camera interaction.
- No Claude or additional agents without explicit user authorization.

## Git / submodule gotchas

- Root `git status` showing `deleted: user-lut-photo-mode-plan.md` is expected (moved to `docs/`); do not restore the old path.
- Code changes happen in the submodule; commit/push there, then update the submodule pointer in root and commit root.
- Do not increment the version for packaging/branding changes; current dev version is 3.11.
- Keep English and Simplified Chinese docs in sync; do not add per-feature guides/research notes (record decisions in changelog).
filePath: C:\Users\spak\a7c2-tools-research\AGENTS.md