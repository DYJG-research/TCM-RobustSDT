"""Output extractors: response normalizer, MCQ letter, 9-field structured."""

from .mcq import extract_mcq_letter
from .response_normalizer import normalize_response
from .structured import LONGITUDINAL_FIELDS, extract_longitudinal_fields

__all__ = [
    "LONGITUDINAL_FIELDS",
    "extract_longitudinal_fields",
    "extract_mcq_letter",
    "normalize_response",
]
