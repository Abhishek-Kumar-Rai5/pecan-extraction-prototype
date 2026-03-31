"""
extractor/mock_extractor.py

Simulates what an LLM would extract from the Redfearn 1997 paper PDF.
Returns raw dicts — no FieldValue objects yet.

In the real system, this module would call an LLM with the paper PDF
and structured prompts. For this prototype, the data is hardcoded
directly from Table 6 of:

  Redfearn, D.D. et al. (1997). Canopy Architecture and Morphology
  of Switchgrass Populations Differing in Forage Yield.
  Agronomy Journal 89:262-269.
  DOI: 10.2134/agronj1997.00021962008900020018x

The raw dicts intentionally contain the problems that reconstruction
must fix:
  - statname = "LSD" (paper reports LSD, BETYdb needs SE)
  - stat = LSD value (not SE)
  - date = None (paper gives maturity stage, not calendar date)
  - treatment = None (not stated, must be inferred as observational)
  - unit_in_paper = "cm" for leaf_length (BETYdb stores mm)

Three records chosen to demonstrate all four reconstruction cases:
  Record 1: leaf_width, Vegetative stage (LSD->SE, stage->date, treatment)
  Record 2: leaf_width, Elongating stage (same issues, different date)
  Record 3: leaf_length in cm (LSD->SE, stage->date, treatment, cm->mm)
"""

CITATION_DOI = "10.2134/agronj1997.00021962008900020018x"
SITE_AMES = "Iowa State University Agronomy and Agricultural Engineering Research Center"


def get_mock_extracted_records():
    """
    Returns list of raw dicts simulating LLM extraction output.
    Values taken directly from Table 6 of Redfearn 1997 (page 267).
    """
    return [
        {
            # Record 1: Trailblazer, Vegetative, Ames, leaf_width
            # Mean = 5.0mm from Table 6, Ames column, Trailblazer row, Vegetative stage
            "citation_doi": CITATION_DOI,
            "site": SITE_AMES,
            "species": "Panicum virgatum",
            "cultivar": "Trailblazer",
            "treatment": None,          # not stated -> will be inferred as observational
            "variable_name": "leaf_width",
            "mean": 5.0,                # mm, directly from Table 6
            "statname": "LSD",          # paper reports LSD, not SE
            "stat": 1.40,              # LSD(0.05) from Table 6 footer
            "n": 4,                     # 4 replicates, stated in Methods p.264
            "maturity_stage": "Vegetative",
            "location_code": "Ames",
            "date": None,               # stage given, not date -> will be reconstructed
            "unit_in_paper": "mm",      # leaf_width already in mm, no conversion needed
            "access_level": 4,          # Public
            "checked": 0,               # unchecked, default for new entries
            "notes": None,
        },
        {
            # Record 2: Trailblazer, Elongating, Ames, leaf_width
            # Mean = 4.9mm from Table 6
            "citation_doi": CITATION_DOI,
            "site": SITE_AMES,
            "species": "Panicum virgatum",
            "cultivar": "Trailblazer",
            "treatment": None,
            "variable_name": "leaf_width",
            "mean": 4.9,                # mm, directly from Table 6
            "statname": "LSD",
            "stat": 1.40,
            "n": 4,
            "maturity_stage": "Elongating",
            "location_code": "Ames",
            "date": None,
            "unit_in_paper": "mm",
            "access_level": 4,
            "checked": 0,
            "notes": None,
        },
        {
            # Record 3: Trailblazer, Vegetative, Ames, leaf_length
            # Mean = 22.3cm from Table 6 -> must convert to mm for BETYdb
            # This record demonstrates unit conversion on top of all other issues
            "citation_doi": CITATION_DOI,
            "site": SITE_AMES,
            "species": "Panicum virgatum",
            "cultivar": "Trailblazer",
            "treatment": None,
            "variable_name": "leaf_length",
            "mean": 22.3,               # cm in paper -> must become 223.0mm
            "statname": "LSD",
            "stat": 7.5,                # LSD(0.05) for leaf_length from Table 6 footer
            "n": 4,
            "maturity_stage": "Vegetative",
            "location_code": "Ames",
            "date": None,
            "unit_in_paper": "cm",      # triggers unit conversion to mm
            "access_level": 4,
            "checked": 0,
            "notes": None,
        },
    ]
