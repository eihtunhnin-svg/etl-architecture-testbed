# etl_lab — architectural pipeline testbed

The testbed accompanying the bachelor thesis *An Empirical Study of
Architectural Design Decisions in Analytical Data Pipelines*. The four
architectural dimensions (validation placement, PSA retention, load mode,
error-handling policy) are exposed as discrete configuration values, and
ten presets operationalise the experimental design.

The testbed uses a deterministic synthetic-data generator (fixed seed), so
every sweep is reproducible. The sweep reproduces the thesis findings: the
85-row delete-insert regression gap, the 10.19% allow-through KPI inflation,
the 419 DWH/DM quality-flagged rows, and the PSA-retention recoverability
contrast. The thesis tables and the testbed output are aligned to the same
code behaviour; the design prioritises code structure, idempotency, and
testability while keeping the reported observations reproducible.

## Design

- **Idempotent schema.** Idempotent DDL using DROP+CREATE for function
  signatures that can evolve, per-file commits in `apply_all`, and explicit
  type contracts (PSA `order_date` is `TEXT` to admit malformed input; DWH
  `order_date` is `DATE` after a single `etl.safe_to_date()` conversion at
  Stage 4). Re-applying the schema never drifts from the live database.
- **Explicit experiment model.** `core/dimensions.py` defines the four
  architectural choices, `config/presets.py` defines the ten configurations,
  and `experiment/design.py` expands those presets into the 13 reportable
  scenario rows used by the thesis. The runner executes declared experiment
  cases rather than hiding the study design inside orchestration code.
- **Proper Python package.** `pip install -e .` once and every script
  works. No `REPO_ROOT/sys.path` boilerplate, no `PYTHONPATH` gymnastics.
- **Tests as spec.** Every module has a test file; presets and
  dimensions are tied to thesis Section 4.3 and Table 4.2 explicitly.

## Requirements

- Python 3.10+
- PostgreSQL 14+
- `pip install -e .` (adds `psycopg2-binary` and `python-dotenv`)

Optional extras:
- `pip install -e ".[ui]"` for the Streamlit single-preset UI
- `pip install -e ".[dev]"` for pytest

## Quick start

```bash
# 1. Install
python3 -m pip install -e ".[dev]"

# 2. Configure
cp .env.example .env       # edit PG* values for your install
createdb etl_lab

# 3. Apply schema
etl-apply-ddl
etl-check                  # should print "Environment ready."

# 4. Run a single preset (Phase 1, validation late vs early)
etl-sweep --only P1,P2

# 5. Or run the full sweep
etl-sweep
```

Sweep output: one row per reportable scenario, written to
`data/results/preset_runs_<utc>.csv`.

## Tests

```bash
pytest
```

Tests cover dimensions, presets, the declarative experiment design,
runtime helpers, the raw-batch generator, and the integration stage
(Stage 2 early-vs-late behaviour). DB-touching tests are not included by
default — the SQL functions are exercised by `etl-sweep` itself.

## CLI commands

| Command | What |
|---|---|
| `etl-apply-ddl`     | Apply every SQL file in `db/sql/`. Per-file commit. |
| `etl-check`         | Verify package install + DB + schema presence. |
| `etl-generate`      | Generate raw batches (`--batch 1` or all three). |
| `etl-reset`         | Truncate every data + audit table. |
| `etl-sweep`         | Run P1–P10 (or a subset via `--only`). |

## Layout

```
etl_lab/
├── README.md                  this file
├── pyproject.toml             package metadata + deps + pytest config
├── .gitignore
├── .env.example
├── src/etl_lab/
│   ├── __init__.py            package version
│   ├── core/
│   │   ├── dimensions.py      4 Enums + carry-forward baseline constants
│   │   └── runtime.py         env loading, DB connection, project paths
│   ├── config/
│   │   └── presets.py         10 presets dataclass (thesis Table 4.2)
│   ├── experiment/
│   │   ├── design.py          phases, scenarios, reportable cases
│   │   └── results.py         reporting dataclasses + CSV flattening
│   ├── db/
│   │   ├── ddl.py             idempotent SQL applier (per-file commit)
│   │   ├── operations.py      thin Python wrappers around SQL functions
│   │   └── sql/               canonical schema (8 files, ordered)
│   ├── stages/
│   │   ├── extract.py         Stage 1 — raw batch generation
│   │   ├── integrate.py       Stage 2 — integration + early validation
│   │   └── psa_load.py        Stage 3 — PSA load
│   ├── sweep/
│   │   └── runner.py          executes declared experiment cases
│   ├── cli/                   five entrypoints (`etl-apply-ddl`, etc.)
│   └── ui/
│       ├── controller.py      Streamlit single-preset UI (optional)
│       └── styles.py          Streamlit visual skin
├── tests/                     pytest suite
├── docs/                      design documentation
└── data/                      generated batches + sweep outputs (gitignored)
```

## What this implements

- ✅ Project structure + idempotent DDL + 6-artefact instrumentation
- ✅ 10 presets, 13 reportable scenario rows, 4 dimensions, carry-forward baseline
- ✅ Raw batch generation (3 batches, deterministic with seed)
- ✅ Stage 2 integration with early/late/all-three-error-policies
- ✅ Stage 3 PSA load (text-tolerant `order_date` for late path)
- ✅ Stage 4 DWH load: all three load modes + all three error-handling
       policies, with full quality-rule logging under `contain`
- ✅ Stage 5 mart refresh + KPI views, including propagated quality flags
- ✅ Sweep CLI for P1–P10; load-mode presets emit overlap and non-overlap rows
- ✅ Streamlit UI for single-preset interactive inspection
- ✅ 8 unit-test modules

## Out of scope

- A step-by-step UI wizard. The UI is a single-preset interactive runner;
  step-through inspection is not implemented.
- Chart-generation scripts; thesis figures are produced from PowerPoint
  slides directly.
- The synthetic-data generator is seeded for reproducibility rather than
  calibrated to a specific real-world defect distribution; the directional
  findings hold under any reasonable defect distribution.

See `docs/ARCHITECTURE.md` for design notes and `docs/DESIGN_DECISIONS.md`
for the rationale behind each major choice.
