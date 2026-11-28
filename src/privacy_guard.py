"""Local pattern-based classification and redaction for common PII/PHI."""
from collections import Counter
import re


class PrivacyGuard:
    """Mask supported identifiers before prompt submission or artifact storage.

    This lightweight guard is intentionally dependency-free. It detects common
    structured identifiers and explicitly labelled names; it is not a complete
    named-entity recognizer and cannot guarantee detection of unlabelled names.
    """

    _PATTERNS = (
        ("patient_identifier", re.compile(
            r"(?i)(\b(?:MRN|UHID|patient[_\s-]*(?:ID|number|no\.?)|medical[_\s-]*record(?:[_\s-]*(?:ID|number|no\.?))?|health[_\s-]*ID)(?:\s*[:=#]\s*|\s+(?:(?:is|no\.?|number)\s*)?))([A-Z0-9][A-Z0-9/-]{3,})"
        ), "[REDACTED_PATIENT_ID]"),
        ("government_id", re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"), "[REDACTED_GOVERNMENT_ID]"),
        ("government_id", re.compile(r"(?<!\d)(?:\d{4}[ -]?){2}\d{4}(?!\d)"), "[REDACTED_GOVERNMENT_ID]"),
        ("government_id", re.compile(
            r"(?i)(\b(?:SSN|social security number|Aadhaar|Aadhar|passport(?: number)?|government ID|national ID)\s*[:=#]\s*)([A-Z0-9 -]{5,20})"
        ), "[REDACTED_GOVERNMENT_ID]"),
        ("date_of_birth", re.compile(
            r"(?i)(\b(?:DOB|date of birth|birth date)\s*[:=#]\s*)(\d{1,4}[/-]\d{1,2}[/-]\d{1,4}|[A-Z][a-z]+\s+\d{1,2},?\s+\d{4})"
        ), "[REDACTED_DOB]"),
        ("person_name", re.compile(
            r"((?i:\b(?:patient|customer|client|full)\s+name\s*[:=#]\s*))([A-Z][a-zA-Z'’.-]+(?:\s+[A-Z][a-zA-Z'’.-]+){1,3})"
        ), "[REDACTED_PERSON_NAME]"),
        ("payment_card", re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"), "[REDACTED_PAYMENT_CARD]"),
        ("email", re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"), "[REDACTED_EMAIL]"),
        ("phone", re.compile(
            r"(?<!\w)(?:\+\d{1,3}[ .-]?)?(?:\d{5}[ .-]\d{5}|\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}|\d{3,5}[ .-]\d{3,4}[ .-]\d{3,4})(?!\w)"
        ), "[REDACTED_PHONE]"),
    )

    _SENSITIVE_FIELDS = {
        "patientname": "person_name", "customername": "person_name", "clientname": "person_name",
        "fullname": "person_name", "firstname": "person_name", "lastname": "person_name",
        "email": "email", "emailaddress": "email", "phone": "phone", "phonenumber": "phone",
        "mobile": "phone", "mobilenumber": "phone", "dob": "date_of_birth",
        "dateofbirth": "date_of_birth", "birthdate": "date_of_birth", "mrn": "patient_identifier",
        "uhid": "patient_identifier", "patientid": "patient_identifier", "medicalrecordnumber": "patient_identifier",
        "ssn": "government_id", "socialsecuritynumber": "government_id", "aadhaar": "government_id",
        "aadhar": "government_id", "passportnumber": "government_id", "governmentid": "government_id",
        "nationalid": "government_id", "creditcard": "payment_card", "cardnumber": "payment_card",
    }

    _PLACEHOLDERS = {
        "patient_identifier": "[REDACTED_PATIENT_ID]", "government_id": "[REDACTED_GOVERNMENT_ID]",
        "date_of_birth": "[REDACTED_DOB]", "person_name": "[REDACTED_PERSON_NAME]",
        "payment_card": "[REDACTED_PAYMENT_CARD]", "email": "[REDACTED_EMAIL]", "phone": "[REDACTED_PHONE]",
    }

    def redact_text(self, text: str) -> tuple[str, dict[str, int]]:
        if not isinstance(text, str) or not text:
            return text, {}
        counts = Counter()
        result = text
        for category, pattern, placeholder in self._PATTERNS:
            if pattern.groups:
                def replace(match, category=category, placeholder=placeholder):
                    counts[category] += 1
                    return match.group(1) + placeholder
                result = pattern.sub(replace, result)
            else:
                result, count = pattern.subn(placeholder, result)
                if count:
                    counts[category] += count
        return result, dict(counts)

    def redact_structure(self, value) -> tuple[object, dict[str, int]]:
        counts = Counter()

        def walk(item, context=()):
            if isinstance(item, dict):
                output = {}
                context_keys = {self._normalize_key(key) for key in item}
                for key, child in item.items():
                    normalized = self._normalize_key(key)
                    category = self._SENSITIVE_FIELDS.get(normalized)
                    if normalized == "name" and (context_keys | set(context)).intersection({"patient", "customer", "client", "contact", "person"}):
                        category = "person_name"
                    if category and child not in (None, "", [], {}):
                        counts[category] += self._value_count(child)
                        output[key] = self._PLACEHOLDERS[category]
                    else:
                        output[key] = walk(child, context + (normalized,))
                return output
            if isinstance(item, list):
                return [walk(child, context) for child in item]
            if isinstance(item, str):
                safe, found = self.redact_text(item)
                counts.update(found)
                return safe
            return item

        return walk(value), dict(counts)

    @staticmethod
    def _normalize_key(key):
        return re.sub(r"[^a-z0-9]", "", str(key).lower())

    @staticmethod
    def _value_count(value):
        if isinstance(value, (list, tuple)):
            return max(1, len(value))
        return 1

    @staticmethod
    def merge_reports(*reports) -> dict[str, int]:
        counts = Counter()
        for report in reports:
            if isinstance(report, dict):
                counts.update({key: int(value) for key, value in report.items() if isinstance(value, (int, float))})
        return dict(counts)

    @classmethod
    def describe_report(cls, report) -> str:
        labels = {
            "person_name": "names", "patient_identifier": "patient identifiers", "date_of_birth": "dates of birth",
            "email": "email addresses", "phone": "phone numbers", "government_id": "government IDs",
            "payment_card": "payment card numbers",
        }
        if not report:
            return "Privacy scan complete: no supported sensitive identifiers were detected."
        details = ", ".join(f"{labels.get(category, category)} ({count})" for category, count in sorted(report.items()))
        return f"Sensitive information masked before model submission: {details}."
