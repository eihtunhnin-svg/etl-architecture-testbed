"""`etl-generate` — generate one or all raw batches with a fixed seed."""
from __future__ import annotations

import argparse

from etl_lab.stages.extract import BATCH_SHAPES, DEFAULT_SEED, generate


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate raw synthetic batches.")
    ap.add_argument("--batch", type=int, default=None,
                    help="Batch id (1, 2, or 3). Omit to generate all three.")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = ap.parse_args()
    batches = [args.batch] if args.batch is not None else sorted(BATCH_SHAPES.keys())
    for b in batches:
        result = generate(b, seed=args.seed)
        print(f"batch {b}: orders={result.rows_orders} "
              f"customers={result.rows_customers} products={result.rows_products} "
              f"defective={result.defective_orders} -> {result.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
