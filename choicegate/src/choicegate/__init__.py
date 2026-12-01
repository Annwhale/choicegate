# FFRC | Freshwater Fisheries Research Center
# 淡水渔业研究中心 | choicegate
"""Public API for choicegate.

choicegate provides exact count-balance inference, directional contrast
certification, active human-review query recommendation, and within-run paired
record auditing for multi-region behavioral choice assays.
"""

from choicegate.active_review import (
    POLICIES,
    apply_query_answer,
    evaluate_query_candidates,
    recommend_next_query,
    simulate_review_budget,
)
from choicegate.io import (
    load_assay_json,
    load_paired_csv,
    save_assay_json,
    save_report_json,
)
from choicegate.models import (
    AssaySpec,
    InferenceResult,
    PairedAuditSummary,
    QueryCandidateScore,
)
from choicegate.paired_audit import audit_paired_records
from choicegate.solver import (
    ENDPOINTS,
    contrast_status,
    freeze_spec,
    infer_contrasts,
    make_cached_solver,
    normalized_contrast_width,
    thaw_spec,
)

__version__ = "1.0.0"

__all__ = [
    "__version__",
    "ENDPOINTS",
    "POLICIES",
    "AssaySpec",
    "InferenceResult",
    "QueryCandidateScore",
    "PairedAuditSummary",
    "infer_contrasts",
    "make_cached_solver",
    "freeze_spec",
    "thaw_spec",
    "contrast_status",
    "normalized_contrast_width",
    "evaluate_query_candidates",
    "recommend_next_query",
    "apply_query_answer",
    "simulate_review_budget",
    "audit_paired_records",
    "load_assay_json",
    "save_assay_json",
    "load_paired_csv",
    "save_report_json",
]
