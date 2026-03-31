"""
pipeline.py

Main pipeline. Wires all components together.

Flow:
  1. Get mock extracted records (simulates LLM output)
  2. Reconstruct each record (stage->date, LSD->SE, treatment, units)
  3. Validate each record (6 constraint checks)
  4. Check uniqueness across all records
  5. Export BETYdb-compatible CSV

Run with: python pipeline.py
"""

from extractor.mock_extractor import get_mock_extracted_records
from reconstruction.engine import reconstruct
from validation.validator import validate, check_uniqueness
from export.csv_exporter import export_all


def run_pipeline():
    print("=" * 65)
    print("PEcAn BETYdb Extraction Prototype")
    print("Paper: Redfearn et al. 1997, Agronomy Journal 89:262-269")
    print("=" * 65)

    # ── Step 1: Extract ───────────────────────────────────────────────
    raw_records = get_mock_extracted_records()
    print(f"\n[EXTRACTOR] {len(raw_records)} records extracted from mock.\n")

    # ── Step 2 & 3: Reconstruct + Validate ───────────────────────────
    ir_records = []
    reports = []

    for i, raw in enumerate(raw_records, 1):
        print(f"{'─' * 65}")
        print(f"RECORD {i}: {raw['cultivar']} | {raw['location_code']} | "
              f"{raw['maturity_stage']} | {raw['variable_name']}")
        print(f"{'─' * 65}")

        # Reconstruct
        ir = reconstruct(raw)

        # Validate
        report = validate(ir)

        ir_records.append(ir)
        reports.append(report)

        # Print reconstruction results
        print(f"  date         : {ir.date.value}  "
              f"(status={ir.date.status})")
        print(f"  mean         : {ir.mean.value} mm  "
              f"(status={ir.mean.status})")
        print(f"  statname     : {ir.statname.value}  "
              f"(status={ir.statname.status})")
        print(f"  stat         : {ir.stat.value}  "
              f"(status={ir.stat.status})")
        print(f"  treatment    : {ir.treatment.value}  "
              f"(status={ir.treatment.status})")
        print(f"  access_level : {ir.access_level.value}  "
              f"(status={ir.access_level.status})")
        print(f"  checked      : {ir.checked.value}  "
              f"(status={ir.checked.status})")

        # Print validation results
        print(f"\n  STATUS: {report['record_status'].upper()}")
        if report["failures"]:
            for f in report["failures"]:
                print(f"  ❌ FAILURE: {f[:100]}...")
        if report["warnings"]:
            for w in report["warnings"]:
                print(f"  ⚠️  WARNING: {w[:100]}...")
        if not report["failures"] and not report["warnings"]:
            print("  ✅ All checks passed.")

        # Print SE note if present
        if ir.stat.notes:
            print(f"\n  📋 STAT NOTE (first 200 chars):")
            print(f"     {ir.stat.notes[:200]}...")

        print()

    # ── Step 4: Uniqueness Check ──────────────────────────────────────
    print(f"{'─' * 65}")
    print("UNIQUENESS CHECK (across all records)")
    print(f"{'─' * 65}")
    duplicates = check_uniqueness(ir_records)
    if duplicates:
        for d in duplicates:
            print(f"  ⚠️  {d[:120]}...")
    else:
        print("  ✅ No duplicate records found.")
    print()

    # ── Step 5: CSV Export ────────────────────────────────────────────
    print(f"{'─' * 65}")
    print("BETYdb BULK UPLOAD CSV EXPORT")
    print(f"{'─' * 65}")
    print("(Format: BETYdb Data Entry Guide Section 5.2)\n")

    paired = list(zip(ir_records, reports))
    export_results = export_all(paired)

    for var_name, (csv_str, exported, skipped) in export_results.items():
        print(f"Variable: {var_name}")
        print(f"  Exported: {exported} records")
        print(f"  Skipped (blocked): {skipped} records")
        print(f"\n{csv_str}")

    # ── Summary ───────────────────────────────────────────────────────
    print(f"{'=' * 65}")
    ready = sum(1 for r in reports if r["record_status"] == "ready")
    review = sum(1 for r in reports if r["record_status"] == "review_needed")
    blocked = sum(1 for r in reports if r["record_status"] == "blocked")
    print(f"SUMMARY: {len(raw_records)} records processed")
    print(f"  ✅ ready        : {ready}")
    print(f"  ⚠️  review_needed: {review}")
    print(f"  ❌ blocked      : {blocked}")
    print(f"{'=' * 65}")


if __name__ == "__main__":
    run_pipeline()
