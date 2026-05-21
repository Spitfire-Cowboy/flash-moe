#!/usr/bin/env python3
"""Audit local Flash-MoE assets before running validation."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys

NUM_LAYERS = 60


@dataclass
class AuditResult:
    model_root: Path
    experts4_dir: Path
    experts2_dir: Path
    weights_bin: Path
    weights_json: Path
    tokenizer_bin: Path
    vocab_bin: Path
    experts4_count: int
    experts2_count: int


def count_layers(path: Path) -> int:
    if not path.exists():
        return 0
    return len(list(path.glob("layer_*.bin")))


def resolve_assets(model_root: Path, weights_root: Path) -> AuditResult:
    return AuditResult(
        model_root=model_root,
        experts4_dir=model_root / "packed_experts",
        experts2_dir=model_root / "packed_experts_2bit",
        weights_bin=weights_root / "model_weights.bin",
        weights_json=weights_root / "model_weights.json",
        tokenizer_bin=weights_root / "tokenizer.bin",
        vocab_bin=weights_root / "vocab.bin",
        experts4_count=count_layers(model_root / "packed_experts"),
        experts2_count=count_layers(model_root / "packed_experts_2bit"),
    )


def human_bool(value: bool) -> str:
    return "yes" if value else "no"


def print_report(result: AuditResult) -> None:
    print("Flash-MoE asset audit")
    print(f"  model root:      {result.model_root}")
    print(f"  weights root:    {result.weights_bin.parent}")
    print(f"  packed_experts:  {result.experts4_count}/{NUM_LAYERS}")
    print(f"  2bit experts:    {result.experts2_count}/{NUM_LAYERS}")
    print(f"  model_weights.bin:   {human_bool(result.weights_bin.exists())}")
    print(f"  model_weights.json:  {human_bool(result.weights_json.exists())}")
    print(f"  tokenizer.bin:       {human_bool(result.tokenizer_bin.exists())}")
    print(f"  vocab.bin:           {human_bool(result.vocab_bin.exists())}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model-root",
        type=Path,
        required=True,
        help="Directory containing packed_experts/ and optional packed_experts_2bit/",
    )
    parser.add_argument(
        "--weights-root",
        type=Path,
        required=True,
        help="Directory containing model_weights.bin/json and tokenizer/vocab files",
    )
    parser.add_argument(
        "--require-2bit",
        action="store_true",
        help="Fail if packed_experts_2bit is missing or incomplete",
    )
    args = parser.parse_args()

    result = resolve_assets(args.model_root, args.weights_root)
    print_report(result)

    errors: list[str] = []
    for required in [
        result.weights_bin,
        result.weights_json,
        result.tokenizer_bin,
        result.vocab_bin,
    ]:
        if not required.exists():
            errors.append(f"missing required file: {required}")

    if result.experts4_count != NUM_LAYERS:
        errors.append(
            f"expected {NUM_LAYERS} 4-bit expert layer files, found {result.experts4_count} in {result.experts4_dir}"
        )
    if args.require_2bit and result.experts2_count != NUM_LAYERS:
        errors.append(
            f"expected {NUM_LAYERS} 2-bit expert layer files, found {result.experts2_count} in {result.experts2_dir}"
        )

    if errors:
        print("\nAudit failed:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("\nAudit passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
