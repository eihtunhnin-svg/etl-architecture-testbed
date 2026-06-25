# Design decisions

For each significant decision, this document captures **what**, **why**,
and **alternatives considered**.

---

## Single Enum source for the four dimensions

**What.** `core/dimensions.py` defines four Enums (`ValidationPlacement`,
`StagingRetention`, `LoadMode`, `ErrorHandling`). Their `.value` strings
are the CLI flag values, the SQL function argument values, and the
sweep CSV cell values.

**Why.** Dimension values otherwise have to be repeated across
`presets.py`, each CLI script's `argparse(choices=...)`, the SQL function
signatures, and the thesis prose. Each duplication is a place for drift.
A single Enum source drives everything from one definition.

**Alternatives.** Const strings in `presets.py` only (less type safety),
or a separate JSON config (over-engineered for a static design).

---

## PSA `order_date` is TEXT, DWH `order_date` is DATE

**What.** `psa.orders_src.order_date` is declared `TEXT`; conversion to
`DATE` happens at Stage 4 inside `etl.safe_to_date()` (which returns
`NULL` for unparseable input).

**Why.** "Invalid date format" is one of the documented defect categories
(Table 4.1). Under **late** validation, defective rows must reach PSA
and be caught at the DWH boundary, which is impossible if the PSA load
step rejects them via type coercion. Late validation requires PSA to be
schemally permissive.

**Alternatives.** Cast at PSA load (forces early validation behaviour
into Stage 3) or use `DATE` in PSA and silently drop malformed strings
at COPY time (hides defects from the experimenter). Both contradict the
thesis design.

---

## Per-file commit in `apply_all`

**What.** Each SQL file is applied in its own transaction; a failure in
file N rolls back file N only, not files 1..N-1.

**Why.** A single transaction for all DDL files is dangerous: when one
file fails (e.g., a `CREATE OR REPLACE VIEW` that cannot add columns), the
entire DDL state rolls back — silently destroying functions defined in
earlier files and producing confusing "function not found" errors at
sweep time. A per-file commit confines a failure to the offending file.

**Alternatives.** A single transaction for all files (the failure mode
above) or wrapping each file in a savepoint inside one transaction (more
complex, no real benefit).

---

## `DROP FUNCTION IF EXISTS <sig>; CREATE FUNCTION` for evolving signatures

**What.** `etl.run_pipeline` and `etl.load_to_dwh` use an explicit
`DROP FUNCTION IF EXISTS <signature>; CREATE FUNCTION` pattern (not
`CREATE OR REPLACE FUNCTION`).

**Why.** `CREATE OR REPLACE FUNCTION` cannot change the signature.
If a function gains or loses a parameter (e.g. adding `p_run_id` to
`etl.load_to_dwh`), the live DB ends up with **both** signatures and
subsequent calls become ambiguous. Explicitly dropping every prior
signature first keeps exactly one definition live.

**Alternatives.** Schema migrations (heavyweight for a research testbed)
or doing nothing and accepting ambiguous overloaded signatures (the
failure mode above).

---

## Sweep CLI emits one CSV row per scenario (uniform schema)

**What.** Standard presets produce one row. Load-mode presets produce two:
one for correction-overlap (`B1 -> B2`) and one for non-overlap
(`B1 -> B3`). Every row uses the same metric prefixes: `b1_*`,
`primary_*`, and `rerun_*`; the `scenario` and `phase` columns identify
whether `primary_*` means B2 or B3.

**Why.** Stable CSV schema makes downstream analysis trivial — a single
`pandas.read_csv` and group-by is enough to reproduce every result
table in the thesis.

**Alternatives.** Phase-specific CSV layouts (a different CSV per phase)
or a long-format CSV (one row per batch). Either requires more code in
the analysis layer.

---

## Experiment cases are declared before execution

**What.** `experiment/design.py` describes phases, batch scenarios, and
reportable experiment cases. `sweep/runner.py` executes those cases but
does not decide which cases exist.

**Why.** The thesis distinguishes methodology from testbed
implementation, so the code should do the same. Keeping the experiment
shape in a small declarative module makes the unit of observation
explicit: a pipeline invocation is the execution unit, while a scenario
row such as `B1->B2` or `B1->B3` is the reporting unit.

**Alternatives.** Keep the P5/P6/P7 special case inside the runner
(compact but conceptually hidden), or move the full design into an
external YAML file (more flexible than needed for a fixed bachelor
thesis experiment).

---

## RQ2 uses structural recoverability, not simulated process faults

**What.** PSA retention is evaluated by comparing the staging state after
`B1 -> B2`: persistent retention keeps B1 and B2 in PSA; transient
retention truncates PSA before B2 and therefore keeps only B2.

**Why.** This is the recovery-relevant mechanism. Once a current batch is
staged, that current batch can be re-driven through Stage 4 in either
retention mode. The architectural difference is whether prior-batch
material still exists in the staging layer when a later load begins. A
separate simulated abort would add ceremony without changing this
mechanism, and would be easy to overclaim as a broader fault-tolerance
experiment.

**Consequence.** The thesis should describe RQ2 as evidence about
historical reprocessing material and recoverability surfaces, not as a
fault-injection experiment. Process crashes, network partitions,
concurrent writes, and post-commit corruption stay out of scope.

---

## Audit metrics are run-scoped where possible

**What.** `etl.run_pipeline` attaches Stage 2 PSA rejects to the current
`run_id`, writes `rows_psa`, `rows_dwh`, and `errors_count` into
`etl.run_log`, reports load-error counts by `run_id` for sweep metrics,
and records failed invocations with `outcome = 'failed'` plus the SQL
error message.

**Why.** Batch-scoped error counts are useful for layer inspection but
misleading for invocation metrics: idempotency reruns would otherwise
inherit the first run's errors and appear to reject more rows than that
single invocation did. Run-scoped counts make `etl.run_log`,
`etl.stage_audit`, and record-level load errors form one audit hierarchy.
Failed-run logging makes the invocation table operationally honest: an
invalid configuration or runtime error leaves evidence instead of
disappearing behind a client-side exception.

---

## Stage 2 uses cumulative reference data (batches 1..N)

**What.** The Stage 2 integration gate validates customer/product
existence and activity against the dims of **all batches up to and
including the current one**, with later batches overriding earlier ones.

**Why.** Stage 4 validates against `dwh.customers` / `dwh.products`,
which accumulate across loads (dim upsert). If Stage 2 saw only the
current batch's dims, an order in B2 referencing a customer delivered
in B1 would fail the early gate but pass the late gate — making the
early placement strictly more aggressive than the late one and breaking
the convergence-of-correctness result for RQ1 (both placements must
reject exactly the injected defects, nothing more). Cumulative scoping
keeps the two gates equivalent in reference visibility, so the
placement decision isolates *where* defects are caught, not *which*
defects are caught.

**Generator invariants that support this.** Clean rows reference only
ACTIVE entities (activity is deterministic: `id % 20 == 0` -> inactive),
so the only rows either gate rejects are the intentionally injected
defects; rejected == injected, and the defect ground truth stays exact.

---

## All phases start from B1, then load the scenario batch

**What.** Every preset starts with a B1 load. Standard phases then load
B2; the load-mode presets additionally run a separate non-overlap
scenario with B3.

**Why.** The seminar deck and thesis Section 3.3.5 (Table 3.4) document
B1 as the "reference batch" for **all** phases, not just Phase 2–4.
Starting every phase from B1 keeps the testbed consistent with that
documentation.

**Alternatives.** Begin the non-reference phases from B2 only, but the
thesis documentation already describes B1+B2, so starting from B1 matches
the documentation.

---

## No bootstrap blocks in scripts

**What.** No `REPO_ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(REPO_ROOT))`
at the top of any script. All scripts import `from etl_lab....` and
rely on the package being installed.

**Why.** Duplicating this 4-line bootstrap block across many scripts is
fragile and drifts. Using `pyproject.toml` + `pip install -e .` puts
`etl_lab` on the path exactly once.

**Alternatives.** A repo-root `conftest.py` (works for tests but not
for `python script.py` runs) or `PYTHONPATH=.` on every invocation
(fragile across subprocesses).
