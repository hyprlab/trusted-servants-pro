#!/usr/bin/env python3
"""Fail when cryptography below the project's baseline turns up in the code.

The baseline (docs/DOCUMENTATION.md, "Post-quantum encryption"): nothing
confidential rests on classical public-key cryptography alone, symmetric
keys are 256-bit, and hashes are SHA-256 or better. A few uses below it
are deliberate: reading what older versions wrote, and a standard that
fixes the algorithm. Those are listed in ALLOWED with the number of lines
expected; anything else, or one more line than listed, fails.

    python3 tools/check-crypto.py

Adding a use on purpose means adding it to ALLOWED in the same commit, with
the reason.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = sorted(p for p in (ROOT / "app").rglob("*.py")) + [ROOT / "run.py"]

RULES = {
    "fernet": (r"\bFernet\(", "Fernet is AES-128; store secrets with app.crypto (AES-256-GCM)"),
    "weak-hash": (
        r"hashlib\.(sha1|md5)\b|hashes\.(SHA1|MD5)\b|\bsha1\(|\bmd5\(",
        "SHA-1 and MD5 are below the baseline; use SHA-256 or better",
    ),
    "classical-kex": (
        r"\bX25519(Private|Public)Key\b|\bec\.ECDH\b|\bX448(Private|Public)Key\b",
        "a classical key exchange alone; use the hybrid in app/pubkey.py",
    ),
    "classical-encrypt": (
        r"\bpadding\.OAEP\b|\brsa\.generate_private_key\b",
        "RSA encryption is not post-quantum",
    ),
    "weak-cipher": (r"modes\.(CBC|ECB|CFB|OFB)\b|\bTripleDES\b|\bARC4\b|\bBlowfish\b", "use AES-256-GCM"),
    "pbkdf2": (r"\bPBKDF2HMAC\(|\bpbkdf2_hmac\(", "derive keys from passphrases with scrypt"),
    "paramiko": (
        r"^\s*(import|from)\s+paramiko\b",
        "paramiko has no post-quantum key exchange; use asyncssh",
    ),
}

# (file, rule): (lines expected, why it is allowed)
ALLOWED = {
    ("app/crypto.py", "fernet"): (1, "reading values stored before 4.0"),
    ("app/backup.py", "fernet"): (1, "decrypting passphrase archives written before 4.0"),
    ("app/backup.py", "pbkdf2"): (1, "decrypting passphrase archives written before 4.0"),
    ("app/bundle_crypto.py", "pbkdf2"): (1, "TSPENC01 exports, shared with TS Pro Backup's at-rest layer"),
    ("app/pubkey.py", "classical-kex"): (13, "half of the hybrid, and the legacy TSPEPK01 envelope"),
    ("app/totp.py", "weak-hash"): (1, "RFC 6238 authenticator codes are HMAC-SHA1"),
    ("app/mcp/session.py", "weak-hash"): (
        1,
        "formats 64 random bytes as Flask-WTF does; not a security hash",
    ),
}


def main() -> int:
    found = {}
    for path in SOURCES:
        rel = path.relative_to(ROOT).as_posix()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            for rule, (pattern, _) in RULES.items():
                if re.search(pattern, line):
                    found.setdefault((rel, rule), []).append(number)
    problems = []
    for key, lines in sorted(found.items()):
        allowed = ALLOWED.get(key, (0, ""))[0]
        if len(lines) > allowed:
            rel, rule = key
            where = ", ".join(f"{rel}:{n}" for n in lines)
            problems.append(
                f"{rule}: {RULES[rule][1]}\n    {where}"
                + (f"\n    ({allowed} line(s) are allowed here: {ALLOWED[key][1]})" if allowed else "")
            )
    for key, (allowed, why) in sorted(ALLOWED.items()):
        if len(found.get(key, [])) < allowed:
            problems.append(
                f"{key[0]}: ALLOWED lists {allowed} line(s) for {key[1]} ({why}) but "
                f"{len(found.get(key, []))} remain. Lower the number."
            )
    if problems:
        print("check-crypto: below the cryptography baseline\n", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        return 1
    print(f"check-crypto: {len(SOURCES)} files, all good")
    return 0


if __name__ == "__main__":
    sys.exit(main())
