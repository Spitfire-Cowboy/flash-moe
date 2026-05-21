#!/usr/bin/env python3
"""Build and run a small deterministic validation suite for Flash-MoE."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
METAL_INFER = ROOT / "metal_infer"
DEFAULT_PROMPTS = ROOT / "docs" / "validation_prompts.json"
ASSET_AUDIT = ROOT / "scripts" / "asset_audit.py"


def run(cmd: list[str], cwd: Path | None = None, capture: bool = False) -> subprocess.CompletedProcess[str]:
    print("$", " ".join(shlex.quote(part) for part in cmd))
    return subprocess.run(
        cmd,
        cwd=cwd,
        check=False,
        text=True,
        capture_output=capture,
    )


def load_prompts(path: Path) -> list[dict[str, str | int]]:
    data = json.loads(path.read_text())
    prompts = data.get("prompts")
    if not isinstance(prompts, list):
        raise ValueError(f"expected prompts[] in {path}")
    return prompts


def infer_cmd(mode: str, prompt: str, tokens: int, model_root: Path, weights_root: Path) -> list[str]:
    cmd = [
        str(METAL_INFER / "infer"),
        "--model",
        str(model_root),
        "--weights",
        str(weights_root / "model_weights.bin"),
        "--manifest",
        str(weights_root / "model_weights.json"),
        "--vocab",
        str(weights_root / "vocab.bin"),
        "--prompt",
        prompt,
        "--tokens",
        str(tokens),
    ]
    if mode == "2bit":
        cmd.append("--2bit")
    return cmd


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-root", type=Path, required=True)
    parser.add_argument("--weights-root", type=Path, required=True)
    parser.add_argument("--prompts", type=Path, default=DEFAULT_PROMPTS)
    parser.add_argument(
        "--modes",
        nargs="+",
        default=["4bit", "2bit"],
        choices=["4bit", "2bit"],
        help="Quantization modes to test",
    )
    args = parser.parse_args()

    build = run(["make", "clean", "infer", "chat"], cwd=METAL_INFER)
    if build.returncode != 0:
        return build.returncode

    audit_cmd = [
        sys.executable,
        str(ASSET_AUDIT),
        "--model-root",
        str(args.model_root),
        "--weights-root",
        str(args.weights_root),
    ]
    if "2bit" in args.modes:
        audit_cmd.append("--require-2bit")
    audit = run(audit_cmd, cwd=ROOT)
    if audit.returncode != 0:
        return audit.returncode

    prompts = load_prompts(args.prompts)
    any_failures = False
    for mode in args.modes:
        print(f"\n=== {mode} ===")
        for item in prompts:
            label = str(item["label"])
            prompt = str(item["prompt"])
            tokens = int(item.get("tokens", 24))
            cp = run(
                infer_cmd(mode, prompt, tokens, args.model_root, args.weights_root),
                cwd=METAL_INFER,
                capture=True,
            )
            print(f"[{mode}] {label}: exit={cp.returncode}")
            if cp.stdout:
                print("--- stdout ---")
                print(cp.stdout.strip())
            if cp.stderr:
                print("--- stderr ---")
                print(cp.stderr.strip())
            if cp.returncode != 0:
                any_failures = True

    return 1 if any_failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
