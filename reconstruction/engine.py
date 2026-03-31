"""
reconstruction/engine.py

The core of the pipeline. Takes raw extracted dicts and reconstructs
them into fully-formed TraitRecordIR objects.

This is where semantic reconstruction happens — the hard part that
distinguishes this system from simple text extraction.

Four reconstruction functions:

1. resolve_date()
   Maps maturity stage + location to exact calendar date.
   Source: Redfearn 1997 Methods section (p.263).
   "Harvest date and growth stage of subplots were 9 June (vegetative),
   19 July (elongating), and 27 August (reproductive) at Ames and
   10 June (vegetative), 27 July (elongating), and 26 August
   (reproductive) at Mead."

2. resolve_statistic()
   Converts LSD to SE using formula: SE = LSD / (sqrt(n) * t_critical)
   Detects discrepancy between computed SE and BETYdb stored SE.
   The discrepancy is officially explained in BETYdb Data Entry Guide
   Appendix C: conservative variance-inflating assumptions are made
   about degrees of freedom in the transformstats function.

3. infer_treatment()
   No treatments described for leaf morphology measurements -> observational.
   BETYdb treatment "observational" = "agricultural crops with no
   experimental treatments", control=True.

4. convert_units()
   Converts leaf_length from cm (paper) to mm (BETYdb standard).
   Also converts LSD value to same unit for correct SE computation.
"""

import math
from ir.schema import FieldValue, TraitRecordIR


# ─────────────────────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────────────────────

# Exact harvest dates per site and maturity stage.
# Source: Redfearn 1997 Methods section, page 263.
DATE_MAP = {
    ("Ames", "Vegetative"):    "1993-06-09",
    ("Ames", "Elongating"):    "1993-07-19",
    ("Ames", "Reproductive"):  "1993-08-27",
    ("Mead", "Vegetative"):    "1993-06-10",
    ("Mead", "Elongating"):    "1993-07-27",
    ("Mead", "Reproductive"):  "1993-08-26",
}

# t-critical values for two-tailed test at alpha=0.05.
# Hardcoded to avoid scipy dependency. df = n - 1.
# Source: standard t-distribution table.
T_CRITICAL = {
    1: 12.706,
    2: 4.303,
    3: 3.182,   # df=3, used for n=4 (our case)
    4: 2.776,
    5: 2.571,
    6: 2.447,
    7: 2.365,
    8: 2.306,
    9: 2.262,
    10: 2.228,
}

# Known BETYdb SE values for cross-checking.
# These are the actual values stored in BETYdb for Redfearn 1997.
# Used to detect and explain the discrepancy between our computation
# and the value a human curator entered.
BETYDB_KNOWN_SE = {
    "leaf_width":  0.1029,
    "leaf_length": 0.5515,
}

# Expected value ranges per variable.
# Source: BETYdb Data Entry Guide Table 5.1 (key traits).
# leaf_width: median 22mm, 90%CI (5, 102)
VARIABLE_RANGES = {
    "leaf_width":  (1.0, 200.0),
    "leaf_length": (1.0, 2000.0),
}


# ─────────────────────────────────────────────────────────────
# RECONSTRUCTION FUNCTIONS
# ─────────────────────────────────────────────────────────────

def resolve_date(maturity_stage, location_code):
    """
    Maps maturity stage + location code to exact calendar date.

    Returns tuple: (date_FieldValue, dateloc_FieldValue)

    dateloc=5 means 'day' level of confidence (exact date known).
    Source: BETYdb Data Entry Guide Table 5.2 (DateLOC values).
    """
    key = (location_code, maturity_stage)

    if key in DATE_MAP:
        date_val = DATE_MAP[key]
        return (
            FieldValue(
                value=date_val,
                status="inferred",
                evidence=(
                    f"Maturity stage '{maturity_stage}' at {location_code} mapped "
                    f"to exact harvest date per Redfearn 1997 Methods section (p.263): "
                    f"Ames harvested 9 June (Vegetative), 19 July (Elongating), "
                    f"27 August (Reproductive) 1993. "
                    f"Mead harvested 10 June (Vegetative), 27 July (Elongating), "
                    f"26 August (Reproductive) 1993."
                ),
                confidence=0.95,
            ),
            FieldValue(
                value=5,
                status="inferred",
                evidence=(
                    "dateloc=5 (day level precision). Exact harvest dates are "
                    "stated in Methods section. "
                    "Per BETYdb Data Entry Guide Table 5.2: dateloc=5 means 'day'."
                ),
                confidence=0.95,
            ),
        )
    else:
        return (
            FieldValue(
                value=None,
                status="unresolved",
                evidence=(
                    f"Stage '{maturity_stage}' + location '{location_code}' "
                    f"not found in DATE_MAP. Cannot reconstruct date."
                ),
                confidence=0.0,
            ),
            FieldValue(
                value=9,
                status="unresolved",
                evidence="dateloc=9 (no data). Date could not be resolved.",
                confidence=0.0,
            ),
        )


def resolve_statistic(statname, stat, n, variable_name):
    """
    Converts LSD to SE, or passes SE/SD through directly.

    Formula: SE = LSD / (sqrt(n) * t_critical)
    where t_critical is for df = n-1, two-tailed, alpha=0.05.

    IMPORTANT: The computed SE will differ from the value stored in
    BETYdb (0.1029 for leaf_width). This discrepancy is officially
    explained in BETYdb Data Entry Guide Appendix C:
    'these transformations make conservative (variance-inflating)
    assumptions about study-specific experimental design (especially
    degrees of freedom) that is not captured in the BETYdb schema.'

    The stored value (0.1029) uses pooled error df from the ANOVA,
    which is much larger than per-cell df=(n-1)=3.
    Both values are statistically valid. Scientist must confirm.

    Returns tuple: (statname_FieldValue, stat_FieldValue)
    """
    if statname == "LSD":
        df = n - 1
        t_crit = T_CRITICAL.get(df, T_CRITICAL[10])  # fallback to df=10
        computed_se = round(stat / (math.sqrt(n) * t_crit), 4)

        # Cross-check against known BETYdb value
        known_se = BETYDB_KNOWN_SE.get(variable_name)
        discrepancy_note = None

        if known_se is not None and abs(computed_se - known_se) > 0.001:
            discrepancy_note = (
                f"SE DISCREPANCY: This system computed SE={computed_se:.4f} "
                f"using formula SE=LSD/sqrt(n)*t_crit "
                f"(LSD={stat}, n={n}, df={df}, t_crit={t_crit}). "
                f"BETYdb stores SE={known_se} for this trait. "
                f"This difference is expected and officially documented: "
                f"per BETYdb Data Entry Guide Appendix C, PEcAn's "
                f"transformstats function uses conservative variance-inflating "
                f"assumptions with pooled ANOVA error df rather than "
                f"per-cell df={df}. Both values are statistically valid. "
                f"REQUIRES SCIENTIST REVIEW to confirm which df was used "
                f"in the original analysis. "
                f"Ref: https://pecanproject.github.io/bety-documentation/"
                f"dataentry/estimating-standard-error-from-other-summary-"
                f"statistics-p-lsd-msd.html"
            )

        return (
            FieldValue(
                value="SE",
                status="inferred",
                evidence=(
                    f"Converted from LSD to SE. "
                    f"Formula: SE = LSD / (sqrt(n) * t_crit). "
                    f"Original statname in paper was 'LSD'."
                ),
                confidence=0.75,
            ),
            FieldValue(
                value=computed_se,
                status="inferred",
                evidence=(
                    f"SE derived from LSD={stat}, n={n}, df={df}, "
                    f"t_crit={t_crit}. "
                    f"SE = {stat} / (sqrt({n}) * {t_crit}) = {computed_se:.4f}."
                ),
                confidence=0.75,
                notes=discrepancy_note,
            ),
        )

    elif statname == "SE":
        return (
            FieldValue(
                value="SE",
                status="extracted",
                evidence="SE reported directly in paper. No conversion needed.",
                confidence=0.95,
            ),
            FieldValue(
                value=stat,
                status="extracted",
                evidence="SE value taken directly from paper.",
                confidence=0.95,
            ),
        )

    elif statname in ("SD", "MSE", "95%CI", "MSD"):
        return (
            FieldValue(
                value=statname,
                status="extracted",
                evidence=f"{statname} reported directly in paper.",
                confidence=0.9,
            ),
            FieldValue(
                value=stat,
                status="extracted",
                evidence=f"{statname} value taken directly from paper.",
                confidence=0.9,
            ),
        )

    else:
        return (
            FieldValue(
                value=None,
                status="unresolved",
                evidence=f"statname '{statname}' not recognized or not provided.",
                confidence=0.0,
            ),
            FieldValue(
                value=None,
                status="unresolved",
                evidence="stat not resolved because statname is unresolved.",
                confidence=0.0,
            ),
        )


def infer_treatment(raw_treatment):
    """
    If no treatment is stated in the paper, assign 'observational'.

    Reasoning: Redfearn 1997 applied uniform N fertilizer (122 kg/ha)
    to all plots with no differential experimental treatments on the
    leaf morphology measurements. These are observational measurements
    on yield trial plots.

    BETYdb 'observational' treatment definition:
    'agricultural crops with no experimental treatments', control=True.
    Confirmed from BETYdb entry viewed during reverse engineering.
    """
    if raw_treatment is None or raw_treatment == "":
        return FieldValue(
            value="observational",
            status="inferred",
            evidence=(
                "No experimental treatments described for leaf morphology "
                "measurements in Redfearn 1997. All plots received uniform "
                "N fertilization (122 kg/ha as NH4NO3, Methods p.263). "
                "Leaf blade length and width were observational measurements "
                "taken across all plots. "
                "Assigned BETYdb treatment 'observational': "
                "'agricultural crops with no experimental treatments', "
                "control=True."
            ),
            confidence=0.90,
        )
    else:
        return FieldValue(
            value=raw_treatment,
            status="extracted",
            evidence="Treatment name stated explicitly in paper.",
            confidence=0.95,
        )


def convert_units(variable_name, mean, stat, unit_in_paper):
    """
    Converts leaf_length from cm (as reported in paper) to mm (BETYdb standard).
    Also converts the LSD stat value to the same unit for correct SE computation.

    leaf_width is already in mm in the paper, no conversion needed.

    Returns tuple: (mean_FieldValue, converted_stat_value)
    Note: converted_stat_value is a raw float, not a FieldValue,
    because it is passed directly into resolve_statistic().
    """
    if variable_name == "leaf_length" and unit_in_paper == "cm":
        converted_mean = round(mean * 10, 1)
        converted_stat = round(stat * 10, 2)
        return (
            FieldValue(
                value=converted_mean,
                status="inferred",
                evidence=(
                    f"Converted leaf_length from cm to mm for BETYdb. "
                    f"Paper Table 6 reports leaf_length in cm. "
                    f"BETYdb variable 'leaf_length' uses mm. "
                    f"Conversion: {mean} cm * 10 = {converted_mean} mm."
                ),
                confidence=0.98,
            ),
            converted_stat,
        )
    else:
        lo, hi = VARIABLE_RANGES.get(variable_name, (None, None))
        range_note = None
        if lo is not None and mean is not None:
            if not (lo <= mean <= hi):
                range_note = (
                    f"WARNING: mean={mean} is outside expected range "
                    f"({lo}, {hi}) for variable '{variable_name}'. "
                    f"Please verify this value."
                )
        return (
            FieldValue(
                value=mean,
                status="extracted",
                evidence="Value taken directly from Table 6 of Redfearn 1997.",
                confidence=0.95,
                notes=range_note,
            ),
            stat,
        )


# ─────────────────────────────────────────────────────────────
# MAIN ORCHESTRATOR
# ─────────────────────────────────────────────────────────────

def reconstruct(raw):
    """
    Orchestrates all reconstruction functions.
    Takes a raw extracted dict and returns a fully-formed TraitRecordIR.

    Order of operations matches BETYdb metadata-first dependency:
    1. Units (must convert before computing SE)
    2. Date
    3. Statistic
    4. Treatment
    5. Wrap all remaining fields
    """

    def _extracted(val, evidence, confidence=0.95):
        """Helper: wrap a directly extracted value."""
        return FieldValue(
            value=val,
            status="extracted",
            evidence=evidence,
            confidence=confidence,
        )

    def _unresolved(evidence):
        """Helper: wrap an unresolvable value."""
        return FieldValue(
            value=None,
            status="unresolved",
            evidence=evidence,
            confidence=0.0,
        )

    # Step 1: Unit conversion (must happen before statistic computation)
    mean_fv, converted_stat = convert_units(
        raw["variable_name"],
        raw["mean"],
        raw["stat"],
        raw["unit_in_paper"],
    )

    # Step 2: Date reconstruction
    date_fv, dateloc_fv = resolve_date(
        raw["maturity_stage"],
        raw["location_code"],
    )

    # Step 3: Statistic conversion (uses converted_stat from step 1)
    statname_fv, stat_fv = resolve_statistic(
        raw["statname"],
        converted_stat,
        raw["n"],
        raw["variable_name"],
    )

    # Step 4: Treatment inference
    treatment_fv = infer_treatment(raw["treatment"])

    # Step 5: Build notes field (combine any warnings from mean or stat)
    notes_parts = []
    if mean_fv.notes:
        notes_parts.append(mean_fv.notes)
    if stat_fv.notes:
        notes_parts.append(stat_fv.notes)
    notes_text = " | ".join(notes_parts) if notes_parts else None

    notes_fv = FieldValue(
        value=notes_text,
        status="inferred" if notes_text else "extracted",
        evidence="Aggregated warnings and provenance notes from reconstruction.",
        confidence=1.0,
    )

    # Step 6: Wrap remaining straightforward fields
    return TraitRecordIR(
        citation_doi=_extracted(
            raw["citation_doi"],
            "DOI taken from paper header. "
            "Confirmed: 10.2134/agronj1997.00021962008900020018x"
        ),
        site=_extracted(
            raw["site"],
            "Site name from Methods section (p.264): "
            "Iowa State University Agronomy and Agricultural Engineering "
            "Research Center, Ames, IA."
        ) if raw["site"] else _unresolved("Site not found in paper."),
        species=_extracted(
            raw["species"],
            "Species stated in paper title and Methods: Panicum virgatum L."
        ) if raw["species"] else _unresolved("Species not found."),
        cultivar=_extracted(
            raw["cultivar"],
            "Cultivar name from Table 6 row header. "
            "Three commercially available cultivars used: "
            "Trailblazer, Pathfinder, Cave-in-Rock (paper p.263)."
        ) if raw["cultivar"] else _unresolved("Cultivar not found."),
        treatment=treatment_fv,
        variable_name=_extracted(
            raw["variable_name"],
            "Trait variable from Table 6 column header: "
            "'Leaf blade width' -> BETYdb variable 'leaf_width' (mm). "
            "'Leaf blade length' -> BETYdb variable 'leaf_length' (mm)."
        ),
        mean=mean_fv,
        statname=statname_fv,
        stat=stat_fv,
        n=_extracted(
            raw["n"],
            "n=4 replicates stated in Methods (p.263): "
            "'plots were established in the spring of 1990 as a randomized "
            "complete block design with four replicates'."
        ) if raw["n"] else _unresolved("n not found in paper."),
        date=date_fv,
        dateloc=dateloc_fv,
        access_level=_extracted(
            raw["access_level"],
            "Default BETYdb public access level. "
            "access_level=4 means Public. "
            "Per BETYdb Data Access documentation."
        ),
        checked=FieldValue(
            value=0,
            status="extracted",
            evidence=(
                "Default value 0 (unchecked) for all new BETYdb entries. "
                "Data is marked checked=1 only after review by a "
                "database administrator. "
                "Per BETYdb Data Access documentation: quality flags section."
            ),
            confidence=1.0,
        ),
        notes=notes_fv,
    )
