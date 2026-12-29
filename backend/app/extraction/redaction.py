"""Removes things that look like ID numbers, contact details or passwords, before anything else
sees the text. This cannot recognise everything: names and addresses, for example, stay in."""

import re
from dataclasses import dataclass

NUMBER = "[number removed]"
CONTACT = "[contact removed]"
SECRET = "[secret removed]"

# `\d` also matches Hindi digits.
_SEPARATED = r"[\s\-./]*"
_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    # Email addresses and UPI IDs.
    (CONTACT, re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)*")),
    # A password, PIN or OTP with its value.
    (
        SECRET,
        re.compile(
            r"(?i)(?P<keep>\b(?:password|passcode|passwd|pin|otp|cvv|पासवर्ड|पिन|ओटीपी)\b"
            r"(?:\s+(?:is|was|hai|number|no|code|है))*\s*[:=\-]?\s*)"
            r"(?=\S*\d)\S+"
        ),
    ),
    (SECRET, re.compile(r"(?i)(?P<keep>\bpassword\s*(?:is|was|:|=)\s*)\S+")),
    # Letters followed or surrounded by digits: PAN, voter ID, passport, licence, IFSC.
    (NUMBER, re.compile(r"(?i)\b[a-z]{5}[\s\-]?\d{4}[\s\-]?[a-z]\b")),
    (NUMBER, re.compile(r"(?i)\b[a-z]{4}0[a-z0-9]{6}\b")),
    (NUMBER, re.compile(rf"(?i)\b[a-z]{{1,3}}{_SEPARATED}\d(?:[\s\-/]?\d){{5,}}\b")),
    # Any other long run of digits: Aadhaar, phone, account and card numbers, full dates.
    (NUMBER, re.compile(rf"\+?\d(?:{_SEPARATED}\d){{5,}}")),
)


@dataclass(frozen=True)
class Redacted:
    text: str
    removed: int


def redact(text: str) -> Redacted:
    removed = 0
    for label, pattern in _PATTERNS:

        def replace(match: re.Match[str], label: str = label) -> str:
            return match.groupdict().get("keep", "") + label

        text, count = pattern.subn(replace, text)
        removed += count
    return Redacted(text, removed)
