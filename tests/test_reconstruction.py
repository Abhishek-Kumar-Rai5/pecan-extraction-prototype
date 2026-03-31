"""
tests/test_reconstruction.py

Tests for reconstruction/engine.py

Covers all four reconstruction functions:
  - resolve_date()
  - resolve_statistic()
  - infer_treatment()
  - convert_units()

Run with: pytest tests/test_reconstruction.py -v
"""

import pytest
from reconstruction.engine import (
    resolve_date,
    resolve_statistic,
    infer_treatment,
    convert_units,
    reconstruct,
)


# ─────────────────────────────────────────────────────────────
# resolve_date() tests
# ─────────────────────────────────────────────────────────────

class TestResolveDate:

    def test_vegetative_ames_gives_correct_date(self):
        """Vegetative stage at Ames -> 9 June 1993"""
        date_fv, dateloc_fv = resolve_date("Vegetative", "Ames")
        assert date_fv.value == "1993-06-09"
        assert date_fv.status == "inferred"
        assert date_fv.confidence > 0.8

    def test_elongating_ames_gives_correct_date(self):
        """Elongating stage at Ames -> 19 July 1993"""
        date_fv, dateloc_fv = resolve_date("Elongating", "Ames")
        assert date_fv.value == "1993-07-19"
        assert date_fv.status == "inferred"

    def test_reproductive_ames_gives_correct_date(self):
        """Reproductive stage at Ames -> 27 August 1993"""
        date_fv, dateloc_fv = resolve_date("Reproductive", "Ames")
        assert date_fv.value == "1993-08-27"
        assert date_fv.status == "inferred"

    def test_vegetative_mead_gives_correct_date(self):
        """Vegetative stage at Mead -> 10 June 1993 (different from Ames)"""
        date_fv, dateloc_fv = resolve_date("Vegetative", "Mead")
        assert date_fv.value == "1993-06-10"
        assert date_fv.status == "inferred"

    def test_elongating_mead_gives_correct_date(self):
        """Elongating at Mead -> 27 July 1993"""
        date_fv, dateloc_fv = resolve_date("Elongating", "Mead")
        assert date_fv.value == "1993-07-27"

    def test_unknown_stage_gives_unresolved(self):
        """Unknown stage -> unresolved, value=None"""
        date_fv, dateloc_fv = resolve_date("Seed_Ripening", "Ames")
        assert date_fv.value is None
        assert date_fv.status == "unresolved"
        assert date_fv.confidence == 0.0

    def test_unknown_location_gives_unresolved(self):
        """Unknown location -> unresolved"""
        date_fv, dateloc_fv = resolve_date("Vegetative", "Lincoln")
        assert date_fv.value is None
        assert date_fv.status == "unresolved"

    def test_dateloc_is_5_when_date_resolved(self):
        """dateloc=5 (day precision) when date is known"""
        _, dateloc_fv = resolve_date("Vegetative", "Ames")
        assert dateloc_fv.value == 5
        assert dateloc_fv.status == "inferred"

    def test_dateloc_is_9_when_date_unresolved(self):
        """dateloc=9 (no data) when date cannot be resolved"""
        _, dateloc_fv = resolve_date("Unknown", "Ames")
        assert dateloc_fv.value == 9


# ─────────────────────────────────────────────────────────────
# resolve_statistic() tests
# ─────────────────────────────────────────────────────────────

class TestResolveStatistic:

    def test_lsd_converts_to_se_statname(self):
        """LSD input -> statname becomes 'SE'"""
        statname_fv, stat_fv = resolve_statistic("LSD", 1.40, 4, "leaf_width")
        assert statname_fv.value == "SE"
        assert statname_fv.status == "inferred"

    def test_lsd_conversion_formula_correct(self):
        """
        SE = LSD / (sqrt(n) * t_crit)
        For LSD=1.40, n=4, df=3, t_crit=3.182:
        SE = 1.40 / (2.0 * 3.182) = 1.40 / 6.364 = 0.2201
        """
        import math
        _, stat_fv = resolve_statistic("LSD", 1.40, 4, "leaf_width")
        expected = round(1.40 / (math.sqrt(4) * 3.182), 4)
        assert abs(stat_fv.value - expected) < 0.001
        assert stat_fv.status == "inferred"

    def test_lsd_discrepancy_detected_for_leaf_width(self):
        """
        Computed SE (0.2201) != BETYdb stored SE (0.1029).
        Discrepancy note must be present and contain key info.
        This is the MOST IMPORTANT test in the entire suite.
        """
        _, stat_fv = resolve_statistic("LSD", 1.40, 4, "leaf_width")
        assert stat_fv.notes is not None
        assert "SE DISCREPANCY" in stat_fv.notes
        assert "0.1029" in stat_fv.notes     # BETYdb known value
        assert "0.2200" in stat_fv.notes     # our computed value
        assert "Appendix C" in stat_fv.notes  # official source cited

    def test_lsd_discrepancy_detected_for_leaf_length(self):
        """Discrepancy also detected for leaf_length (BETYdb SE=0.5515)"""
        _, stat_fv = resolve_statistic("LSD", 75.0, 4, "leaf_length")
        assert stat_fv.notes is not None
        assert "SE DISCREPANCY" in stat_fv.notes
        assert "0.5515" in stat_fv.notes

    def test_se_passthrough_unchanged(self):
        """SE reported directly -> passed through as extracted"""
        statname_fv, stat_fv = resolve_statistic("SE", 0.1029, 4, "leaf_width")
        assert statname_fv.value == "SE"
        assert stat_fv.value == 0.1029
        assert stat_fv.status == "extracted"
        assert stat_fv.notes is None

    def test_unknown_statname_gives_unresolved(self):
        """Unrecognized statname -> unresolved"""
        statname_fv, stat_fv = resolve_statistic("UNKNOWN", 1.0, 4, "leaf_width")
        assert statname_fv.value is None
        assert statname_fv.status == "unresolved"

    def test_none_statname_gives_unresolved(self):
        """None statname -> unresolved"""
        statname_fv, stat_fv = resolve_statistic(None, None, 4, "leaf_width")
        assert statname_fv.status == "unresolved"


# ─────────────────────────────────────────────────────────────
# infer_treatment() tests
# ─────────────────────────────────────────────────────────────

class TestInferTreatment:

    def test_none_treatment_gives_observational(self):
        """None treatment -> 'observational' inferred"""
        fv = infer_treatment(None)
        assert fv.value == "observational"
        assert fv.status == "inferred"
        assert fv.confidence > 0.8

    def test_empty_string_treatment_gives_observational(self):
        """Empty string treatment -> 'observational' inferred"""
        fv = infer_treatment("")
        assert fv.value == "observational"
        assert fv.status == "inferred"

    def test_explicit_treatment_is_extracted(self):
        """Explicit treatment name -> extracted, passed through"""
        fv = infer_treatment("nitrogen_high")
        assert fv.value == "nitrogen_high"
        assert fv.status == "extracted"

    def test_observational_evidence_mentions_paper(self):
        """Evidence string must mention the paper context"""
        fv = infer_treatment(None)
        assert "Redfearn" in fv.evidence or "observational" in fv.evidence.lower()


# ─────────────────────────────────────────────────────────────
# convert_units() tests
# ─────────────────────────────────────────────────────────────

class TestConvertUnits:

    def test_leaf_length_cm_converted_to_mm(self):
        """22.3 cm -> 223.0 mm"""
        mean_fv, converted_stat = convert_units("leaf_length", 22.3, 7.5, "cm")
        assert mean_fv.value == 223.0
        assert mean_fv.status == "inferred"

    def test_leaf_length_stat_also_converted(self):
        """LSD 7.5 cm -> 75.0 mm"""
        _, converted_stat = convert_units("leaf_length", 22.3, 7.5, "cm")
        assert converted_stat == 75.0

    def test_leaf_width_mm_not_converted(self):
        """leaf_width in mm -> no conversion, extracted"""
        mean_fv, converted_stat = convert_units("leaf_width", 5.0, 1.40, "mm")
        assert mean_fv.value == 5.0
        assert mean_fv.status == "extracted"
        assert converted_stat == 1.40

    def test_conversion_status_is_inferred(self):
        """Unit conversion marks status as inferred"""
        mean_fv, _ = convert_units("leaf_length", 44.3, 7.5, "cm")
        assert mean_fv.status == "inferred"

    def test_elongating_leaf_length_converts_correctly(self):
        """44.3 cm -> 443.0 mm"""
        mean_fv, _ = convert_units("leaf_length", 44.3, 7.5, "cm")
        assert mean_fv.value == 443.0


# ─────────────────────────────────────────────────────────────
# reconstruct() integration test
# ─────────────────────────────────────────────────────────────

class TestReconstruct:

    def test_full_reconstruction_record_1(self):
        """
        Full pipeline test for Record 1.
        Input: Trailblazer, Ames, Vegetative, leaf_width, LSD=1.40
        Expected: date=1993-06-09, SE≈0.2201, treatment=observational
        """
        raw = {
            "citation_doi": "10.2134/agronj1997.00021962008900020018x",
            "site": "Iowa State University Agronomy and Agricultural Engineering Research Center",
            "species": "Panicum virgatum",
            "cultivar": "Trailblazer",
            "treatment": None,
            "variable_name": "leaf_width",
            "mean": 5.0,
            "statname": "LSD",
            "stat": 1.40,
            "n": 4,
            "maturity_stage": "Vegetative",
            "location_code": "Ames",
            "date": None,
            "unit_in_paper": "mm",
            "access_level": 4,
            "checked": 0,
            "notes": None,
        }
        ir = reconstruct(raw)

        assert ir.date.value == "1993-06-09"
        assert ir.date.status == "inferred"
        assert ir.treatment.value == "observational"
        assert ir.treatment.status == "inferred"
        assert ir.statname.value == "SE"
        assert ir.mean.value == 5.0
        assert ir.checked.value == 0
        assert ir.access_level.value == 4
        # SE discrepancy must be flagged
        assert ir.stat.notes is not None
        assert "SE DISCREPANCY" in ir.stat.notes

    def test_full_reconstruction_record_3_leaf_length(self):
        """
        Full pipeline test for Record 3.
        Input: leaf_length in cm
        Expected: mean=223.0mm (converted from 22.3cm)
        """
        raw = {
            "citation_doi": "10.2134/agronj1997.00021962008900020018x",
            "site": "Iowa State University Agronomy and Agricultural Engineering Research Center",
            "species": "Panicum virgatum",
            "cultivar": "Trailblazer",
            "treatment": None,
            "variable_name": "leaf_length",
            "mean": 22.3,
            "statname": "LSD",
            "stat": 7.5,
            "n": 4,
            "maturity_stage": "Vegetative",
            "location_code": "Ames",
            "date": None,
            "unit_in_paper": "cm",
            "access_level": 4,
            "checked": 0,
            "notes": None,
        }
        ir = reconstruct(raw)

        assert ir.mean.value == 223.0
        assert ir.mean.status == "inferred"
        assert ir.date.value == "1993-06-09"
