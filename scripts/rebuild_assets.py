#!/usr/bin/env python3
"""Convenience wrapper for rebuilding Flash-MoE expert payloads on a fresh machine."""

from __future__ import annotations

import argparse
from pathlib import Path
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REPACK_4BIT = ROOT / "repack_experts.py"
REPACK_2BIT = ROOT / "metal_infer" / "repack_experts_2bit.py"
ASSET_AUDIT = ROOT / "scripts" / "asset_audit.py"
INDEX = ROOT / "expert_index.json"


def run(cmd: list[str]) -> int:
    print("$", " ".join(shlex.quote(str(part)) for part in cmd))
    cp = subprocess.run(cmd, text=True)
    return cp.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-root", type=Path, required=True,
                        help="Model directory containing safetensors shards")
    parser.add_argument("--weights-root", type=Path, default=None,
                        help="Directory containing model_weights.bin/json and tokenizer/vocab files")
    parser.add_argument("--layers", default=None,
                        help='Optional subset for 4-bit rebuild, e.g. "0-4" or "12"')
    parser.add_argument("--build-2bit", action="store_true",
                        help="Also create packed_experts_2bit after 4-bit rebuild")
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate paths/offsets without writing payload files")
    args = parser.parse_args()

    weights_root = args.weights_root or (args.model_root.parent / "metal_infer")

    cmd4 = [
        sys.executable,
        str(REPACK_4BIT),
        "--index",
        str(INDEX),
        "--model-path",
        str(args.model_root),
        "--output",
        str(args.model_root / "packed_experts"),
    ]
    if args.layers:
        cmd4 += ["--layers", args.layers]
    if args.dry_run:
        cmd4.append("--dry-run")
    if run(cmd4) != 0:
        return 1

    if args.dry_run:
        print("Dry run complete; skipping asset audit because no new payload files were written.")
        return 0

    if args.build_2bit:
        cmd2 = [
            sys.executable,
            str(REPACK_2BIT),
            "--model",
            str(args.model_root),
        ]
        if args.layers and "," not in args.layers and "-" not in args.layers:
            cmd2 += ["--layer", args.layers]
        if run(cmd2) != 0:
            return 1

    audit = [
        sys.executable,
        str(ASSET_AUDIT),
        "--model-root",
        str(args.model_root),
        "--weights-root",
        str(weights_root),
    ]
    if args.build_2bit and not args.dry_run and not args.layers:
        audit.append("--require-2bit")
    return run(audit)


if __name__ == "__main__":
    raise SystemExit(main())
