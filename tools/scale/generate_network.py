# SPDX-License-Identifier: Apache-2.0
"""Write a fictional pipe-segment CSV. Not a real network.

Default size is 50,000 segments. Output is for a timing test. Do not commit it.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def generate(count: int, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["segment_id", "from_node", "to_node", "diameter_in", "material"])
        for index in range(count):
            writer.writerow(
                [
                    f"HF-SEG-{index:06d}",
                    f"HF-N-{index:06d}",
                    f"HF-N-{index + 1:06d}",
                    "8",
                    "pvc",
                ]
            )
    return dest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate a fictional Hearthfen-scale pipe file.")
    parser.add_argument("--count", type=int, default=50_000)
    parser.add_argument("--out", type=Path, default=Path("build/scale/segments.csv"))
    args = parser.parse_args(argv)
    path = generate(args.count, args.out)
    print(f"Wrote {args.count} segments to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
