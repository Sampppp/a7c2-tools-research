# User LUT in Photo Mode - Research & Feature Branch Plan

Target repo: `a7c2-tools` (Sony A7C II / ILCE-7CM2, firmware 2.01 only)
Feature: enable Sony's video "User LUT" mechanism (arbitrary `.cube` files from SD card,
applied to the live view) for photo mode - live-view preview first, still output second.
Branch: `feature/user-lut-photo`, cut from a synced `main`.

Status of this document: plan only. No research has been performed. No camera writes of any
kind have been performed. Everything below is ordered so that the camera is touched in
read-only mode until a written GO decision exists (checkpoint CP-3).

---

## 1. Goal, scope, and deliverables

Goal. Determine whether the A7C II firmware can be made to accept and apply a user LUT in
photo mode, and if so, produce a feature branch containing a candidate firmware build that is
fully qualified offline and physically accepted on the owner's own camera.

In scope.
- Read-only research on the camera firmware (the owner's own 2.01 body as the ground-truth
  source, plus the official 2.01 `BODYDATA.DAT` as the clean planning baseline).
- A research/feature branch with: ported analysis tooling, a QEMU replay harness for the LUT
  gate logic, and (if GO) a firmware patch plus any `a7c2-api` extension, all passing the
  project's offline validation battery.
- Physical qualification on the owner's camera, staged (preview first, output second).

Out of scope.
- RAW sensor data (a LUT can never be baked into RAW; the paired-DCP-in-Lightroom path
  already exists and is unchanged).
- The video pipeline beyond what is needed to understand the existing User LUT feature.
- Other camera models (the A7CR reference tooling is NOT usable for this: it collects
  A7CR data only).
- Any feature combination that has not been separately physically accepted (project rule).

Deliverables (one per stage, all private unless stated).
1. Camera baseline record + two verified full-body backups (private).
2. Firmware corpus: file inventory, ELF/string index, camera-vs-official diff map (private).
3. LUT pipeline map + gate classification report (private), with a written GO/NO-GO.
4. Feature branch `feature/user-lut-photo` with candidate firmware + offline evidence (public
   code, private fixtures), or the Stage 2 report as the final deliverable on NO-GO.
5. Physical acceptance records, mirrored into the changelog (bilingual) only when the branch
   advances that far (public).

## 2. Assumptions

- Owner's camera: ILCE-7CM2, firmware 2.01, already running the a7c2-tools build (FL23 /
  looks / sounds installed in a previous session). The 2.01 baseline matches the project's
  supported firmware exactly.
- The official 2.01 `BODYDATA.DAT` can be obtained from Sony (already a project requirement
  for recovery; the owner is expected to already have it).
- The owner is willing to perform staged physical testing and accepts the bricking risk
  described in the project risk notice, in writing, before Stage 4.
- This machine (where the repo lives) is the research machine; a second physical location
  (separate disk) is available for backup redundancy.

## 3. Non-negotiable safety rules

Read this section first and re-read it before every stage transition.

- R1. READ-ONLY until CP-3. No firmware writes, no look/sound/settings writes via
  `a7c2-api`, no driver changes, no card flashing before the written GO decision exists.
- R2. Freshness before every write: immediately before any write, re-read the affected
  camera regions and diff against the expected baseline. State drift means re-backup first.
- R3. One write at a time. After every write: full readback + verification. Unknown result
  (timeout, disconnect, unclear state) means STOP: preserve the diagnostic, do not retry,
  do not power-cycle repeatedly, do not start recovery until the situation is documented.
- R4. Power. Full battery or uninterrupted power for any write. Keep the camera on between
  pre-flash settings writes and flashing (project rule); cold-reload only where the flow
  requires it.
- R5. Recovery path stays tested. Before Stage 4, the owner must be able to state and dry-run
  (on paper): version preparation to 2.00, then manual 2.01 card update; original-trust
  restoration; location of the original same-body backup. One-click recovery is not a
  reinstallation and does not guarantee recovery (project position).
- R6. Privacy. Firmware bytes, backups, photos, and derived indexes never enter the repo,
  packages, or diagnostic exports. They live in the private workspace only.
- R7. No feature stacking in the first physical candidate. The Tier-1 build enables only the
  LUT change on top of the owner's currently accepted configuration. Unaccepted combinations
  need separate acceptance (project rule).
- R8. Written risk acceptance. Before Stage 4, the owner signs the project risk notice
  (bricking possible, recovery not guaranteed, warranty implications).
- R9. App errors. If the desktop app reports an error: export the diagnostic bundle first.
  Do not keep retrying the write.
- R10. Record everything. Every physical operation gets a dated private note with evidence
  (readback hashes, photos, logs). Public decisions go to the changelog in both languages;
  private state stays private.

---

## 4. Pre-existing resources (what we reuse, and where it lives)

Everything below already exists in the repo. Nothing in this plan is built from scratch;
the pattern for every step was already executed by the project for another feature.

| Resource | Location | Used for in this plan |
| --- | --- | --- |
| Dev guide, agent rules, changelog | `AGENTS.md`, `docs/en/development.md`, `docs/en/changelog.md` | Rules, architecture, evidence conventions (read first) |
| LUT/DCP/A7Look format docs | `docs/en/lut-formats.md` | CUBE structure (LUT_3D_SIZE 2-129), conversion pipeline reference |
| Firmware build/decrypt/sign toolchain | `dev/firmware/` - `build.py`, `edit_ext2.py`, `sign.py`, `trust_image.py`, `embed_updater.py`, `verify_native.py`, `verify_body_loader.py`, `verify_trust_image.py`, `version_probe.c`, `native/` | Decrypting `BODYDATA.DAT`, composing patched firmware, WBI3/p1chksum/signing, offline validation |
| USB service-mode transport | `src/camera_runtime/transport.py`, `src/fl23/` (incl. `vendor/` Sony-PMCA-RE), `src/fl23/native/` (canonical native worker sources) | Read-only camera reads, full-body backups, service mode |
| Legacy CLI flows | `FL23.cmd`, `lut.py`, `recovery.py` (repo root) | Backup/install/verify/rollback procedures (read-only use in Stages 0-1) |
| USB diagnostics | `dev/usb/` - `usb_field_diagnose.py`, `initial-usb-v1/v2`, `usb-startup-fix-v1`, `tests/` | USB health checks if reads misbehave |
| Camera API client | `dev/ssh/camera.py` (exposes `info`/`task`/`look`/`sound` over SSH; USB path via desktop) | State audit, read-only diagnostics; template for any future `lut` command |
| Look engine | `src/looks/looktool/` - `compilelook.py`, `lookfile.py`, `direct.py`, `fixedlooks.py`, `lutspaces.py`, `device_layout.py` | Validating `.a7look` files; reference for how stills consume color tables |
| Desktop app + job/worker system | `desktop.py`, `src/desktopapp/` (`jobs.py`, `worker.py`, `actions/catalog.py`) | Running the accepted backup/install flows without modifying them |
| CI | `.github/workflows/desktop-preview.yml` | Cross-OS builds of the feature branch (Windows + macOS runners) |
| Offline test suites | `conftest.py` (blocks physical USB in tests), `pytest dev/desktop dev/shutter_sound/tests dev/vertical`, `unittest` in `src/looks/tests`, `src/fl23/tests`, `src/camera_runtime/tests`, `dev/usb/tests` | Regression gate for every commit on the branch |
| Firmware corpus indexers | `feature/pixel-shift`: `dev/pixelshift/extract_firmware_corpus.py`, `index_elf_corpus.py`, `audit.py` | File inventory + ELF section/symbol/string indexing of the C2 firmware |
| Ghidra automation | `feature/pixel-shift`: `PrepareFullAnalysis.java`, `FullProgramAudit.java`, `FullProgramIndex.java` | Full-program reanalysis + coverage audit of the AP image |
| Gate/inhibition audit pattern | `feature/pixel-shift`: `eligibility_replay.py`, `capability_replay.py`, `option_replay.py` | Exact template for "why is this feature gated to another mode" |
| QEMU replay harness pattern | `feature/pixel-shift`: `cp_*_replay.py` suite; `feature/precapture-offline`: `dev/precapture/vm/` | Template for the LUT gate replay + VM integration harness |
| VM/CPU infrastructure | `qemu-aarch64` (already installed at `/usr/bin/qemu-aarch64`), QEMU AArch64 VM guest pattern from the dev guide | Running original code offline (user-mode + VM) |

Not reusable: `feature/pixelshift/collect_cr_reference.py` and the A7CR reference workflow
(A7CR-only). The pixel-shift actuator/CP/H8 work is a different subsystem and is not needed
for this feature (the LUT path is AP-side, AArch64).

---

## 5. Stage 0 - Preparation, sync, baseline, backups (camera: read-only)

Goal: a synced checkout, a working offline environment, a documented camera baseline, and two
verified full-body backups. No camera modifications.

### 0.1 Sync the repo and create the branch
- `git fetch` in `/home/spak/dev/a7c2-tools`. The local checkout is currently 2 commits
  behind `origin/main`; fast-forward to `origin/main` (expect HEAD `e3b2759`).
- Verify clean tree: `git status` shows no local changes.
- Create the branch now (project rule: develop future changes on feature branches):
  `git checkout -b feature/user-lut-photo main`
- All subsequent commits (ported tools, replay harness, patch) land on this branch. Private
  data never does (R6).

### 0.2 Mandatory reading (project rule, re-read on resume)
- `AGENTS.md` in full; `docs/en/development.md` "Current state" section; top of
  `docs/en/changelog.md`; `docs/en/lut-formats.md`.
- Note the constraints that shape this plan: 2.01-only firmware, private fixtures
  (`A7C2_RESEARCH_FIXTURES`), offline evidence != physical acceptance, bilingual docs,
  owner authorization for merges/releases.

### 0.3 Private research workspace (never inside the repo)
Layout under `~/a7c2-research/lut-photo/` (keep it OUTSIDE `a7c2-tools/`):
```
firmware/      official 2.01 DAT, camera backup extracts, diff outputs
indexes/       corpus inventory, ELF/string indexes
ghidra/        Ghidra project + coverage reports
qemu/          replay harness I/O, VM images, evidence JSON
notes/         dated research notes (the private "changelog")
backups/       checksum manifests only; real backups live on disk A and disk B
```
Store the actual backups on two different physical disks; `backups/` holds only manifests.

### 0.4 Environment readiness
- Python: the project uses 64-bit Python 3.11. This machine has 3.12.3 - install 3.11
  (or record and test the delta; prefer matching the docs).
- Dependencies (per dev guide):
  `python -m pip install --no-build-isolation -r desktop-requirements.txt pyinstaller==6.16.0 pytest==8.3.5`
- QEMU: `qemu-aarch64` present (verified `/usr/bin/qemu-aarch64`); confirm AArch64 VM guest
  support for the integration harness (the dev guide's VM pattern).
- Ghidra: NOT installed on this machine - install a current Ghidra 11.x with a compatible
  JDK (17+), or do Ghidra work on another machine and bring reports back.
- AArch64 cross toolchain: `gcc-aarch64-linux-gnu` and Clang (required by the dev guide for
  native diagnostics); Zig 0.13.0 if CI-mirrored builds are needed locally.
- Run the offline suites on the clean checkout (this is the regression baseline):
  - `python -m pytest dev/desktop dev/shutter_sound/tests dev/vertical -q`
  - `python -m unittest discover -s src/looks/tests` (also `src/fl23/tests`,
    `src/camera_runtime/tests`, `dev/usb/tests`)
  - `python desktop.py --offline-self-test`

**Checkpoint CP-0a (environment):** clean synced checkout; branch created; all offline suites
pass; Ghidra reachable. Record versions (git HEAD, Python, QEMU, Ghidra) in `notes/env.md`.

### 0.5 Camera state audit (READ-ONLY, rule R1)
Using the existing 3.10 desktop app (no new tooling):
- Record body identity/serial in `notes/camera-baseline.md`.
- Capture `a7c2-api info` (USB or SSH): available look slots, sound selections/operations,
  native-photo support, task state.
- Document what is currently installed on this body (looks, sounds, vertical, SSH, trust
  state). This is the "known-good starting configuration" that the Tier-1 candidate must
  preserve (R7).
- Export a diagnostic bundle as the Stage 0 snapshot.

**Checkpoint CP-0b (baseline):** `notes/camera-baseline.md` complete; info output archived.

### 0.6 Full-body backups (READ-ONLY) - the single most important step
Project standard: two independently reconstructable verified backups (shared compressed store
plus per-slot checkpoints), as performed by the legacy FL23/desktop USB flows.
- Perform backup #1 via the accepted desktop/legacy flow; verify: sizes, hashes, readback
  consistency.
- Perform backup #2 independently (fresh transaction, per project rules - not a copy of #1).
- Offline reconstruction test: replay the backups against an isolated loop block device
  (the project has run its production workers this way) to prove they are restorable.
- Confirm the original same-body original backup (the First Trust recovery record) is
  preserved untouched; do not let a new backup replace its reference.
- Copy each verified backup to its separate physical disk; store checksum manifests in
  `backups/`.

**Checkpoint CP-0c (protected):** two verified, offline-reconstructed, off-site-mirrored
backups exist. The camera is now "protected." No later step may weaken this state (backup
refresh is only additive, rule R2).

**Stage 0 exit criteria:** CP-0a + CP-0b + CP-0c all recorded in `notes/`.

---

## 6. Stage 1 - Firmware acquisition, extraction, indexing (fully offline)

Goal: two complete firmware corpora (camera ground truth + official 2.01 baseline), a
searchable index of both, and a diff map of how the owner's camera differs from stock 2.01.
No camera interaction after Stage 0.

### 1.1 Acquire both sources
- Source A (ground truth): extract the AP/CP images from the Stage 0 backup. This is the
  firmware actually running on the owner's body, including the installed tool modifications.
- Source B (clean baseline): official ILCE-7CM2 2.01 `BODYDATA.DAT` from Sony. The project's
  composer plans firmware from the official default data, so Source B is what any patch will
  be applied to.
- Both stay in the private workspace (R6).

### 1.2 Extract and cross-check
- Source B: run it through the existing `dev/firmware/` pipeline (`verify_native.py` /
  `verify_body_loader.py` patterns: decrypt FDAT, `createBodyImage`, full readback) to obtain
  the unpacked image set.
- Source A: unpack the backup store to the same image layout.
- Cross-check A vs B: the differences MUST be exactly the known installed-tool regions
  (updater key/libraries, look/sound/portrait/voice regions per the 3.10 composition). Any
  unexpected difference stops the plan and gets documented before anything else.
- Deliverable: `firmware/diff-map.md` - region by region: identical / known-tool-modified /
  unknown. This doubles as a safety artifact: it states precisely what the camera already
  changed before this research begins.

**Checkpoint CP-1:** both corpora extracted; diff map complete and reviewed.

### 1.3 Corpus indexing (port from `feature/pixel-shift` onto the new branch)
Port and run (outputs to private `indexes/`):
- `extract_firmware_corpus.py` - complete regular-file inventory (expect ~1,196 files for C2).
- `index_elf_corpus.py` - per-ELF executable sections, symbols, relocations, dependencies,
  unwind ranges, and ASCII string candidates (~564 AArch64 ELF programs/libraries expected).
- `audit.py` / `FullProgramAudit.java` - coverage numbers (decoded instruction bytes,
  functions, indirect flows) for the AP image.
- Known gaps from the pixel-shift work (apply the same caution): other executable sections may
  contain undecoded bytes; a couple of libraries per model had unreadable unwind records;
  section decoding does not resolve every indirect call.

**Checkpoint CP-1b:** indexes complete; string search over the whole corpus works.

### 1.4 First string sweep for LUT markers (offline)
Search the ASCII candidates and raw file bytes for, in priority order:
1. CUBE parser markers: `LUT_3D_SIZE`, `LUT_1D_SIZE`, `DOMAIN_MIN`, `.cube`, `TITLE`
   (the in-camera parser, if present, must recognize these - the documented host-side format
   in `lut-formats.md` is the reference for expected limits, e.g. size 2-129).
2. SD directory/file conventions: the LUT folder name and any per-slot file naming (LUT1/2/3).
3. Menu strings: "User LUT", LUT on/off/1/2/3 option labels, Picture Profile names (PP1-11),
   mode identifiers (still vs movie) - the Creative Look menu structures are already mapped
   by the project, so the same string-search method applies.
4. Video-pipeline identifiers near the hits from 1-3.
Deliverable: ranked candidate list in `notes/lut-string-sweep.md` - ELF, offset, context,
and a one-line hypothesis per hit.

**Checkpoint CP-2 (Stage 1 exit):** top candidate parser/loader identified with addresses;
candidate call-graph starting points recorded. If NO LUT loader exists in the C2 firmware at
all, stop and report (see abort criteria) - the feature would be A7CR-only by construction.

---

## 7. Stage 2 - Deep reverse engineering (Ghidra + QEMU; fully offline)

Goal: a complete, evidence-backed map of the User LUT path, a classification of the mode
gate, and a written GO/NO-GO decision. This stage is the research core; it is where the
effort concentrates and where the plan can legitimately end with a report instead of a patch.

### 2.1 Ghidra project setup
- Create a project in private `ghidra/`; import the AP image (the main AArch64 camera OS)
  from Source B (clean baseline - patch planning happens against stock bytes).
- Run full-program analysis using the ported `PrepareFullAnalysis.java` pattern; record
  `FullProgramAudit.java` coverage output (instructions, functions, computed/indirect flows,
  block map). Import Source A second, read-only, for cross-referencing live-layout evidence.
- Conventions (from the project): copy existing projects before reanalysis; keep all reports
  private; section decoding is evidence, not proof of runtime behavior.

### 2.2 Map the video User LUT pipeline (top-down from the Stage 1 hits)
Answer, with addresses and data-flow notes, each of:
- (a) SD scan: which code enumerates the LUT directory? (VFS/ext2 path, FAT12 card path,
  filename filters, max file size, max slot count.)
- (b) Load + parse: the CUBE parser - confirm supported `LUT_3D_SIZE` range against
  `lut-formats.md`; where parse failures are handled.
- (c) Storage: where the parsed table lives in memory (segment/heap), its maximum size,
  lifetime (loaded once? per boot? per selection?).
- (d) Consumption: every reader of the table - live-view color stage, video encoder input,
  any preview/zoom path. This is the critical map: it shows where "apply LUT" actually happens.
- (e) Selection: the settings/menu item (User LUT Off/1/2/3), how the choice is stored, and
  exactly which code paths read it.
Deliverable: `notes/lut-pipeline-map.md` with an annotated call graph.

### 2.3 Map the stills color path for comparison
Mostly known from the project - verify and extend:
- Creative Look tables (the 1,215-byte native grid + gamma/matrix/CC1 parameters, slots 1-6,
  the "native photo" hook that the camera API advertises).
- How the live view applies the active Creative Look in photo mode (the LV preview stage -
  establish whether LV color processing is shared between still and movie modes).
- Output side: JPEG color pipeline vs RAW (RAW carries no LUT - confirm the native path
  treats RAW and JPEG differently).
Deliverable: `notes/stills-color-map.md` + a diagram of shared vs diverging stages between
the video-LUT path and the stills-look path.

### 2.4 Gate audit (port the pixel-shift inhibition pattern)
Using the `eligibility_replay.py` / `capability_replay.py` / `option_replay.py` pattern:
- Locate the exact check(s) that restrict the User LUT to movie mode - a settings value, a
  mode condition in the LV/encoder code, or a capability table entry.
- Rebuild the decision in a QEMU replay with synthetic settings (the pixel-shift replays show
  the house style: paired cases, original code execution, bounded evidence JSON).
- Classify the gate:
  - Class A: a flag/settings value - a small change (FL2/FL3 class).
  - Class B: a mode condition in reachable code - medium change (a bounded patch site).
  - Class C: structural - the stills path has no LUT stage; wiring one in touches color
    pipeline internals (large; still within the composer's demonstrated capability, but
    higher risk).
  - Class D: ISP/hardware-limited, or the table is only wired to the video encoder input -
    photo-mode OUTPUT not achievable; live-view preview may still be Class B.
Deliverable: gate classification with the exact candidate patch sites (addresses/bytes,
surviving functions, preserved behavior).

### 2.5 QEMU replay harness (on the feature branch, public code, private fixtures)
Build a replay suite following the project's house pattern (user-mode `qemu-aarch64` for
function-level replay; AArch64 VM guest for integration):
- Replay the gate decision under real stock settings: must reproduce today's "movie only"
  behavior (negative control).
- Replay the LV LUT selection with the gate neutralized (emulation only, no camera): confirm
  the live-view path accepts a User LUT in still mode without corrupting other color state.
- Replay the patch site's surrounding functions with the candidate patch applied in the VM:
  confirm only the intended behavior changes.
- All replays emit bounded JSON evidence to private `qemu/`; the harness code itself is
  committed to the branch (as `dev/pixelshift/` was), with fixtures kept out via the
  existing private-fixture convention.

**Checkpoint CP-3 - GO/NO-GO decision (written, signed by owner):**
`notes/go-decision.md` contains: (1) the full pipeline map, (2) gate classification,
(3) exact candidate patch site(s) with evidence, (4) the replay suite results, (5) an explicit
risk note on what the patch touches and what it cannot prove. GO means: proceed to Stage 3.
NO-GO means: Stage 2's report IS the final deliverable; the branch is archived as research.
No camera writes of any kind may happen before this checkpoint (R1).

---

## 8. Stage 3 - Feature branch engineering: offline candidate build

Goal: a candidate firmware on `feature/user-lut-photo` that passes the project's complete
offline validation battery. Still zero camera interaction.

### 3.1 Branch hygiene
- All code from Stage 2 (ported indexers, replay harness) already committed to
  `feature/user-lut-photo` in small, reviewable commits (house style: one concern per commit).
- Public repo contains code only; every private artifact stays in `~/a7c2-research/lut-photo/`
  (R6). Fixtures follow the existing `A7C2_RESEARCH_FIXTURES` convention (tests skip without
  them).

### 3.2 Firmware patch design (follow the 3.10 composer pattern)
- Add the LUT patch as a new module in the local firmware composition path (the
  `firmwarelocal.py` pattern in the dev guide), applied to Source B (official 2.01).
- Hard requirements from the project:
  - Edited-byte conflict detection: the new patch must not modify any byte another feature
    (looks, sounds, portrait, voice cleanup) already modified; the composer rejects overlaps.
  - Capacity accounting: record ext2/FAT12 free blocks/inodes before and after (the
    `capacity.private.json` pattern); the LUT table must fit with headroom.
  - Layout checks generated from the final composed bytes (the composer generates the
    command's checks from final layout).
  - WBI3, `p1chksum` sectors, partition CRC and signing via the existing `dev/firmware/`
    tools (`sign.py`, `trust_image.py`, `embed_updater.py`, `verify_*.py`).
- If runtime switching is wanted (select LUT without reflashing): design an `a7c2-api`
  command extension (`info`/`task`/`look`/`sound` -> add `lut`). Keep the wire buffer small
  (the 1,324-byte look buffer and 50 KiB audio buffer are the house precedent; size the LUT
  buffer from the in-camera parser's maximum). Optional for Tier 1; can be a follow-up.

### 3.3 Offline validation battery (all must pass; any failure stops the stage)
1. QEMU VM: the patched firmware boots in the AArch64 VM guest; the Stage 2 replay suite
   passes against the patched image; full decrypted readback of the build.
2. Instruction replay at and around the patch site: original behavior preserved except the
   intended change.
3. Build reproducibility: two independent builds of the same candidate produce identical
   bytes (the project's standard for release candidates).
4. Regression: the full offline test battery (Stage 0.4 suites + `--offline-self-test`).
5. CI: `desktop-preview.yml` builds pass on the Windows and macOS runners for the branch.
6. Inverse documented: the exact restoration procedure for this candidate (existing recovery
   flow + the Stage 0 backups), written down and dry-run checked on paper.

**Checkpoint CP-4 (candidate ready):** candidate `.DAT` built from official 2.01 input with
the LUT feature selected; items 1-6 above recorded in `notes/candidate-evidence.md`. The
candidate is NOT flashed yet.

---

## 9. Stage 4 - Physical qualification (the owner's A7C II)

The only stage with real bricking exposure. Everything here is staged so that the first
physical write is the smallest possible change (Tier 1 = live-view preview only).

### 4.0 Pre-flight (no writes yet; all checks must pass)
- R2 freshness: re-read the affected camera regions now; diff against the CP-0 baseline and
  the CP-4 expectation. Any drift -> refresh backups and re-run 4.0.
- Backup currency: confirm both Stage 0 backups still verify; add a fresh backup pair taken
  immediately before the first write (cheapest insurance available).
- R4 power: full battery; charger connected or within arm's reach; no power events expected.
- R5 recovery dry-run: owner states out loud the sequence - version preparation to 2.00,
  manual 2.01 card update, original-trust restoration, backup locations - and checks each
  artifact exists.
- R8: signed risk acceptance in `notes/`.
- Test card: a clean, fast SD card with a known `.cube` (sizes 17/33/65) ready in the LUT
  directory per the firmware's documented convention (from Stage 2).

**Checkpoint CP-4b (pre-flight signed):** all of the above recorded. Only now do writes begin.

### 4.1 Tier 1 physical - install and verify (smallest surface)
1. Flash the Tier-1 candidate (LUT/LV change only, on top of the currently accepted
   configuration - R7) via the normal installation flow.
2. After the write: FULL readback + verification (R3). Unknown result -> stop, preserve
   diagnostic, do not retry.
3. Cold boot. Verify the camera is alive and original features intact: boot completes,
   menus normal, existing looks/sounds/FL2/FL3 behave, photo capture works, playback works.
4. LUT test in photo mode: select the User LUT -> confirm live-view preview changes as
   expected; switch LUT slots; switch to OFF; confirm no change in video mode (no regression
   of the stock behavior); toggle shooting modes (still/movie/interval) repeatedly.
5. Capture test photos with the LUT active; inspect retained images.
6. Full readback again; confirm saved and runtime settings preserved (project rule).
7. Soak: several hours of normal use, standby/wake cycles, power off/on, battery swap if
   practical.

**Checkpoint CP-5a (Tier 1 physically accepted):** written record with evidence - readback
hashes, test photos, soak log. This record is what goes into the changelog later. If ANY
step fails or the result is unknown: stop immediately, export diagnostics, restore from the
fresh backup if the outcome is known, otherwise preserve state and follow the documented
recovery path only.

### 4.2 Tier 2 physical - still output (only if Tier 1 passed and the design supports it)
- Same staged approach with the Tier-2 candidate (LUT applied to JPEG output):
  install -> readback -> cold boot -> regression check -> capture comparison shots (LUT on
  vs off, and against the nearest Creative Look equivalent if applicable) -> soak.
- RAW check: confirm RAW files are unchanged by the LUT (expected; RAW carries no LUT).
- Color sanity: compare against the same scene shot with the stock pipeline; document
  deviations. Color accuracy is a separate acceptance from functionality (project convention:
  chart/model results are not physical color acceptance).

**Checkpoint CP-5b (Tier 2 physically accepted):** written record + comparison images.

### 4.3 Failure handling (any tier)
- Unknown result or instability: STOP. Preserve the diagnostic bundle. Do not repeatedly
  start installation or recovery (project rule). Do not power-cycle repeatedly.
- Known bad outcome: restore from the freshest verified backup; re-verify with full readback;
  re-run 4.0 before any further attempt.
- If restoration itself is uncertain: leave the camera powered down, preserve all artifacts,
  and stop. Recovery attempts follow only the documented path (version preparation + manual
  2.01 card update), never improvised writes.

### 4.4 Wrap-up
- Changelog (bilingual, `docs/en/changelog.md` + `docs/zh-CN/changelog.md`): physical
  acceptance scope, what was tested, what remains untested (the project records physical
  coverage separately from offline checks and explicitly lists untested combinations).
- Development guide: add the durable decisions (gate classification outcome, patch location,
  accepted scope) to the current-state section; keep it small per the documentation policy.
- Branch decision (owner-only, per AGENTS.md): merge `feature/user-lut-photo` into `main`
  for a release, keep it as a research branch, or archive it. Release packaging is a separate
  decision; do not bump versions for packaging/branding changes.

**Checkpoint CP-6 (close-out):** decision recorded in `notes/` and (if applicable) in the
changelog. The feature branch's future is explicitly decided.

---

## 10. Abort / dead-end criteria

The plan ends early, with the research report as the final deliverable, if any of:
- Stage 1: no User LUT loader/CUBE parser exists in the C2 firmware (feature is A7CR-only by
  construction; document the string-sweep evidence).
- Stage 2, gate Class D: the LUT table is only wired to the video encoder input with no
  reachable stills hook (photo output impossible; live-view-only may still proceed if
  separately classified as Class B).
- Stage 2: the only viable patch site lies in territory the project cannot safely modify
  (kernel, WBI, watchdog, updater internals) - the project explicitly keeps out of these.
- Stage 2: QEMU replays show the stills color path cannot accept a LUT stage without
  unrecoverable layout conflicts (composer conflict detection proves it).
- Stage 4: physical instability at Tier 1 that survives one full restore-and-retry cycle
  under documented conditions -> feature stays research-only; camera restored to its
  pre-research accepted configuration.

Every abort writes `notes/abort-report.md`: what was proven, what was not, what would change
the conclusion (e.g., a newer firmware build, a different body).

## 11. Risks and mitigations

| Risk | Likelihood | Mitigation |
| --- | --- | --- |
| Bricking during a Stage 4 write | Low but real | Two independent verified backups (x2, refreshed before writes), full readback after every write, stop-on-unknown-result, documented recovery path dry-run (R5), power management (R4) |
| Research built on wrong assumptions about LV pipeline | Medium | Negative-control replays (today's behavior first); camera ground-truth (Source A) cross-checks every firmware assumption |
| Patch collides with an installed feature's bytes | Medium | Composer edited-byte conflict detection (hard requirement, Stage 3.2); Tier-1 builds on top of the currently accepted config only (R7) |
| Capacity overflow (ext2/FAT12) | Low | Capacity accounting before/after (project standard); LUT table sized from the in-camera parser maximum |
| Signature/trust failure of the candidate | Low | WBI3/p1chksum/signing via existing `dev/firmware/` tools; offline boot test in VM before any camera involvement |
| Time sink in Stage 2 | High (it is real RE) | GO/NO-GO checkpoint is a first-class deliverable; abort criteria are pre-agreed; effort estimate below |
| Privacy leak (firmware/backup into repo) | Low | R6 hard rule; workspace strictly outside the repo; CI builds from public inputs only |
| State drift between baseline and first write | Medium | R2 fresh readback + diff immediately before any write; re-backup on any drift |

## 12. Effort estimate (rough, honest)

- Stage 0: 1-2 days (most of it waiting on USB sessions and verification).
- Stage 1: 2-5 days (indexing is automated; the diff map and string sweep take care).
- Stage 2: 2-6 weeks. This is the variance driver - it is genuine reverse engineering of a
  subsystem the project has never touched. The pixel-shift branch produced its first
  meaningful replays within about two weeks, but that target was better scoped.
- Stage 3: 1-3 weeks if GO (the composer/signing/validation machinery already exists).
- Stage 4: days to a few weeks including soak; each tier is a discrete session.
- Total: plan for 2-3 months part-time, with the GO/NO-GO checkpoint (end of Stage 2) as
  the point of commitment for all camera-risk work.

## 13. Glossary (for the RE-new reader)

- AP: application processor - the main AArch64 Linux-based camera CPU (where the LUT work is).
- CP: control processor - the secondary (Cortex-A9) core handling some hardware control.
- LV: live view - the real-time preview image; shared between photo and video modes.
- CUBE: the standard text 3D LUT format (`LUT_3D_SIZE`, N^3 rows; documented in
  `docs/en/lut-formats.md`).
- A7Look: the project's compiled camera-look file (native grid + tone/matrix parameters).
- DCP: Adobe camera profile; how LUTs reach RAW files in Lightroom (paired with A7Look).
- BODYDATA.DAT: the official firmware container; encrypted, signed, version-checked.
- FDAT: the decrypted/inner firmware data stage inside the update chain.
- WBI: firmware integrity check (the project applies the WBI3 rule to candidates).
- p1chksum: checksum sectors the updater verifies; written last during installs.
- First Trust: the camera's public-key verification partition; the tool installs its own key.
- Service mode: the low-level USB identity (054C:0336) used for firmware read/write.
- Readback: re-reading written bytes and comparing them - the project's post-write proof.
- QEMU: CPU emulator; used here in user mode (`qemu-aarch64`) and as an AArch64 VM guest.
- Ghidra: the decompiler/disassembler used for static firmware analysis.
- Replay harness: project house pattern - run the original firmware functions under QEMU with
  controlled inputs, checking outputs against bounded JSON evidence.
- Offline evidence: any computer-side proof (emulation, readback, byte checks). By project
  rule it is NOT acceptance; only physical testing is.
- Brick: a camera that no longer boots; possible consequence of firmware modification;
  recovery is not guaranteed.

---

## Appendix A - Key commands and references (verified against the repo)

Repo commands (run from `/home/spak/dev/a7c2-tools` on the feature branch):
```sh
# Stage 0.1 - sync and branch
git fetch
git checkout main && git merge --ff-only origin/main
git checkout -b feature/user-lut-photo main

# Stage 0.4 / 3.3 - offline regression battery (Python 3.11)
python -m pip install --no-build-isolation -r desktop-requirements.txt pyinstaller==6.16.0 pytest==8.3.5
python -m pytest dev/desktop dev/shutter_sound/tests dev/vertical -q
python -m unittest discover -s src/looks/tests
python -m unittest discover -s src/fl23/tests
python -m unittest discover -s src/camera_runtime/tests
python -m unittest discover -s dev/usb/tests
python desktop.py --offline-self-test
```
Firmware pipeline references (all in `dev/firmware/`, see dev guide for full argument sets):
- `verify_native.py` - full offline decode/validation (supports `--body-loader`, `--qemu
  /usr/bin/qemu-aarch64`, private fixture arguments per the dev guide example).
- `verify_body_loader.py` - body-loader header path, `createBodyImage`, work-ring tests.
- `build.py`, `edit_ext2.py`, `sign.py`, `trust_image.py`, `embed_updater.py`
  (names as listed in `dev/firmware/`; confirm exact argument sets in-tree before first use).
- Trust install/restore and version preparation: desktop app flows (First Trust page,
  Recovery page) - use the accepted GUI/CLI paths, not improvised ones.

Camera API reference (read-only for Stages 0-1):
```sh
python dev/ssh/camera.py --ip CAMERA --host-public host-public.json --workspace new-operation
# subcommands: info / task / look / sound (see dev guide section on the shared camera API)
```

Branch tooling to port (from `origin/feature/pixel-shift`, paths relative to repo root):
- `dev/pixelshift/extract_firmware_corpus.py`, `dev/pixelshift/index_elf_corpus.py`,
  `dev/pixelshift/audit.py`
- `dev/pixelshift/PrepareFullAnalysis.java`, `dev/pixelshift/FullProgramAudit.java`,
  `dev/pixelshift/FullProgramIndex.java`
- `dev/pixelshift/eligibility_replay.py`, `dev/pixelshift/capability_replay.py`,
  `dev/pixelshift/option_replay.py` (patterns for the gate audit; the C2/A7CR replay
  arguments there are the model for the LUT replay argument style)
- VM guest pattern: `dev/precapture/vm/` on `origin/feature/precapture-offline` (reference
  only - copy the pattern, not the precapture logic).

Documentation to keep in sync if the branch advances (project policy: keep the set small,
bilingual, no per-feature guides): `README.md`/`README.zh-CN.md`, `docs/{en,zh-CN}/
changelog.md`, `docs/{en,zh-CN}/development.md`, `AGENTS.md`.

## Appendix B - Checkpoint summary

| CP | Name | Gate for | Evidence artifact |
| --- | --- | --- | --- |
| CP-0a | Environment ready | Starting any work | `notes/env.md`; all offline suites green |
| CP-0b | Camera baseline documented | Backups | `notes/camera-baseline.md` + `info` output |
| CP-0c | Two verified, mirrored, reconstructable backups | Any later stage | checksum manifests + loop-device reconstruction log |
| CP-1 | Corpora extracted; diff map reviewed | Indexing | `firmware/diff-map.md` |
| CP-1b | Corpus indexed; string search works | String sweep | `indexes/` inventory + ELF/string indexes |
| CP-2 | LUT loader candidate identified (or abort) | Stage 2 | `notes/lut-string-sweep.md` |
| CP-3 | GO/NO-GO decision | Any Stage 3/4 work | `notes/go-decision.md` (owner-signed) |
| CP-4 | Candidate passes full offline battery | Any camera write | `notes/candidate-evidence.md` |
| CP-4b | Pre-flight signed (freshness, backups, power, recovery, acceptance) | First physical write | pre-flight record |
| CP-5a | Tier 1 physically accepted | Tier 2 | readback hashes, photos, soak log |
| CP-5b | Tier 2 physically accepted | Wrap-up | comparison images + record |
| CP-6 | Branch future decided (merge / research / archive) | Close-out | `notes/` decision + changelog if applicable |

Rule of the plan: a checkpoint is not passed by intention; it is passed when its evidence
artifact exists, is stored, and (where stated) is owner-signed. The next stage may not begin
before the previous checkpoint's artifacts are complete.

