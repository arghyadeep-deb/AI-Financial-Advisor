"""Bounded synthetic JSON parser. No PDF, OCR or official-layout inference."""
import json
from hashlib import sha256
from pydantic import ValidationError
from backend.schemas.tax import TaxInputs

MAX_DOCUMENT_BYTES = 32000


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON field')
        result[key] = value
    return result


def parse_document(raw: bytes) -> TaxInputs:
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_DOCUMENT_BYTES:
        raise ValueError('Only a synthetic JSON document of 1..32000 bytes is supported.')
    try:
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique_object)
        inputs = TaxInputs.model_validate(value)
    except (ValueError, UnicodeError, RecursionError, ValidationError) as exc:
        raise ValueError('Invalid synthetic document; provide the exact synthetic JSON schema.') from exc
    if (not inputs.financial_year.startswith('SAMPLE-')
            or any(s.layout != 'synthetic-salary-v1' for s in inputs.sources)):
        raise ValueError('Unsupported document: only synthetic-salary-v1 with an explicit SAMPLE period is accepted.')
    digest = sha256(raw).hexdigest()
    return inputs.model_copy(update={'sources': [s.model_copy(update={'evidence_sha256': digest}) for s in inputs.sources]})
