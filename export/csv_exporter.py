"""
export/csv_exporter.py

Produces BETYdb bulk upload compatible CSV files.

Format specification sourced directly from:
  BETYdb Data Entry Guide Section 5.2 (Bulk Upload)
  https://pecanproject.github.io/bety-documentation/dataentry/
  adding-trait-and-yield-data.html#bulk-upload

Key rules enforced (from official spec):
  - citation_doi column used (DOI available for Redfearn 1997)
  - n and SE must both be present or both absent
  - date must be in YYYY-MM-DD format
  - variable column name must EXACTLY match BETYdb variable name
  - access_level defaults to 4 (Public)
  - Blocked records are excluded from export
  - Warnings are placed in the notes column for scientist review

Two separate CSV files are produced (one per trait variable) because:
  "if you have more than one trait variable column, the n and SE
   columns are not allowed" — Data Entry Guide Section 5.2.2.4
"""

import csv
import io


def export_trait_csv(ir_records_with_reports, variable_name):
    """
    Produces a BETYdb bulk upload CSV for one trait variable.

    Args:
        ir_records_with_reports: list of (TraitRecordIR, validation_report) tuples
        variable_name: string, must exactly match BETYdb variable name
                      e.g. "leaf_width" or "leaf_length"

    Returns:
        tuple: (csv_string, exported_count, skipped_count)
    """
    output = io.StringIO()

    # Column order per BETYdb Data Entry Guide Section 5.2 template:
    # "Heading for trait data with citation specified by DOI"
    # citation_doi, cultivar, species, site, treatment, date,
    # [trait variable], n, SE, notes, access_level
    columns = [
        "citation_doi",
        "species",
        "cultivar",
        "site",
        "treatment",
        "date",
        variable_name,  # exact variable name required by BETYdb
        "n",
        "SE",
        "notes",
        "access_level",
    ]

    writer = csv.writer(output)
    writer.writerow(columns)

    exported = 0
    skipped = 0

    for ir, report in ir_records_with_reports:
        # Only export records for this variable
        if ir.variable_name.value != variable_name:
            continue

        # Blocked records cannot be exported
        if report["record_status"] == "blocked":
            skipped += 1
            continue

        # Build notes string: combine all warnings for scientist review
        notes_parts = []
        if ir.notes.value:
            notes_parts.append(ir.notes.value)
        if report["warnings"]:
            notes_parts.append("WARNINGS: " + "; ".join(report["warnings"]))

        notes_text = " | ".join(notes_parts) if notes_parts else ""
        # Truncate to avoid excessively long notes
        notes_text = notes_text[:500]

        writer.writerow([
            ir.citation_doi.value,
            ir.species.value,
            ir.cultivar.value,
            ir.site.value,
            ir.treatment.value,
            ir.date.value,
            ir.mean.value,          # trait variable value
            ir.n.value,             # n (replicates)
            ir.stat.value,          # SE value
            notes_text,
            ir.access_level.value,
        ])
        exported += 1

    return output.getvalue(), exported, skipped


def export_all(ir_records_with_reports):
    """
    Exports all traits, one CSV per variable name.
    Returns dict: {variable_name: (csv_string, exported, skipped)}
    """
    # Collect all unique variable names
    variables = set()
    for ir, _ in ir_records_with_reports:
        if ir.variable_name.value:
            variables.add(ir.variable_name.value)

    results = {}
    for var in sorted(variables):
        csv_str, exported, skipped = export_trait_csv(
            ir_records_with_reports, var
        )
        results[var] = (csv_str, exported, skipped)

    return results
