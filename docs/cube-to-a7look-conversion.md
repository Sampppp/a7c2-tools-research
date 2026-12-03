# Converting `.cube` LUTs to `.a7look` files

This document describes the offline conversion pipeline used by `a7c2-tools` to turn a standalone 3D `.cube` LUT into a Sony A7C II `.a7look` file (plus a companion `.dcp`).

## Overview

```
input.cube  -->  CubeTarget (color-space adaptation)  -->  C2 fitter  -->  .a7look + .dcp
```

1. **Read the CUBE** and interpret its values in the declared input/output color spaces.
2. **Adapt** the LUT into the camera's internal ST/sRGB reference domain.
3. **Fit** native C2 parameters (matrix, CC1, Gamma, residual grid) using mean CIEDE2000.
4. **Write** the fitted parameters, packed 5×9×9 grid, metadata and optional menu icon to `.a7look`.
5. **Publish** a companion `.dcp` for Adobe RAW matching.

## Required inputs

| Item | Location |
|---|---|
| Python 3.11 venv with `numpy`, `scipy`, `torch`, `Pillow` | `gpu-venv/` (CUDA build recommended) |
| Source code | `a7c2-tools/` (submodule) |
| Fitter data | `a7c2-tools/src/looks/looktool/r5fit/data/` (`response.json`, `context.npz`, `inputs.npz`, `template.json`) |
| LUT files | `LUTs/*.cube` |

## Command (single LUT)

```powershell
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONUTF8='1'
$env:A7LOOK_FIT_DEVICE='cuda'
$env:A7LOOK_THREADS='8'

& "C:\Users\spak\a7c2-tools-research\gpu-venv\Scripts\python.exe" `
  "C:\Users\spak\a7c2-tools-research\a7c2-tools\a7look_compile.py" `
  "C:\Users\spak\a7c2-tools-research\LUTs\MyLUT.cube" `
  --input-space  slog3-sgamut3cine `
  --output-space rec709 `
  --name "My Look" `
  --menu-icon-text "ML" `
  --work "C:\Users\spak\a7c2-tools-research\LUTs-convert\MyLUT.work" `
  --output "C:\Users\spak\a7c2-tools-research\LUTs-convert\MyLUT.a7look"
```

## Color-space selection

The CUBE format does not store its color spaces. You must declare them.

| LUT family | Input space | Output space | Reason |
|---|---|---|---|
| `*Slog3*`, `*SL3*` | `slog3-sgamut3cine` | `rec709` | S-Log3 / S-Gamut3.Cine source, Rec.709 output |
| `Kodak_2383_Print`, `Portra_400` | `rec709` | `rec709` | Comments state "Input: Rec.709" |
| `Cinematic-*`, `Moody1` | `adobe-rgb` | `adobe-rgb` | Lightroom export with Adobe RGB profile |

Other supported spaces: `sony-st-srgb`, `rec709`, `display-p3`, `adobe-rgb`, `rec2020`, `slog3-sgamut3`, `slog2-sgamut`, `clog2-cinema`, `clog3-cinema`, `vlog-vgamut`, `flog-fgamut`, `flog2-fgamut`, `logc3-awg3`, `logc4-awg4`, `dlog-dgamut`, `pq-rec2020`, `hlg-rec2020`, etc. See `a7c2-tools/src/looks/looktool/lutspaces.py`.

## Fitting stages (24 total)

The fitter runs 24 stages per LUT (default 12 passes). Each stage is checkpointed, so an interrupted run resumes where it left off.

### 1) `native-start-1` … `native-start-12` (12 stages) — Native-parameter search

**What is optimized:** the *continuous* camera parameters that define a look:

- **`matrix_780f`** — 96 fitted coefficients of the 276-byte native color matrix (block 13).
- **`cc1_direct_raw`** — 8 int16 CC1 values.
- **`gamma_7806_y`** — 128 monotone gamma ordinates (unrestricted curvature).

**How:** L-BFGS-B (SciPy) with analytic gradients from the PyTorch tensor path.  
**One evaluation** = one forward pass + one backward pass of the mean CIEDE2000 objective (plus a small grid penalty). Budget: **2,000 evaluations** per start (`maxfun`/`maxiter = 2000`).

**Why 12 starts?** The loss landscape is non-convex. Each start begins from a different seed:
- Start 1 uses the factory/base parameters.
- Later starts add Gaussian noise to the parameter vector (matrix, CC1, gamma) to explore different basins.

The best start (lowest **validation** mean ΔE00) is kept. This multi-start strategy avoids getting trapped in a poor local minimum. Fewer starts save time but risk a worse fit.

**Why 2,000 evaluations per start?** That is the formal budget in `formal_profile.json`. It is large enough for L-BFGS-B to converge on this 232-dimensional problem while remaining bounded. Lowering it cuts time but may stop before convergence.

### 2) `native-integer-refinement` (1 stage) — Integer acceptance

After the continuous search, parameters are converted to the camera's **integer** representation.  
`refine_native` performs **3 sweeps** (`native_integer_sweeps = 3`) of coordinate descent over the integer parameters, checking the same mean ΔE00 objective. This ensures the exported integers are locally optimal, not just a rounded version of a continuous optimum.

### 3) `grid-1` … `grid-5` (5 stages) — Residual grid fitting

The native parameters alone cannot reproduce every color. A small **5×9×9 signed-integer grid** (405 nodes × 3 channels, values −64…63) is fitted to correct the residual.

Each grid stage runs **180 evaluations** (`grid_evaluations = 180`) of L-BFGS-B over all 1,215 grid integers, using gradients. After optimization, integer "moves" (single-node/channel nudges) are tried to improve the discrete objective.

Five rounds let the grid settle; convergence is checked and early-stopped if the grid stops changing.

### 4) `joint-native-1` … `joint-native-3` (3 stages) — Joint native refinement

Now that a residual grid exists, the native parameters are re-optimized **with the grid held fixed** (120 evaluations each, `native_evaluations = 120`). This lets the matrix/CC1/gamma adapt to the grid's corrections.

### 5) `joint-grid-1` … `joint-grid-3` (3 stages) — Joint grid refinement

After each native refinement, the grid is re-optimized (180 evaluations each) to adapt to the new native parameters. This alternation (native → grid → native → grid) is a block-coordinate descent that jointly refines both.

### Summary table

| Stage group | Count | Eval budget per stage | What is optimized |
|---|---|---|---|
| `native-start-*` | 12 | 2,000 | Continuous native params (multi-start) |
| `native-integer-refinement` | 1 | 3 sweeps | Integer native params |
| `grid-*` | 5 | 180 | Residual 5×9×9 grid |
| `joint-native-*` | 3 | 120 | Native params (with grid fixed) |
| `joint-grid-*` | 3 | 180 | Grid (with native fixed) |
| **Total** | **24** | — | — |

### Why these numbers?

- **12 starts / 2,000 evals**: chosen as the formal profile for a good quality/time trade-off on the C2 response model. More starts/evals improve robustness but with diminishing returns and much longer runtime.
- **5 grid rounds / 3 joint rounds**: enough for the grid and native parameters to converge together; early stopping prevents wasted work.

Progress is written to `<work>/fit-hybrid/progress.jsonl` (one JSON object per update).

## Monitoring

```powershell
# Completed outputs
Get-ChildItem "C:\Users\spak\a7c2-tools-research\LUTs-convert" -Filter *.a7look

# Latest progress for one LUT
Get-Content "C:\Users\spak\a7c2-tools-research\LUTs-convert\Cave_Slog3_LUT.work\fit-hybrid\progress.jsonl" -Tail 3

# Running processes
Get-Process python | Select-Object Id, CPU, StartTime
```

## Performance notes

- GPU is used when `A7LOOK_FIT_DEVICE=cuda` and a CUDA-capable PyTorch is installed.
- `A7LOOK_THREADS=8` is a good default for a 16-core CPU.
- Typical per-LUT time: ~10–20 minutes on a modern GPU (RTX-class).
- The fit is resume-safe: re-running the same command with the same `--work` directory continues from the last checkpoint.

## Output

Each successful run produces:
- `<name>.a7look` — the compiled camera look (JSON, ~native params + packed grid + metadata)
- `<name>.dcp` — companion Adobe camera profile for RAW matching
- `<name>.work/` — intermediate files, checkpoints, and diagnostics
