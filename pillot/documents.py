"""
documents.py — stand-in. The real module reads a user's protocol or SOP (PDF or Word) in
memory, checks it against the guidances and verifies every quote word for word. It is not
part of this repository; the server only needs the error type below.
"""


class DocumentError(Exception):
    """A document that cannot be read (scanned without text, encrypted, too large)."""
