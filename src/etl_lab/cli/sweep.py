"""`etl-sweep` — run one or more presets end-to-end and write a CSV result file."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone

from etl_lab.config.presets import PRESETS
from etl_lab.core.runtime import RESULTS_DIR, load_env
from etl_lab.experiment.design import iter_cases
from etl_lab.experiment.results import result_as_flat_dict
from etl_lab.stages.extract import DEFAULT_SEED
from etl_lab.sweep.runner import run_preset


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the P1-P10 sweep.")
    ap.add_argument("--only", type=str, default=None,
                    help="Comma-separated preset codes (e.g. P1,P2). Default: all.")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--out", type=str, default=None,
                    help="Output CSV path. Default: data/results/preset_runs_<utc>.csv")
    args = ap.parse_args()

    load_env()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = args.out or str(RESULTS_DIR / f"preset_runs_{ts}.csv")

    only = set()
    if args.only:
        only = {s.strip().upper() for s in args.only.split(",") if s.strip()}
    presets = [p for p in PRESETS if not only or p.code in only]
    if not presets:
        print(f"no presets matched --only {args.only}")
        return 2

    planned_cases = list(iter_cases(presets))
    print(
        f"running {len(presets)} preset(s), {len(planned_cases)} scenario row(s), "
        f"seed={args.seed}, out={out_path}"
    )
    rows: list[dict] = []
    for p in presets:
        print(f"\n=== {p.code} ({p.role}) — phase {p.phase} ===")
        for result in run_preset(p, seed=args.seed, on_progress=lambda s: print(f"  {s}")):
            rows.append(result_as_flat_dict(result))

    fieldnames = list(rows[0].keys())
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)
    print(f"\nwrote {len(rows)} rows to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
