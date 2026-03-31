"""
ir/schema.py

Defines the Intermediate Representation (IR) data structures.

Every field in a BETYdb record is wrapped in a FieldValue object
that stores not just the value but also:
  - WHERE it came from (evidence)
  - HOW it was determined (status)
  - HOW confident we are (confidence)
  - ANY warnings or notes (notes)

This ensures full traceability and provenance for every field,
which is the core requirement of the BETYdb extraction pipeline.

Status values:
  extracted  -> value taken directly from paper text/table
  inferred   -> value computed or reasoned (e.g. LSD->SE, stage->date)
  unresolved -> value could not be determined, requires scientist review
"""

from pydantic import BaseModel
from typing import Any, Optional, Literal


class FieldValue(BaseModel):
    """
    A single field value with full provenance.
    Used for every field in TraitRecordIR.
    """
    value: Any
    status: Literal["extracted", "inferred", "unresolved"]
    evidence: str
    confidence: float  # 0.0 to 1.0
    notes: Optional[str] = None


class TraitRecordIR(BaseModel):
    """
    Complete Intermediate Representation of one BETYdb trait record.

    Maps to the BETYdb traits table fields.
    All required fields confirmed from:
      - BETYdb Technical Guide Section 14.4 (NOT NULL constraints)
      - BETYdb Data Entry Guide Section 5.1.1
    """
    citation_doi: FieldValue    # links to citation table
    site: FieldValue            # site name, must match sites table
    species: FieldValue         # scientific name
    cultivar: FieldValue        # cultivar/variety name
    treatment: FieldValue       # treatment name, must match treatments table
    variable_name: FieldValue   # trait variable, must match variables table
    mean: FieldValue            # measured value
    statname: FieldValue        # one of: SE, SD, MSE, 95%CI, LSD, MSD
    stat: FieldValue            # statistic value
    n: FieldValue               # number of replicates (must be > 1 if statname set)
    date: FieldValue            # observation date in YYYY-MM-DD format
    dateloc: FieldValue         # date level of confidence (5 = exact day known)
    access_level: FieldValue    # 1-4, 4 = Public
    checked: FieldValue         # 0 = unchecked (default for new entries)
    notes: FieldValue           # free text notes, used for warnings
