# Flash-MoE validation workspace

This repo now has a bounded validation path for the follow-up experiment pass:

1. **Validation first**
2. **2-bit rescue second**
3. **Portability / newer-model handoff third**

The goal is to separate repo truth from machine-local folklore.

## What this workspace should prove

- Can the current checkout build from a clean worktree?
- Do local assets actually satisfy the published assumptions?
- Can we reproduce the documented 4-bit path?
- Is a 2-bit payload present and complete enough to test the known JSON/tool-call regression?
- What would a future session need in order to test a newer model cleanly?

## Fast path

Build only:

```bash
cd /Users/johnmalone/conductor/workspaces/flash-moe/validation-pass/metal_infer
make clean infer chat
```

Audit assets:

```bash
python3 /Users/johnmalone/conductor/workspaces/flash-moe/validation-pass/scripts/asset_audit.py \
  --model-root /absolute/path/to/model \
  --weights-root /absolute/path/to/metal_infer
```

Rebuild missing expert payloads on a fresh machine:

```bash
python3 /Users/johnmalone/conductor/workspaces/flash-moe/validation-pass/scripts/rebuild_assets.py \
  --model-root /absolute/path/to/model
```

Also build 2-bit experts:

```bash
python3 /Users/johnmalone/conductor/workspaces/flash-moe/validation-pass/scripts/rebuild_assets.py \
  --model-root /absolute/path/to/model \
  --build-2bit
```

Run the deterministic prompt suite:

```bash
python3 /Users/johnmalone/conductor/workspaces/flash-moe/validation-pass/scripts/run_validation_suite.py \
  --model-root /absolute/path/to/model \
  --weights-root /absolute/path/to/metal_infer \
  --modes 4bit 2bit
```

## Current machine findings (May 21, 2026)

- Build works on **Apple M4 Pro**.
- The published README hardware is **Apple M3 Max / 48 GB unified memory**.
- A local asset bundle was found at:
  - model root: `/Users/johnmalone/Projects/third-party/flash-moe/model`
  - weights root: `/Users/johnmalone/Projects/third-party/flash-moe/metal_infer`
- That bundle currently contains:
  - `model_weights.bin/json`, `tokenizer.bin`, `vocab.bin`
  - initially only **`packed_experts/layer_00.bin`**
  - `layer_01.bin` was successfully rebuilt locally as a proof-of-life receipt
  - no complete 2-bit expert pack

That means the repo can be compiled here, but the machine cannot honestly reproduce the published end-to-end numbers yet.

Observed rebuild receipt on May 21, 2026:

- one 4-bit layer (`layer_01.bin`, 3.38 GiB) rebuilt in **2.3s**
- measured write throughput: **~1.5 GiB/s**
- verification passed for experts `0, 1, 255, 511`

## New 64 GB Mac mini note

The newer 64 GB rowan-den machine should help most in the **runtime validation** phase:

- more unified memory available for the OS page cache
- more headroom before memory pressure during long runs
- likely better reproducibility for the “trust the OS” caching strategy

It does **not** remove the need to rebuild or obtain the full expert payloads. Asset recreation is still primarily a disk-I/O and storage problem.

## Storage requirement note

Full 4-bit `packed_experts/` requires roughly:

- **60 × 3.38 GiB ≈ 203 GiB** of free space

So a machine may have enough RAM to run the validation well, but still fail the rebuild lane if the SSD does not have enough headroom.

## Guardrail added

`metal_infer/infer` now fails fast when expert payloads are incomplete:

- default: refuse to run with fewer than 60 expert layer files
- override: pass `--allow-partial-experts` only for intentional debugging

This prevents bogus timings or misleading outputs from being mistaken for real validation.

## 2-bit rescue lane

Before debugging the known JSON/tool-call corruption, verify that `packed_experts_2bit/` exists with all 60 layers.

If you need to generate it, use the existing script:

```bash
python3 metal_infer/repack_experts_2bit.py --model /absolute/path/to/model
```

For bounded smoke tests, the script also supports `--layer N`, but that is not enough for an honest end-to-end reproduction.

## Newer-model lane

Alternative or newer models should be tested only **after** baseline validation is locked. Reuse the same workflow:

1. prepare a separate model root
2. run `asset_audit.py`
3. run `run_validation_suite.py`
4. compare outputs and setup assumptions against the baseline

That keeps “new model behavior” separate from “broken or incomplete local assets.”
