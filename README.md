# PEcAn BETYdb Extraction Prototype

**GSoC 2026 — LLM-Assisted Extraction of Agronomic and Ecological Experiments into Structured Data**

---

## What This Demonstrates

Scientific papers do not map directly to database fields. This prototype shows how a human-supervised, LLM-assisted pipeline reconstructs BETYdb records from a real paper — handling the hard cases that require domain reasoning, not just text extraction.

**Paper used:** Redfearn, D.D. et al. (1997). Canopy Architecture and Morphology of Switchgrass Populations Differing in Forage Yield. *Agronomy Journal* 89:262–269. DOI: [10.2134/agronj1997.00021962008900020018x](https://doi.org/10.2134/agronj1997.00021962008900020018x)

---

## The Core Problem This Solves

| Paper says | BETYdb needs | How we handle it |
|-----------|-------------|-----------------|
| `LSD = 1.40` | `SE = 0.1029` | Convert via SE=LSD/√n·t; flag discrepancy |
| `"Vegetative"` stage | `date = 1993-06-09` | Map via Methods section harvest schedule |
| Treatment not stated | `treatment = "observational"` | Infer from absence of experimental design |
| `leaf_length = 22.3 cm` | `leaf_length = 223.0 mm` | Unit conversion cm→mm |

---

## The SE Discrepancy — Most Important Finding

The paper reports LSD=1.40 for leaf_width (n=4). Using the standard formula:

```
SE = LSD / (sqrt(n) * t_critical)
SE = 1.40 / (sqrt(4) * 3.182)
SE = 1.40 / 6.364
SE = 0.2201
```

But BETYdb stores **SE = 0.1029** for this record.

This difference is **officially documented** in the BETYdb Data Entry Guide Appendix C:

> *"these transformations make conservative (variance-inflating) assumptions about study-specific experimental design (especially degrees of freedom) that is not captured in the BETYdb schema"*

The curator used pooled ANOVA error df (much larger than per-cell df=3), producing a smaller SE. Both values are statistically valid. **This prototype detects this discrepancy and flags it for scientist review rather than silently accepting either value.**

---

## Quick Start

```bash
git clone <repo-url>
cd pecan-extraction-prototype
pip install -r requirements.txt
python pipeline.py
pytest tests/ -v
```

---

## File Structure

```
pecan-extraction-prototype/
├── ir/
│   └── schema.py              # FieldValue + TraitRecordIR data structures
├── extractor/
│   └── mock_extractor.py      # Simulates LLM extraction (3 records from Table 6)
├── reconstruction/
│   └── engine.py              # Core: stage->date, LSD->SE, treatment, units
├── validation/
│   └── validator.py           # 6 BETYdb constraint checks + uniqueness
├── export/
│   └── csv_exporter.py        # BETYdb bulk upload CSV format
├── pipeline.py                # Wires everything, prints output + CSV
├── tests/
│   ├── test_reconstruction.py # 20 tests for reconstruction functions
│   └── test_validation.py     # 15 tests for validation + uniqueness
└── README.md
```

---

## Pipeline Flow

```
Raw paper data (mock)
        ↓
mock_extractor.py        [has LSD, stage names, None treatment, cm units]
        ↓
reconstruction/engine.py [fixes all 4 problems, records evidence for each]
        ↓
TraitRecordIR            [every field: value + status + evidence + notes]
        ↓
validation/validator.py  [6 checks from BETYdb Technical Guide Section 14]
        ↓
export/csv_exporter.py   [BETYdb bulk upload CSV per Data Entry Guide 5.2]
```

---

## What Each Field's Status Means

| Status | Meaning |
|--------|---------|
| `extracted` | Value taken directly from paper text or table |
| `inferred` | Value computed or reasoned (LSD→SE, stage→date, etc.) |
| `unresolved` | Could not determine — scientist must review before upload |

---

## Validation Rules (All from Official BETYdb Docs)

| Check | Rule | Source |
|-------|------|--------|
| Required fields | citation, species, mean, treatment, variable, access_level must not be unresolved | Technical Guide 14.4 |
| statname enum | Must be one of: SE, SD, MSE, 95%CI, LSD, MSD | Technical Guide 14.2 |
| n > 1 | If statname is set, n must be > 1 | Technical Guide 14.2 |
| access_level | Must be 1–4 | Technical Guide 14.2 |
| SE discrepancy | Flags computed SE ≠ stored SE | Data Entry Guide Appendix C |
| Uniqueness | No duplicate (site, species, cultivar, treatment, variable, date) | Technical Guide 14.5 |

---

## Documentation Sources Used

All constraints, formats, and rules in this prototype are sourced from official BETYdb documentation:

1. **BETYdb Data Entry Guide** — https://pecanproject.github.io/bety-documentation/dataentry/
2. **BETYdb Technical Guide** — https://pecanproject.github.io/bety-documentation/technical/
3. **BETYdb Data Access Guide** — https://pecan.gitbook.io/betydb-data-access
4. **Appendix C (SE estimation)** — https://pecanproject.github.io/bety-documentation/dataentry/estimating-standard-error-from-other-summary-statistics-p-lsd-msd.html

---

## Dependencies

```
pydantic>=2.0
pytest
```

No other dependencies. All math uses Python's built-in `math` module.

---

## Author

Abhishek Kumar Rai
GSoC 2026 Applicant — PEcAn Project
GitHub: Abhishek-Kumar-Rai5
