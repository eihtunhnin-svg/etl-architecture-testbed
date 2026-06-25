# etl_lab Run Guide

This folder is a runnable thesis testbed for architectural design decisions in
analytical data pipelines. It includes the Python package, SQL schema,
deterministic data generator, experiment presets, command-line runner, tests,
and optional Streamlit interface.

## Requirements

- Python 3.10 or newer
- PostgreSQL 14 or newer
- A local PostgreSQL database named `etl_lab`

## Setup

From the project folder:

```bash
python3 -m pip install -e ".[dev,ui]"
cp .env.example .env
```

Edit `.env` if PostgreSQL is not running on the default values shown there.
For example, change `PGPORT` to `5432` if that is the local PostgreSQL port.

Create the database if it does not already exist:

```bash
createdb etl_lab
```

Apply the schema and check the environment:

```bash
etl-apply-ddl
etl-check
```

## Run the experiment sweep

Run all presets:

```bash
etl-sweep
```

Run selected presets only:

```bash
etl-sweep --only P1,P2
```

Sweep outputs are written to `data/results/`.

## Run the Streamlit UI

```bash
streamlit run src/etl_lab/ui/controller.py
```

The UI runs one configuration at a time against the same PostgreSQL database.

## Run tests

```bash
pytest
```

The unit tests do not require a live PostgreSQL database. The full SQL pipeline
is exercised by applying the DDL and running `etl-sweep`.

## Expected reference behaviour

The current code-reconciled findings include:

- Delete-insert loses 85 rows under the correction-overlap scenario.
- Allow-through increases the KPI order count from 3,394 to 3,740.
- Allow-through produces a 10.19% KPI inflation relative to contain.
- 419 key-valid but quality-defective records are carried into DWH/DM with
  quality flags.
- Persistent and transient PSA can yield the same final warehouse count while
  retaining different recovery material.
