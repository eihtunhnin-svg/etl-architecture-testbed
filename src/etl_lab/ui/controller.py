"""Streamlit controller for interactive single-preset inspection.

Run with:
    pip install -e ".[ui]"
    streamlit run src/etl_lab/ui/controller.py
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from etl_lab.config.presets import PRESETS, get
from etl_lab.core.runtime import get_conn, load_env
from etl_lab.db import operations as ops
from etl_lab.experiment.design import (
    DIMENSION_LABELS,
    DIMENSION_VALUE_LABELS,
    PHASES,
    SCENARIO_LABELS,
    cases_for_preset,
)
from etl_lab.sweep.runner import run_preset
from etl_lab.ui.styles import DESIGN_SYSTEM_CSS

KNOBS = (
    "validation",
    "psa_mode",
    "load_mode",
    "error_handling",
)


def _apply_design_system() -> None:
    """Apply the warm paper visual system used by the Streamlit controller."""
    st.markdown(DESIGN_SYSTEM_CSS, unsafe_allow_html=True)


def _config_card(preset) -> None:
    """Show the four knobs, highlighting the one under study this phase."""
    studied = PHASES[preset.phase].dimension
    cols = st.columns(4)
    for col, key in zip(cols, KNOBS):
        value = getattr(preset, key).value
        desc = DIMENSION_VALUE_LABELS[key][value]
        under_study = key == studied
        badge = "under study" if under_study else "baseline held fixed"
        tag_class = "etl-tag etl-tag-study" if under_study else "etl-tag"
        col.markdown(
            f"""
            <div class="etl-knob-card" data-study="{str(under_study).lower()}">
                <div class="etl-knob-label">{DIMENSION_LABELS[key]}</div>
                <div class="etl-knob-value">{desc}</div>
                <span class="{tag_class}">{badge}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _render_result(result) -> None:
    primary = "B3" if result.scenario == "non_overlap" else "B2"
    st.markdown(f"#### {SCENARIO_LABELS.get(result.scenario, result.scenario)}")
    st.caption(f"Reporting unit: {result.reporting_unit}")

    c1, c2, c3 = st.columns(3)
    c1.metric("Warehouse rows after B1", result.b1.dwh_rows_total,
              help="Rows in the DWH fact table once the clean first batch is loaded.")
    net = result.primary.dwh_rows_total - result.b1.dwh_rows_total
    c2.metric(f"Warehouse rows after {primary}", result.primary.dwh_rows_total,
              delta=f"{net:+d} vs B1", delta_color="off",
              help=f"DWH rows after the {primary} load. The delta is the net change from B1.")
    c3.metric(f"Defects logged at DWH gate ({primary})", result.primary.dwh_load_errors,
              help="Rows rejected and recorded in dwh.load_errors during this load. "
                   "Drop and allow-through leave this at 0 by design.")

    c4, c5, c6 = st.columns(3)
    c4.metric("Staging rows (PSA total)", result.primary.psa_rows_total,
              help="All rows currently held in the PSA staging layer across retained batches.")
    c5.metric(f"Defects logged at staging gate ({primary})", result.primary.psa_load_errors,
              help="Rows rejected at the early (Stage 2) gate, recorded in psa.load_errors. "
                   "Only populated under early validation + contain.")
    c6.metric("Analytics rows (DM fact table)", result.primary.dm_fact_orders,
              help="Rows in the dm.fact_orders mart. For partition-overwrite the mart deduplicates the "
                   "retained batch partitions to the latest version per order_id, so the KPI matches upsert.")

    if result.rerun.run_id is not None:
        same = result.rerun.dwh_rows_total == result.primary.dwh_rows_total
        st.caption(
            f"♻️ Idempotency check — re-ran the load on the same staging data: "
            f"warehouse rows {result.rerun.dwh_rows_total} "
            f"({'unchanged ✅' if same else 'CHANGED ⚠️'})."
        )


def _render_observability() -> None:
    """The audit layer: the evidence the run actually recorded.

    Reflects the live database state after the run. For load-mode presets
    (two scenarios) that is the final non-overlap scenario.
    """
    st.divider()
    st.markdown("### Observability & audit trail")
    st.caption("The warehouse counts above are only half the story. This is the evidence the run "
               "left behind — the layer where the consequential differences actually live.")

    conn = get_conn()
    try:
        run_log     = ops.fetch_run_log(conn)
        stage_audit = ops.fetch_stage_audit(conn)
        psa_err     = ops.fetch_load_errors(conn, "psa")
        dwh_err     = ops.fetch_load_errors(conn, "dwh")
        dq          = ops.fetch_dq_dimension_summary(conn)
        flagged_n   = ops.count_flagged_orders(conn)
        flagged_dm  = ops.count_flagged_facts(conn)
        flag_summary = ops.fetch_quality_flag_summary(conn)
        flagged     = ops.fetch_flagged_orders(conn) if flagged_n else []
    finally:
        conn.close()

    t1, t2, t3, t4 = st.tabs([
        f"Run log ({len(run_log)})",
        f"Rejected records ({len(psa_err) + len(dwh_err)})",
        "By DQ dimension",
        f"Quality flags ({flagged_n}/{flagged_dm})",
    ])

    with t1:
        st.caption("Invocation-level audit (etl.run_log) → stage-level (etl.stage_audit). "
                   "One row per pipeline run, linked through run_id to the stage and record audits.")
        if run_log:
            st.dataframe(pd.DataFrame(run_log), width="stretch", hide_index=True)
        else:
            st.info("No runs recorded.")
        if stage_audit:
            with st.expander(f"Stage-by-stage transitions ({len(stage_audit)} rows)"):
                st.dataframe(pd.DataFrame(stage_audit), width="stretch", hide_index=True)

    with t2:
        st.caption("Record-level audit — the rejected rows themselves, each linked to a run_id "
                   "with its validation rule, DQ dimension, and original payload preserved.")
        errs = [{"layer": "staging (PSA)",   **r} for r in psa_err] + \
               [{"layer": "warehouse (DWH)", **r} for r in dwh_err]
        if errs:
            for r in errs:
                r["record_payload"] = str(r["record_payload"])
            st.dataframe(pd.DataFrame(errs), width="stretch", hide_index=True)
        else:
            st.warning("**Empty audit trail.** Nothing was recorded as rejected — under **drop** the "
                       "rejections happen silently, and under **allow-through** the defective rows are "
                       "admitted rather than rejected. The empty table is itself the finding: an "
                       "operator watching this surface sees a clean run that may not be clean.")

    with t3:
        st.caption("Defect counts mapped onto the six-dimension data-quality framework "
                   "(dm.dq_dimension_summary), grouped by run_id.")
        if dq:
            df = pd.DataFrame(dq)
            chart_df = (
                df.groupby(["run_id", "dq_dimension"], dropna=False)["defect_count"]
                .sum()
                .reset_index()
                .pivot(index="dq_dimension", columns="run_id", values="defect_count")
                .fillna(0)
            )
            st.bar_chart(chart_df)
            st.dataframe(df, width="stretch", hide_index=True)
        else:
            st.info("No per-dimension defects recorded — nothing reached an error table this run.")

    with t4:
        st.caption("Allow-through admits defective rows but tags them with quality_flag. "
                   "The evidence is relocated into the DWH and propagated to the mart.")
        if flagged:
            c1, c2 = st.columns(2)
            c1.metric("Flagged DWH rows", flagged_n)
            c2.metric("Flagged DM facts", flagged_dm)
            if flag_summary:
                st.dataframe(pd.DataFrame(flag_summary), width="stretch", hide_index=True)
            st.dataframe(pd.DataFrame(flagged), width="stretch", hide_index=True)
        else:
            st.info("No flagged rows — every admitted warehouse row is quality-valid "
                    "(quality_flag IS NULL). Flags appear only under the allow-through policy.")


def main() -> None:
    load_env()
    st.set_page_config(page_title="etl_lab", layout="wide")
    _apply_design_system()
    st.markdown('<div class="etl-hero-kicker">Architectural pipeline testbed</div>',
                unsafe_allow_html=True)
    st.title("etl_lab")
    st.markdown(
        '<div class="etl-hero-copy">Each run executes the full Extract to Integrate to '
        'Staging to Warehouse to Mart pipeline against the live database for one '
        'configuration.</div>',
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.header("1 · Choose a configuration")
        labels = [
            f"{p.code} · Phase {p.phase} ({PHASES[p.phase].research_question}) — {p.role}"
            for p in PRESETS
        ]
        choice = st.selectbox("Preset", labels, label_visibility="collapsed")
        preset = get(choice.split(" · ")[0])

        st.header("2 · Seed")
        seed = st.number_input("Random seed", value=42, step=1,
                               help="42 reproduces the exact numbers reported in the thesis.")

        st.header("3 · Run")
        run = st.button("Run end-to-end", type="primary", width="stretch")
        st.caption("Executes the full pipeline against the configured PostgreSQL database.")

    phase = PHASES[preset.phase]
    st.subheader(f"Phase {preset.phase} · {phase.research_question} — {phase.question}")
    _config_card(preset)
    st.info(f"**What to watch:** {phase.watch}")

    if not run:
        st.success("Configuration ready. Click **Run end-to-end** in the sidebar to execute it.")
        return

    log_lines: list[str] = []
    log_area = st.empty()

    def on_progress(msg: str) -> None:
        log_lines.append(msg)
        log_area.code("\n".join(log_lines), language="text")

    with st.spinner(f"Running {preset.code} against the database..."):
        # run_preset yields one ExperimentResult for most presets, and two for
        # the load-mode presets (overlap B1->B2 and non-overlap B1->B3).
        results = list(run_preset(preset, seed=int(seed), on_progress=on_progress))

    n = len(results)
    st.success(f"{preset.code} complete — {n} scenario{'s' if n > 1 else ''} below.")
    if len(cases_for_preset(preset)) > 1:
        st.caption("This load-mode preset runs two scenarios: correction-overlap (Phase 3) "
                   "and non-overlap (Phase 4).")

    for result in results:
        st.divider()
        _render_result(result)

    if len(results) > 1:
        st.caption("Note: the audit trail below reflects the final non-overlap scenario "
                   "(each scenario resets the database before it runs).")
    _render_observability()


if __name__ == "__main__":
    main()
