"""
tests/test_validation.py

Tests for validation/validator.py

Covers all 6 validation checks plus uniqueness check.
All rules sourced from BETYdb Technical Guide Section 14.

Run with: pytest tests/test_validation.py -v
"""

import pytest
from ir.schema import FieldValue, TraitRecordIR
from validation.validator import validate, check_uniqueness


# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────

def make_field(value, status="extracted", evidence="test", confidence=0.9, notes=None):
    """Helper to build a FieldValue quickly."""
    return FieldValue(
        value=value,
        status=status,
        evidence=evidence,
        confidence=confidence,
        notes=notes,
    )


def make_valid_ir(**overrides):
    """
    Build a complete valid TraitRecordIR.
    All fields extracted, no issues.
    Override any field by passing it as a keyword argument.
    """
    defaults = dict(
        citation_doi=make_field("10.2134/agronj1997.00021962008900020018x"),
        site=make_field("Iowa State University Agronomy and Agricultural Engineering Research Center"),
        species=make_field("Panicum virgatum"),
        cultivar=make_field("Trailblazer"),
        treatment=make_field("observational", status="inferred"),
        variable_name=make_field("leaf_width"),
        mean=make_field(5.0),
        statname=make_field("SE"),
        stat=make_field(0.1029),
        n=make_field(4),
        date=make_field("1993-06-09", status="inferred"),
        dateloc=make_field(5, status="inferred"),
        access_level=make_field(4),
        checked=make_field(0),
        notes=make_field(None),
    )
    defaults.update(overrides)
    return TraitRecordIR(**defaults)


# ─────────────────────────────────────────────────────────────
# validate() tests
# ─────────────────────────────────────────────────────────────

class TestValidate:

    def test_clean_record_is_ready(self):
        """A fully valid record with no issues -> ready"""
        ir = make_valid_ir()
        report = validate(ir)
        assert report["record_status"] == "ready"
        assert report["failures"] == []
        assert report["warnings"] == []

    def test_missing_mean_is_blocked(self):
        """
        mean is unresolved -> required field missing -> blocked.
        Source: Technical Guide 14.4 NOT NULL constraints:
        traits.mean is NOT NULL.
        """
        ir = make_valid_ir(
            mean=make_field(None, status="unresolved", evidence="not found")
        )
        report = validate(ir)
        assert report["record_status"] == "blocked"
        assert any("mean" in f for f in report["failures"])

    def test_missing_species_is_blocked(self):
        """species unresolved -> blocked"""
        ir = make_valid_ir(
            species=make_field(None, status="unresolved", evidence="not found")
        )
        report = validate(ir)
        assert report["record_status"] == "blocked"
        assert any("species" in f for f in report["failures"])

    def test_missing_treatment_is_blocked(self):
        """
        treatment unresolved -> blocked.
        Source: Technical Guide 14.4: traits.treatment_id is NOT NULL.
        """
        ir = make_valid_ir(
            treatment=make_field(None, status="unresolved", evidence="not found")
        )
        report = validate(ir)
        assert report["record_status"] == "blocked"
        assert any("treatment" in f for f in report["failures"])

    def test_invalid_statname_fails(self):
        """
        statname='HSD' is not in the official enum -> failure.
        Source: Technical Guide 14.2: statname must be one of
        SD, SE, MSE, 95%CI, LSD, MSD.
        """
        ir = make_valid_ir(
            statname=make_field("HSD")
        )
        report = validate(ir)
        assert report["record_status"] in ("blocked", "review_needed")
        assert any("INVALID STATNAME" in f for f in report["failures"])

    def test_n_equals_1_with_statname_fails(self):
        """
        n=1 with statname set -> constraint violation.
        Source: Technical Guide 14.2:
        'if n=1, statname should be NULL'
        """
        ir = make_valid_ir(
            n=make_field(1),
            statname=make_field("SE"),
        )
        report = validate(ir)
        assert any("n must be > 1" in f for f in report["failures"])

    def test_access_level_out_of_range_fails(self):
        """
        access_level=5 -> out of range 1-4 -> failure.
        Source: Technical Guide 14.2: 'access_level: Range is 1-4'
        """
        ir = make_valid_ir(
            access_level=make_field(5)
        )
        report = validate(ir)
        assert any("access_level" in f for f in report["failures"])

    def test_access_level_zero_fails(self):
        """access_level=0 -> out of range"""
        ir = make_valid_ir(
            access_level=make_field(0)
        )
        report = validate(ir)
        assert any("access_level" in f for f in report["failures"])

    def test_se_discrepancy_note_gives_review_needed(self):
        """
        SE discrepancy in stat.notes -> review_needed (not blocked).
        The discrepancy is a warning, not a hard failure.
        Source: Data Entry Guide Appendix C — expected behaviour.
        """
        discrepancy_note = (
            "SE DISCREPANCY: Computed SE=0.2201 differs from BETYdb value SE=0.1029. "
            "Per BETYdb Data Entry Guide Appendix C."
        )
        ir = make_valid_ir(
            stat=make_field(0.2201, status="inferred", notes=discrepancy_note)
        )
        report = validate(ir)
        assert report["record_status"] == "review_needed"
        assert len(report["warnings"]) > 0
        assert any("SE DISCREPANCY" in w for w in report["warnings"])
        assert report["failures"] == []

    def test_multiple_failures_all_reported(self):
        """Multiple issues -> all failures collected, not just first"""
        ir = make_valid_ir(
            mean=make_field(None, status="unresolved", evidence="not found"),
            species=make_field(None, status="unresolved", evidence="not found"),
        )
        report = validate(ir)
        assert report["record_status"] == "blocked"
        assert len(report["failures"]) >= 2


# ─────────────────────────────────────────────────────────────
# check_uniqueness() tests
# ─────────────────────────────────────────────────────────────

class TestCheckUniqueness:

    def test_no_duplicates_returns_empty(self):
        """Distinct records -> no duplicates"""
        ir1 = make_valid_ir(
            date=make_field("1993-06-09", status="inferred"),
        )
        ir2 = make_valid_ir(
            date=make_field("1993-07-19", status="inferred"),
        )
        result = check_uniqueness([ir1, ir2])
        assert result == []

    def test_duplicate_detected(self):
        """
        Two identical records -> duplicate warning returned.
        Source: Technical Guide 14.5 uniqueness constraints.
        Natural key includes: site, species, cultivar,
        treatment, variable_name, date.
        """
        ir1 = make_valid_ir()
        ir2 = make_valid_ir()  # identical to ir1
        result = check_uniqueness([ir1, ir2])
        assert len(result) == 1
        assert "DUPLICATE RECORD" in result[0]

    def test_different_variable_not_duplicate(self):
        """Different variable_name -> not a duplicate"""
        ir1 = make_valid_ir(variable_name=make_field("leaf_width"))
        ir2 = make_valid_ir(variable_name=make_field("leaf_length"))
        result = check_uniqueness([ir1, ir2])
        assert result == []

    def test_different_cultivar_not_duplicate(self):
        """Different cultivar -> not a duplicate"""
        ir1 = make_valid_ir(cultivar=make_field("Trailblazer"))
        ir2 = make_valid_ir(cultivar=make_field("Pathfinder"))
        result = check_uniqueness([ir1, ir2])
        assert result == []

    def test_three_records_two_duplicates(self):
        """3 records where 2 are identical -> 1 duplicate found"""
        ir1 = make_valid_ir(date=make_field("1993-06-09", status="inferred"))
        ir2 = make_valid_ir(date=make_field("1993-07-19", status="inferred"))
        ir3 = make_valid_ir(date=make_field("1993-06-09", status="inferred"))  # same as ir1
        result = check_uniqueness([ir1, ir2, ir3])
        assert len(result) == 1
        assert "Record 3" in result[0]
