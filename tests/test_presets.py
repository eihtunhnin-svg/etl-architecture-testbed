from etl_lab.config.presets import (
    LOAD_MODE_PRESETS,
    PRESETS,
    PRESETS_BY_CODE,
    get,
)
from etl_lab.core.dimensions import ErrorHandling


def test_ten_presets_present():
    assert len(PRESETS) == 10
    codes = [p.code for p in PRESETS]
    assert codes == [f"P{i}" for i in range(1, 11)]


def test_presets_match_design():
    """All ten presets match the phase mapping (Phase 3/4 = load mode)."""
    expected = {
        "P1":  (1, "late",  "persistent", "upsert",              "contain"),
        "P2":  (1, "early", "persistent", "upsert",              "contain"),
        "P3":  (2, "late",  "persistent", "upsert",              "contain"),
        "P4":  (2, "late",  "transient",  "upsert",              "contain"),
        "P5":  (3, "late",  "persistent", "upsert",              "contain"),
        "P6":  (3, "late",  "persistent", "delete_insert",       "contain"),
        "P7":  (3, "late",  "persistent", "partition_overwrite", "contain"),
        "P8":  (5, "late",  "persistent", "upsert",              "contain"),
        "P9":  (5, "late",  "persistent", "upsert",              "drop"),
        "P10": (5, "late",  "persistent", "upsert",              "allow_through"),
    }
    for code, (phase, val, psa, load, err) in expected.items():
        p = get(code)
        assert p.phase == phase, f"{code} phase"
        assert p.validation.value == val,    f"{code} validation"
        assert p.psa_mode.value   == psa,    f"{code} psa_mode"
        assert p.load_mode.value  == load,   f"{code} load_mode"
        assert p.error_handling.value == err, f"{code} error_handling"


def test_load_mode_set():
    assert LOAD_MODE_PRESETS == frozenset({"P5", "P6", "P7"})


def test_phase_4_has_no_dedicated_preset_codes():
    """Phase 4 (load mode under non-overlap) reuses the Phase 3 codes."""
    phase4_codes = [p.code for p in PRESETS if p.phase == 4]
    assert phase4_codes == []


def test_presets_by_code_lookup():
    assert PRESETS_BY_CODE["P5"].code == "P5"
    assert get("P10").error_handling == ErrorHandling.ALLOW_THROUGH


def test_baseline_anchors_share_dimensions():
    """The anchor presets in each phase have identical dimension values."""
    anchors = [get(code) for code in ("P1", "P3", "P5", "P8")]
    dims = {(a.validation, a.psa_mode, a.load_mode, a.error_handling) for a in anchors}
    assert len(dims) == 1, "anchor presets should share the carry-forward baseline"
