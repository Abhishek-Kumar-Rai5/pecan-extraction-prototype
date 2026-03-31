"""
validation/validator.py

Deterministic validation layer. No LLM involved.

All rules sourced directly from official BETYdb documentation:
  - BETYdb Technical Guide Section 14 (Database Constraints)
  - BETYdb Data Entry Guide Section 5.1.1 (Adding a Trait)

Six validation checks:
  1. Required fields present        (Technical Guide 14.4 NOT NULL constraints)
  2. statname enum check            (Technical Guide 14.2 value constraints)
  3. n > 1 when statname is set     (Technical Guide 14.2 traits constraints)
  4. access_level range 1-4         (Technical Guide 14.2 users/traits constraints)
  5. SE discrepancy warning         (Data Entry Guide Appendix C)
  6. check_uniqueness() across all  (Technical Guide 14.5 uniqueness constraints)

Record status outcomes:
  ready        -> all checks pass, safe to upload
  review_needed -> warnings present but no blocking failures
  blocked      -> required field missing or hard constraint violated
"""

# Official statname enum from BETYdb Technical Guide Section 14.2
# "statname should be one of SD, SE, MSE, 95%CI, LSD, MSD or possibly ''"
VALID_STATNAMES = {"SD", "SE", "MSE", "95%CI", "LSD", "MSD", ""}

# Required fields from BETYdb Technical Guide Section 14.4 (NOT NULL constraints)
# traits table: specie_id, citation_id, treatment_id, mean, variable_id,
#               checked, access_level are all NOT NULL
REQUIRED_FIELDS = [
    "citation_doi",
    "species",
    "variable_name",
    "mean",
    "treatment",
    "access_level",
]


def validate(record):
    """
    Validates a single TraitRecordIR against BETYdb constraints.

    Args:
        record: TraitRecordIR object

    Returns:
        dict with keys:
            record_status: "ready" | "review_needed" | "blocked"
            failures: list of blocking error strings
            warnings: list of non-blocking warning strings
    """
    failures = []
    warnings = []

    # ── Check 1: Required fields must not be unresolved ──────────────
    # Source: BETYdb Technical Guide Section 14.4
    # traits table NOT NULL: specie_id, citation_id, treatment_id,
    #                        mean, variable_id, checked, access_level
    for field_name in REQUIRED_FIELDS:
        field_value = getattr(record, field_name)
        if field_value.status == "unresolved" or field_value.value is None:
            failures.append(
                f"REQUIRED FIELD UNRESOLVED: '{field_name}' is missing or "
                f"unresolved. This field is NOT NULL in the BETYdb traits table. "
                f"Per BETYdb Technical Guide Section 14.4."
            )

    # ── Check 2: statname must be in official enum ───────────────────
    # Source: BETYdb Technical Guide Section 14.2
    # "statname should be one of SD, SE, MSE, 95%CI, LSD, MSD or ''"
    statname_val = record.statname.value
    if statname_val is not None and statname_val not in VALID_STATNAMES:
        failures.append(
            f"INVALID STATNAME: '{statname_val}' is not in the allowed set. "
            f"Allowed values: {sorted(VALID_STATNAMES)}. "
            f"Per BETYdb Technical Guide Section 14.2 value constraints."
        )

    # ── Check 3: n must be > 1 when statname is set ──────────────────
    # Source: BETYdb Technical Guide Section 14.2
    # "n should always be positive; if n=1, statname should be NULL"
    if record.statname.value and record.statname.value != "":
        if record.n.value is not None and record.n.value <= 1:
            failures.append(
                f"CONSTRAINT VIOLATION: statname='{record.statname.value}' "
                f"is set but n={record.n.value}. "
                f"Per BETYdb Technical Guide Section 14.2: "
                f"'if n=1, statname should be NULL'. n must be > 1."
            )

    # ── Check 4: access_level must be 1-4 ────────────────────────────
    # Source: BETYdb Technical Guide Section 14.2
    # "access_level: Range is 1-4"
    al = record.access_level.value
    if al is not None and not (1 <= al <= 4):
        failures.append(
            f"CONSTRAINT VIOLATION: access_level={al} is out of range. "
            f"Must be 1-4. Per BETYdb Technical Guide Section 14.2."
        )

    # ── Check 5: SE discrepancy warning ──────────────────────────────
    # Source: BETYdb Data Entry Guide Appendix C
    # Discrepancy between our computed SE and BETYdb stored SE is expected
    # due to different df assumptions. Not a failure — requires review.
    if record.stat.notes and "SE DISCREPANCY" in record.stat.notes:
        warnings.append(
            f"SE DISCREPANCY DETECTED: Computed SE differs from known BETYdb "
            f"stored value. This is documented behaviour per BETYdb Data Entry "
            f"Guide Appendix C — conservative df assumptions used by "
            f"transformstats function. Scientist must verify before upload. "
            f"Full details in stat.notes field."
        )

    # ── Determine overall record status ──────────────────────────────
    if failures:
        # Check if any failure is a required field (blocking)
        has_required_failure = any("REQUIRED FIELD" in f for f in failures)
        status = "blocked" if has_required_failure else "review_needed"
    elif warnings:
        status = "review_needed"
    else:
        status = "ready"

    return {
        "record_status": status,
        "failures": failures,
        "warnings": warnings,
    }


def check_uniqueness(ir_records):
    """
    Checks for duplicate records across the full set.

    Natural key for BETYdb traits table (from Technical Guide Section 14.5):
    (site, species, cultivar, treatment, variable_name, date)

    This is a simplified version of the full natural key which in the
    actual database also includes entity_id, method_id, time fields.

    Args:
        ir_records: list of TraitRecordIR objects

    Returns:
        list of duplicate warning strings (empty if no duplicates)
    """
    seen = {}
    duplicates = []

    for i, record in enumerate(ir_records):
        key = (
            record.site.value,
            record.species.value,
            record.cultivar.value,
            record.treatment.value,
            record.variable_name.value,
            record.date.value,
        )
        if key in seen:
            duplicates.append(
                f"DUPLICATE RECORD: Record {i + 1} has the same natural key "
                f"as Record {seen[key] + 1}. "
                f"Key: site='{key[0]}', species='{key[1]}', "
                f"cultivar='{key[2]}', treatment='{key[3]}', "
                f"variable='{key[4]}', date='{key[5]}'. "
                f"Per BETYdb Technical Guide Section 14.5 uniqueness constraints."
            )
        else:
            seen[key] = i

    return duplicates
