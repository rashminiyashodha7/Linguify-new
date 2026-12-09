"""Verifiable speaking credentials (Ed25519 signatures).

A credential is a snapshot of the learner's speaking evidence (levels, workplace scales, how much and what kind
of evidence) signed with the service's Ed25519 key. It is shaped after the W3C Verifiable Credentials data model
(issuer, validFrom, validUntil, credentialSubject, proof) so it can be checked outside Linguify with the public key
(GET /api/learning/public/credential-key, a JWK). Canonical form: JSON with sorted keys and no spaces (in the
spirit of RFC 8785 JCS; the payload holds only strings, integers and short decimals). This is not a claim of
conformance to the W3C Data Integrity cryptosuites; it is a signature anyone can check.

The private key is created on first use in instance/credential_ed25519.pem (never committed; CREDENTIAL_KEY_PATH
sets another place). Losing it only means new credentials get a new key id; old ones keep their key id, and the
public keys of earlier ids should then be kept (KEYS_ARCHIVE) to verify them.
"""
import base64
import hashlib
import json
import os
import secrets
from datetime import datetime, timedelta

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

from app.services import workplace as wpl
from app.services.reports import REPORT_WINDOW_DAYS

SVC_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
KEY_PATH = os.getenv("CREDENTIAL_KEY_PATH", os.path.join(SVC_ROOT, "instance", "credential_ed25519.pem"))
ISSUER = "Linguify"
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTVWXYZ23456789"  # no 0/O, 1/I/L, U: easy to read out and type
VALID_DAYS = REPORT_WINDOW_DAYS  # the same two years a speaking result is relied on
COMPETENCY_LABELS = {"interview": "Being interviewed", "experience": "Describing experience",
                     "putting_a_case": "Putting a case", "meetings": "Taking part in meetings",
                     "cooperation": "Working together on a task", "information_exchange": "Exchanging information"}
STATEMENT = ("Speaking level assessed by Linguify from timed, recorded speaking assessments, scored on fluency and "
             "coherence, vocabulary and grammar against the published CEFR and IELTS Speaking descriptors "
             "(pronunciation is assessed separately). A Linguify speaking credential; results can be reviewed by a "
             "qualified teacher.")

_key = None


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def private_key():
    global _key
    if _key is None:
        if os.path.exists(KEY_PATH):
            with open(KEY_PATH, "rb") as f:
                _key = serialization.load_pem_private_key(f.read(), password=None)
        else:
            os.makedirs(os.path.dirname(KEY_PATH), exist_ok=True)
            _key = Ed25519PrivateKey.generate()
            pem = _key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                     serialization.NoEncryption())
            fd = os.open(KEY_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(pem)
    return _key


def _public_raw():
    return private_key().public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def key_id():
    return hashlib.sha256(_public_raw()).hexdigest()[:16]


def public_jwk():
    return {"kty": "OKP", "crv": "Ed25519", "x": _b64(_public_raw()), "kid": key_id(), "use": "sig", "alg": "EdDSA"}


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sign(text):
    return _b64(private_key().sign(text.encode("utf-8")))


def signature_valid(text, signature, kid):
    if kid != key_id():
        return False  # an archived key would be looked up here
    try:
        Ed25519PublicKey.from_public_bytes(_public_raw()).verify(_unb64(signature), text.encode("utf-8"))
        return True
    except (InvalidSignature, ValueError):
        return False


def new_code(exists):
    while True:
        body = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
        code = f"LGF-{body[:4]}-{body[4:]}"
        if not exists(code):
            return code


def snapshot(records):
    """What the credential states: levels, workplace scales and the evidence behind them (no answers)."""
    prof = wpl.workplace_profile(records)
    g, w = prof.get("general"), prof.get("workplace")
    out = {"general": None, "workplace": None, "workplace_scales": [], "evidence": prof.get("evidence")}
    if g:
        out["general"] = {"level": g["level"], "score": g["score"], "scale": g["pathway"], "sessions": g["sessions"],
                          "last_assessed": g["last_assessed"][:10]}
    if w:
        out["workplace"] = {"level": w["level"], "score": w["score"], "scale": w["pathway"], "sessions": w["sessions"],
                            "verified_screenings": w.get("screenings", 0), "last_assessed": w["last_assessed"][:10]}
        out["workplace_scales"] = [{"key": c["key"], "label": COMPETENCY_LABELS.get(c["key"], c["key"]),
                                    "level": c["level"], "answers": c["answers"],
                                    "verified_answers": c.get("verified_answers", 0)} for c in prof["competencies"]]
    if out["evidence"]:
        out["evidence"] = {k: (v[:10] if isinstance(v, str) else v) for k, v in out["evidence"].items()}
    return out


def build_payload(code, kind, name, recipient, records, session=None, now=None):
    now = now or datetime.utcnow()
    payload = {"type": "LinguifySpokenEnglishCredential", "code": code, "issuer": ISSUER, "document": kind,
               "issued": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
               "valid_until": (now + timedelta(days=VALID_DAYS)).strftime("%Y-%m-%d"),
               "subject": {"name": name or "Linguify learner"}, "recipient": recipient or None,
               "statement": STATEMENT, **snapshot(records)}
    if session:
        payload["session"] = {k: session.get(k) for k in ("session_id", "date", "track", "score", "level",
                                                         "parts_completed", "pathway")}
    return payload


def as_vc(cred, payload):
    """The credential in the shape of a W3C Verifiable Credential, with its Ed25519 proof."""
    subject = {k: v for k, v in payload.items() if k not in ("type", "code", "issuer", "issued", "valid_until")}
    return {"@context": ["https://www.w3.org/ns/credentials/v2"],
            "type": ["VerifiableCredential", payload.get("type")], "id": f"urn:linguify:credential:{payload['code']}",
            "issuer": {"id": "urn:linguify:issuer", "name": ISSUER}, "validFrom": payload["issued"],
            "validUntil": payload["valid_until"] + "T23:59:59Z", "credentialSubject": subject,
            "proof": {"type": "Ed25519Signature", "verificationMethod": f"urn:linguify:key:{cred.key_id}",
                      "canonicalization": "JSON, sorted keys, no whitespace", "proofValue": cred.signature,
                      "signedText": "payload_json"}}
