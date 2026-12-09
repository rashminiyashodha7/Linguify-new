"""Encryption at rest for private conversations (learner-teacher messages, review notes) and uploaded CVs.

Why: the platform administrator runs the database, but has no need to read what a learner and a teacher write to
each other (PDPA No. 9 of 2022, s.10 confidentiality and s.5-6 purpose limitation and data minimisation; GDPR
Art. 25 and 32 as the model it follows). Text is encrypted with Fernet (AES-128-CBC with HMAC-SHA256,
`cryptography`) before it reaches the database, and decrypted only inside the service when one of the two people in
the conversation opens it. A database dump, a backup or the admin console shows only ciphertext.

Key: DATA_ENCRYPTION_KEY in the portal .env (hosting/set_encryption_key.ps1 creates one). Keep a copy somewhere
safe: without it the encrypted text cannot be read again. Several keys can be given, separated by commas, the
newest first: new text uses the first, old text can still be read (key rotation).

Values written before encryption was switched on have no "enc1:" prefix and are returned as they are; the
start-up migration (encrypt_existing) encrypts them once.
"""
import os

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from sqlalchemy.types import Text, TypeDecorator

PREFIX = "enc1:"
_fernet = None


def _cipher():
    global _fernet
    if _fernet is None:
        keys = [k.strip() for k in os.getenv("DATA_ENCRYPTION_KEY", "").split(",") if k.strip()]
        _fernet = MultiFernet([Fernet(k.encode()) for k in keys]) if keys else False
    return _fernet or None


def enabled():
    return _cipher() is not None


def encrypt(value):
    if value is None or value == "" or str(value).startswith(PREFIX):
        return value
    f = _cipher()
    if not f:
        return value  # no key configured: stored as before (a warning is printed at start-up)
    return PREFIX + f.encrypt(str(value).encode("utf-8")).decode("ascii")


def decrypt(value):
    if not isinstance(value, str) or not value.startswith(PREFIX):
        return value
    f = _cipher()
    if not f:
        return "[encrypted: the key DATA_ENCRYPTION_KEY is missing on this server]"
    try:
        return f.decrypt(value[len(PREFIX):].encode("ascii")).decode("utf-8")
    except InvalidToken:
        return "[encrypted with a key this server does not have]"


def encrypt_bytes(data):
    f = _cipher()
    return f.encrypt(data) if f else data


def decrypt_bytes(data, encrypted):
    if not encrypted:
        return data
    f = _cipher()
    if not f:
        raise RuntimeError("DATA_ENCRYPTION_KEY is missing")
    return f.decrypt(data)


class EncryptedText(TypeDecorator):
    """A TEXT column whose content is encrypted in the database and plain inside the application."""
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return encrypt(value)

    def process_result_value(self, value, dialect):
        return decrypt(value)


# (table, primary key, columns): the columns that hold private conversation text
ENCRYPTED_COLUMNS = (("class_messages", "id", ("body",)),
                     ("teacher_inquiries", "id", ("subject", "message", "reply")),
                     ("review_requests", "id", ("note",)))


def encrypt_existing(db):
    """Start-up: widens the columns to TEXT (ciphertext is longer than the text) and encrypts rows written before
    encryption was switched on. Safe to run every time; rows already encrypted are skipped."""
    if not enabled():
        print("[crypto] DATA_ENCRYPTION_KEY is not set: messages are stored without encryption at rest. "
              "Run hosting\\set_encryption_key.ps1")
        return 0
    changed = 0
    with db.engine.begin() as conn:
        for table, pk, cols in ENCRYPTED_COLUMNS:
            if db.engine.dialect.name == "mysql":
                for col in cols:
                    kind = conn.execute(db.text(
                        "SELECT DATA_TYPE, IS_NULLABLE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE() "
                        "AND TABLE_NAME = :t AND COLUMN_NAME = :c"), {"t": table, "c": col}).first()
                    if kind and kind[0] != "text":
                        conn.execute(db.text(f"ALTER TABLE {table} MODIFY {col} TEXT "
                                             f"{'NULL' if kind[1] == 'YES' else 'NOT NULL'}"))
            for col in cols:
                rows = conn.execute(db.text(
                    f"SELECT {pk}, {col} FROM {table} WHERE {col} IS NOT NULL AND {col} <> '' "
                    f"AND {col} NOT LIKE 'enc1:%'")).fetchall()
                for key, value in rows:
                    conn.execute(db.text(f"UPDATE {table} SET {col} = :v WHERE {pk} = :k"),
                                 {"v": encrypt(value), "k": key})
                    changed += 1
    if changed:
        print(f"[crypto] encrypted {changed} existing message fields")
    return changed
